"""The feedback loop: what happens to a blocking policy that retrains on its own decisions.

The problem statement has claimed since Day 1 that a policy trained on shipped-only data degrades
itself over retraining cycles -- it never sees the good orders it wrongly blocked, so it receives
no correction where it was wrong. That claim was asserted, cited to the selective-labels
literature, and never demonstrated. This module demonstrates it, or fails to.

Structure of one generation:

    train on everything observed so far  ->  deploy  ->  observe ONLY shipped orders
                                                     ->  append to the training set
                                                     ->  next generation

With an exploration arm, a logged fraction of would-block orders ships anyway, so the training set
keeps receiving labels from the region the policy avoids. Everything else is identical -- that is
the whole comparison.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from netlift.decide.economics import MerchantEconomics
from netlift.models.risk import RiskModel
from netlift.sim.ground import calibrated_config
from netlift.sim.world import WorldConfig, generate

#: Generation 0 is the pre-intelligence world: everything ships, every outcome is observed. A real
#: merchant's first model is not born corrupted -- the bias enters on retraining.
BOOTSTRAP_GENERATION = 0


@dataclass(frozen=True)
class GenerationResult:
    """One deployment cycle, measured against ground truth the policy cannot see."""

    generation: int
    n_training_rows: int
    n_blocked: int
    block_rate: float
    false_positive_rate: float
    #: Discrimination over ALL orders, and over just the region the policy blocks. The second is
    #: the one that decays, because it is the region the policy stopped observing.
    auc_all: float
    auc_blocked_region: float
    #: Mean predicted risk on blocked orders, against the truth. Drift here is the bias itself.
    predicted_risk_blocked: float
    true_risk_blocked: float
    true_net_rupees: float
    dashboard_rupees: float
    explored_rows_added: int

    @property
    def risk_understatement(self) -> float:
        return self.true_risk_blocked - self.predicted_risk_blocked


@dataclass
class Operator:
    """How a merchant adjusts the block rate between generations, and what they look at.

    This is the loop that matters. A model quietly decaying is a slow, small effect. A human
    tuning a dial against a metric that only ever goes up is a fast, unbounded one -- and it is
    what the incumbent architecture invites, because `naive_saving` is monotone in the blocked
    set and therefore has no interior optimum to stop at (evaluation-protocol.md section 2).
    """

    #: "dashboard" -> follow the reported saving. "ledger" -> follow the honest estimate.
    #: "fixed" -> never adjust, the control condition.
    guided_by: str = "fixed"
    step: float = 0.06
    #: Shrink the step after each reversal, so a hill-climber settles instead of oscillating
    #: forever around the optimum. Any competent operator does this; without it the honest
    #: operator looks worse than it is, purely as an artefact of a coarse dial.
    decay: float = 0.75
    min_rate: float = 0.02
    max_rate: float = 0.95
    _step: float | None = None
    _last_direction: float = 0.0

    def adjust(self, current: float, last: float | None, previous: float | None) -> float:
        """Hill-climb: keep going if the last move helped, reverse if it hurt.

        Direction must be relative to the move just made, not to the sign of the improvement.
        Setting it from the improvement alone makes the operator run away in whichever direction
        it happens to start, regardless of the metric -- which produced a "dashboard operator"
        that sometimes ratcheted DOWN, i.e. the wrong result for the right reason.
        """
        if self.guided_by == "fixed" or last is None or previous is None:
            return current
        if self._step is None:
            self._step = self.step
        if self._last_direction == 0.0:
            direction = 1.0  # first move: try increasing
        elif last > previous:
            direction = self._last_direction  # that helped, keep going
        else:
            direction = -self._last_direction  # that hurt, turn around
            self._step *= self.decay  # and take a smaller bite
        self._last_direction = direction
        return float(np.clip(current + direction * self._step, self.min_rate, self.max_rate))


@dataclass
class FeedbackLoop:
    """Runs N retraining generations, with or without a logged exploration arm."""

    epsilon: float = 0.0
    block_rate: float = 0.18
    operator: Operator = field(default_factory=Operator)
    margin_rate: float = 0.10
    n_per_generation: int = 20_000
    generations: int = 8
    #: How much history each retrain sees. None accumulates forever; an int keeps only the last
    #: N generations, which is what production systems actually do. The distinction turns out to
    #: decide whether the feedback loop degrades at all.
    window: int | None = None
    cfg: WorldConfig | None = None
    seed: int = 20260905
    history: list[GenerationResult] = field(default_factory=list, repr=False)

    def run(self) -> pd.DataFrame:
        cfg = self.cfg or calibrated_config()
        econ = MerchantEconomics(margin_rate=self.margin_rate)
        rng = np.random.default_rng(self.seed)

        # Generation 0: the pre-intelligence world. Everything ships, everything is observed.
        bootstrap = self._population(cfg, econ, self.seed)
        generations_observed: list[pd.DataFrame] = [
            bootstrap.assign(action="ship_cod", y_rto=bootstrap["y_rto__ship_cod"])
        ]
        self.history = []

        block_rate = self.block_rate
        watched: list[float] = []

        for generation in range(1, self.generations + 1):
            block_rate = self.operator.adjust(
                block_rate,
                watched[-1] if watched else None,
                watched[-2] if len(watched) > 1 else None,
            )
            kept = (
                generations_observed
                if self.window is None
                else generations_observed[-self.window :]
            )
            observed = pd.concat(kept, ignore_index=True)
            model = RiskModel().fit(observed)
            live = self._population(cfg, econ, self.seed + generation * 7919)

            scores = model.score(live)
            threshold = float(np.quantile(scores, 1.0 - block_rate))
            would_block = scores >= threshold

            # The exploration arm ships a logged fraction of would-block orders anyway. That is
            # the ONLY difference between the two runs.
            explore = would_block & (rng.random(len(live)) < self.epsilon)
            shipped = (~would_block) | explore

            result = self._measure(
                generation, live, observed, scores, would_block, explore, econ
            )
            self.history.append(result)
            # The operator sees ONE number, and which one decides everything that follows.
            watched.append(
                result.dashboard_rupees
                if self.operator.guided_by == "dashboard"
                else result.true_net_rupees
            )

            # Only shipped orders yield labels. This is the whole mechanism.
            generations_observed.append(
                live.loc[shipped].assign(
                    action="ship_cod", y_rto=live.loc[shipped, "y_rto__ship_cod"]
                )
            )

        return pd.DataFrame([vars(r) for r in self.history])

    def _population(self, cfg: WorldConfig, econ: MerchantEconomics, seed: int) -> pd.DataFrame:
        population = generate(self.n_per_generation, cfg, seed=seed)
        return population.assign(contribution_margin=econ.margin(population))

    def _measure(
        self,
        generation: int,
        live: pd.DataFrame,
        observed: pd.DataFrame,
        scores: np.ndarray,
        would_block: np.ndarray,
        explore: np.ndarray,
        econ: MerchantEconomics,
    ) -> GenerationResult:
        truth = live["y_rto__ship_cod"].to_numpy()
        margin = econ.margin(live)
        rto_cost = econ.rto_cost_of(live)

        blocked = would_block & ~explore
        # Net against shipping everything. V(block) = 0, so a blocked order changes value by
        # exactly minus what shipping it would have been worth. Explored orders ship under both
        # the policy and the baseline, so they contribute nothing to the difference.
        value_if_shipped = (1 - truth[blocked]) * margin[blocked] - truth[blocked] * rto_cost[
            blocked
        ]
        net = -float(value_if_shipped.sum())

        region = would_block
        auc_region = (
            float(roc_auc_score(truth[region], scores[region]))
            if len(np.unique(truth[region])) > 1
            else float("nan")
        )
        return GenerationResult(
            generation=generation,
            n_training_rows=len(observed),
            n_blocked=int(blocked.sum()),
            block_rate=float(would_block.mean()),
            false_positive_rate=float((blocked & (truth == 0)).sum() / max(blocked.sum(), 1)),
            auc_all=float(roc_auc_score(truth, scores)),
            auc_blocked_region=auc_region,
            predicted_risk_blocked=float(scores[would_block].mean()),
            true_risk_blocked=float(truth[would_block].mean()),
            true_net_rupees=net,
            dashboard_rupees=float(rto_cost[blocked].sum()),
            explored_rows_added=int(explore.sum()),
        )
