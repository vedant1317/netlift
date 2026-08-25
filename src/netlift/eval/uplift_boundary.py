"""How observable would sleeping dogs have to be before uplift targeting starts paying?

**This does not overturn ADR-0008** (`docs/02-architecture/adr/0008-uplift-fails-its-gate.md`).
The P2 gate was pre-registered, it was run on the shipped world, and it failed: NetLift uplift lost
to "propensity + best channel" by 1.22 RTOs per Rs 100. That verdict stands and nothing in this
module is evidence against it. The shipped world is untouched -- `sleeping_dog_observability`
defaults to 0.0 and `tests/test_uplift_boundary.py` pins the generated frame bit-for-bit.

What this module is: an **opt-in sensitivity analysis over ALTERNATIVE worlds**, making ADR-0008's
own reversal condition executable rather than rhetorical. That condition reads:

> Fit the T-learner where sleeping dogs are partially observable -- a real pilot, or a DGP in which
> the segment correlates with something visible. If uplift then beats propensity + best channel on
> held-out data, supersede this ADR.

ADR-0008 could not say *how much* observability would be needed, so "partially observable" was
unfalsifiable in practice. This sweeps a coupling parameter `lambda` from the shipped world
(lambda = 0, membership independent of every feature) up to strongly predictable, holds the
marginal sleeping-dog rate fixed at 8% throughout, and reports the **break-even lambda** and -- more
useful to a reader who has no lambda -- the **break-even correlation between predicted and true
per-order uplift**. That second number is measurable on a real pilot, so a merchant can find out
which side of the boundary their own data sits on.

Two things are deliberately NOT done here:

1. The shipped world's parameters are not retuned. Changing a DGP constant after seeing which way it
   decided a gate is the failure this project exists to criticise (ADR-0007, ADR-0008).
2. No arm of the gate is reimplemented. The scoring (`realised_effect`), the arms and the
   assignment rules are imported from `eval/uplift_compare.py` so that a boundary point and a gate
   point are the same measurement. Only the plumbing differs: `compare_uplift` builds its worlds
   from `calibrated_config` directly and has no seam for an alternative `WorldConfig`, so the
   per-world driver is repeated here with a `cfg` argument threaded through.

Every across-world comparison goes through `eval.stats.paired_difference*` (ADR-0009). There is no
hand-rolled sigma in this file.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from netlift.decide.economics import MerchantEconomics
from netlift.eval.stats import PairedDifference, paired_difference, paired_difference_of
from netlift.eval.uplift_compare import ARMS, realised_effect
from netlift.models.risk import RiskModel
from netlift.scenario import build_scenario
from netlift.sim.ground import calibrated_config
from netlift.sim.world import CONTACT_ACTIONS, WorldConfig
from netlift.uplift.assign import (
    assign_under_budget,
    propensity_baseline,
    propensity_baseline_best_channel,
)
from netlift.uplift.tlearner import TLearner, oracle_uplift

#: The arm under test and the bar it has to clear -- the same two arms ADR-0008's gate compared.
CHALLENGER = "netlift_uplift"
BASELINE = "propensity_best_channel"

#: Logits per SD of observable signal. The top of the grid is deliberately absurd: at lambda = 16
#: membership is very nearly a deterministic function of four observed columns, which is the most
#: observable a sleeping dog could possibly be. If uplift does not cross the bar there, no amount of
#: observability alone will move it, and that is a finding rather than a gap in the sweep.
DEFAULT_LAMBDAS: tuple[float, ...] = (0.0, 1.0, 2.0, 4.0, 6.0, 8.0, 12.0, 16.0)
DEFAULT_SEEDS: tuple[int, ...] = (11, 22, 33, 44, 55)
#: The gate's own settings, kept so that the lambda = 0 row of this sweep is directly comparable to
#: ADR-0008's table rather than to a smaller pilot with different estimation noise. `n_live` sets
#: the size of the randomised pilot the T-learner trains on, so shrinking it would confound "the
#: segment is unobservable" with "the pilot is too small", which is a different question entirely.
DEFAULT_N_LIVE = 40_000
DEFAULT_N_HISTORY = 10_000


# Calibration solves (beta0, city_sigma) against the published base rates, and it is INVARIANT to
# lambda: `baseline_p` is a function of `eta_core` and `city_z` only, and `is_sleeping_dog` enters
# neither. Sleeping dogs move the treated arms, never the control arm calibration is solved on. So
# the solution is computed once per seed and reused across the whole lambda grid -- which is the
# difference between a sweep that takes minutes and one that takes an hour.
_CALIBRATION_CACHE: dict[int, WorldConfig] = {}


def config_at(lam: float, seed: int) -> WorldConfig:
    """The calibrated world for `seed`, with the observability knob set to `lam`."""
    if seed not in _CALIBRATION_CACHE:
        _CALIBRATION_CACHE[seed] = calibrated_config(seed=seed)
    return replace(_CALIBRATION_CACHE[seed], sleeping_dog_observability=float(lam))


def uplift_correlations(predicted: pd.DataFrame, truth: pd.DataFrame) -> dict[str, float]:
    """Pearson correlation of predicted vs true per-order uplift, per contact arm.

    This is the identifiability number ADR-0008 quotes as 0.19-0.29 for the shipped world. It is
    the quantity a merchant can actually estimate from a randomised pilot, which is why the
    boundary is reported in these units as well as in lambda.
    """
    out: dict[str, float] = {}
    for arm in CONTACT_ACTIONS:
        if arm not in predicted.columns or arm not in truth.columns:
            continue
        a = predicted[arm].to_numpy(dtype=float)
        b = truth[arm].to_numpy(dtype=float)
        out[arm] = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else 0.0
    return out


@dataclass(frozen=True)
class WorldPoint:
    """One (lambda, seed) world: the gate metric for every arm, plus how identifiable uplift was."""

    lam: float
    seed: int
    per_100: dict[str, float]
    net_rupees: dict[str, float]
    contacted: dict[str, int]
    spend: dict[str, float]
    dog_contact_rate: dict[str, float]
    """Share of each arm's contacts that landed on an actual sleeping dog. The mechanism check:
    if uplift is losing while already avoiding the dogs, observability is not what is binding."""
    corr_by_arm: dict[str, float]
    sleeping_dog_share: float

    @property
    def mean_corr(self) -> float:
        """Averaged over the contact arms -- one identifiability number per world."""
        return float(np.mean(list(self.corr_by_arm.values())))

    def cost_per_contact(self, arm: str) -> float:
        """Reveals the channel mix an arm bought. WhatsApp is Rs 1, SMS Rs 2, IVR Rs 8, so an arm
        paying well above Rs 1 has spent the budget on intrusive channels."""
        n = self.contacted[arm]
        return self.spend[arm] / n if n else 0.0


def measure_world(
    lam: float,
    seed: int,
    budget_per_order: float = 1.0,
    margin_rate: float = 0.10,
    n_live: int = DEFAULT_N_LIVE,
    n_history: int = DEFAULT_N_HISTORY,
) -> WorldPoint:
    """Run ADR-0008's gate once, in the alternative world with coupling `lam`.

    Mirrors `uplift_compare._one_world` step for step -- same split, same budget, same four arms,
    same scorer -- and imports its `realised_effect` so the metric cannot drift. The only additions
    are the `cfg` seam (which `_one_world` does not expose) and the identifiability measurement.
    """
    cfg = config_at(lam, seed)
    scenario = build_scenario(n_history=n_history, n_live=n_live, seed=seed, cfg=cfg)
    econ = MerchantEconomics(margin_rate=margin_rate)

    rng = np.random.default_rng(seed)
    in_train = rng.random(len(scenario.live)) < 0.5
    train_ids = set(scenario.live.loc[in_train, "order_id"])

    pilot = scenario.log_pilot[scenario.log_pilot["order_id"].isin(train_ids)]
    explore = scenario.log_exploring[scenario.log_exploring["order_id"].isin(train_ids)]
    learner = TLearner().fit(pilot)
    risk = RiskModel().fit(explore)

    test = scenario.live.loc[~in_train].reset_index(drop=True)
    budget = budget_per_order * len(test)
    uplift = learner.predict_uplift(test)
    average = {arm: float(uplift[arm].mean()) for arm in learner.arms}
    scores = risk.score(test)

    assignments = {
        "propensity_ivr": propensity_baseline(scores, test, econ, budget, "ivr"),
        BASELINE: propensity_baseline_best_channel(scores, test, econ, budget, average),
        CHALLENGER: assign_under_budget(uplift, test, econ, budget),
        "oracle_uplift": assign_under_budget(oracle_uplift(test), test, econ, budget),
    }
    effects = {name: realised_effect(a, test, econ) for name, a in assignments.items()}
    dogs = test["is_sleeping_dog"].to_numpy()

    return WorldPoint(
        lam=float(lam),
        seed=seed,
        per_100={arm: effects[arm]["per_100"] for arm in ARMS},
        net_rupees={arm: effects[arm]["net_rupees"] for arm in ARMS},
        contacted={arm: effects[arm]["contacted"] for arm in ARMS},
        spend={arm: effects[arm]["spend"] for arm in ARMS},
        dog_contact_rate={
            arm: float(dogs[assignments[arm].contacted].mean())
            if assignments[arm].contacted.any()
            else 0.0
            for arm in ARMS
        },
        corr_by_arm=uplift_correlations(uplift, oracle_uplift(test)),
        sleeping_dog_share=float(dogs.mean()),
    )


@dataclass(frozen=True)
class LambdaPoint:
    """Everything measured at one lambda, across seeds. All intervals are paired t intervals."""

    lam: float
    worlds: tuple[WorldPoint, ...]
    gate: PairedDifference
    """Challenger minus baseline, on RTOs prevented per Rs 100. Positive means uplift is ahead."""
    net_gate: PairedDifference
    """The same, on net rupees."""
    correlation: PairedDifference
    """One-sample t on the per-world uplift correlation: `mean`, `ci_low`, `ci_high` are the
    correlation itself, not a difference from anything."""

    @property
    def beats_baseline(self) -> bool:
        """Same rule as `UpliftComparison.gate_passed`: significant AND in uplift's favour."""
        return self.gate.significant and self.gate.favours_a

    @property
    def mean_per_100(self) -> dict[str, float]:
        return {arm: float(np.mean([w.per_100[arm] for w in self.worlds])) for arm in ARMS}

    @property
    def mean_sleeping_dog_share(self) -> float:
        return float(np.mean([w.sleeping_dog_share for w in self.worlds]))

    @property
    def mean_dog_contact_rate(self) -> dict[str, float]:
        """The mechanism check, averaged over worlds.

        Share of each arm's contacts that landed on an actual sleeping dog. If uplift is losing
        while *already* contacting fewer dogs than the baseline, then observability is not the
        binding constraint and raising lambda will not rescue it -- which is the distinction this
        whole sweep exists to make.
        """
        return {
            arm: float(np.mean([w.dog_contact_rate[arm] for w in self.worlds])) for arm in ARMS
        }

    @property
    def mean_cost_per_contact(self) -> dict[str, float]:
        """Rupees per contact, averaged over worlds. Separates "picked better people" from
        "picked a cheaper channel" -- the confound that made the Day-10 uplift result wrong."""
        return {arm: float(np.mean([w.cost_per_contact(arm) for w in self.worlds])) for arm in ARMS}


def measure_lambda(
    lam: float,
    seeds: tuple[int, ...] = DEFAULT_SEEDS,
    budget_per_order: float = 1.0,
    margin_rate: float = 0.10,
    n_live: int = DEFAULT_N_LIVE,
    n_history: int = DEFAULT_N_HISTORY,
) -> LambdaPoint:
    worlds = tuple(
        measure_world(lam, s, budget_per_order, margin_rate, n_live, n_history) for s in seeds
    )
    challenger = [w.per_100[CHALLENGER] for w in worlds]
    baseline = [w.per_100[BASELINE] for w in worlds]
    return LambdaPoint(
        lam=float(lam),
        worlds=worlds,
        gate=paired_difference(challenger, baseline),
        net_gate=paired_difference(
            [w.net_rupees[CHALLENGER] for w in worlds],
            [w.net_rupees[BASELINE] for w in worlds],
        ),
        correlation=paired_difference_of([w.mean_corr for w in worlds]),
    )


def crossing(xs: list[float], ys: list[float]) -> float | None:
    """First `x` at which `y` crosses zero from below, linearly interpolated between grid points.

    Returns `None` when the curve never gets above zero on the grid -- which is the honest answer
    ("not within the range swept"), not an extrapolated guess. Returns `xs[0]` when the curve is
    already above zero at the smallest x.
    """
    if not xs or len(xs) != len(ys):
        raise ValueError("crossing() needs equal-length, non-empty grids")
    if ys[0] > 0:
        return float(xs[0])
    for i in range(1, len(xs)):
        lo, hi = ys[i - 1], ys[i]
        if lo <= 0 < hi:
            span = hi - lo
            frac = 0.0 if span == 0 else -lo / span
            return float(xs[i - 1] + frac * (xs[i] - xs[i - 1]))
    return None


def interpolate_at(xs: list[float], ys: list[float], x: float | None) -> float | None:
    """Read the `ys` curve at `x`, linearly. Used to turn a break-even lambda into a correlation."""
    if x is None:
        return None
    return float(np.interp(x, xs, ys))


@dataclass(frozen=True)
class Boundary:
    """Where uplift targeting stops losing, in lambda and in uplift-correlation units.

    `point` is the break-even on the mean curve. `optimistic` is where the 95% interval first
    admits a win, `pessimistic` where the win first becomes significant; together they are the
    interval on the break-even. `None` means "not reached within the grid swept".
    """

    point: float | None
    optimistic: float | None
    pessimistic: float | None

    def describe(self, unit: str) -> str:
        if self.point is None:
            return f"not reached within the {unit} grid swept"
        lo = "n/a" if self.optimistic is None else f"{self.optimistic:.3g}"
        hi = "n/a" if self.pessimistic is None else f"{self.pessimistic:.3g}"
        return f"{self.point:.3g} [{lo}, {hi}]"


@dataclass(frozen=True)
class BoundaryScan:
    points: tuple[LambdaPoint, ...]
    lambda_boundary: Boundary
    correlation_boundary: Boundary
    n_live: int
    n_history: int
    budget_per_order: float
    seeds: tuple[int, ...]

    @property
    def shipped(self) -> LambdaPoint:
        """The lambda = 0 point: today's world, re-measured, as the sweep's anchor."""
        for p in self.points:
            if p.lam == 0.0:
                return p
        raise KeyError("this scan has no lambda = 0 anchor")

    @property
    def most_observable(self) -> LambdaPoint:
        """The top of the grid -- as close to a fully observable segment as the DGP allows."""
        return self.points[-1]

    def table(self) -> pd.DataFrame:
        rows = []
        for p in self.points:
            per100 = p.mean_per_100
            rows.append(
                {
                    "lambda": p.lam,
                    "dog_share": p.mean_sleeping_dog_share,
                    "uplift_corr": p.correlation.mean,
                    "corr_ci_low": p.correlation.ci_low,
                    "corr_ci_high": p.correlation.ci_high,
                    "per100_uplift": per100[CHALLENGER],
                    "per100_baseline": per100[BASELINE],
                    "per100_oracle": per100["oracle_uplift"],
                    "gate_diff": p.gate.mean,
                    "gate_ci_low": p.gate.ci_low,
                    "gate_ci_high": p.gate.ci_high,
                    "gate_p": p.gate.p_value,
                    "net_diff": p.net_gate.mean,
                    "dogs_contacted_uplift": p.mean_dog_contact_rate[CHALLENGER],
                    "dogs_contacted_baseline": p.mean_dog_contact_rate[BASELINE],
                    "cost_per_contact_uplift": p.mean_cost_per_contact[CHALLENGER],
                    "cost_per_contact_baseline": p.mean_cost_per_contact[BASELINE],
                    "beats_baseline": p.beats_baseline,
                }
            )
        return pd.DataFrame(rows)

    def summary(self) -> str:
        top = self.most_observable
        return (
            "ALTERNATIVE-WORLD SENSITIVITY ANALYSIS -- ADR-0008 is not overturned by it.\n"
            f"  seeds={list(self.seeds)} n_live={self.n_live} n_history={self.n_history} "
            f"budget=Rs {self.budget_per_order}/order\n"
            f"  break-even lambda:        {self.lambda_boundary.describe('lambda')}\n"
            f"  break-even uplift corr:   {self.correlation_boundary.describe('correlation')}\n"
            f"  shipped world (lambda=0): corr {self.shipped.correlation.mean:.3f}, "
            f"gate {self.shipped.gate.summary()}\n"
            f"  most observable (lambda={top.lam:g}): corr {top.correlation.mean:.3f}, "
            f"gate {top.gate.summary()}"
        )


def scan(
    lambdas: tuple[float, ...] = DEFAULT_LAMBDAS,
    seeds: tuple[int, ...] = DEFAULT_SEEDS,
    budget_per_order: float = 1.0,
    margin_rate: float = 0.10,
    n_live: int = DEFAULT_N_LIVE,
    n_history: int = DEFAULT_N_HISTORY,
) -> BoundaryScan:
    """Sweep the coupling, find where uplift stops losing, and say so in correlation units too."""
    if 0.0 not in lambdas:
        raise ValueError("the sweep must include lambda = 0 -- the shipped world is the anchor")
    grid = tuple(sorted(lambdas))
    points = tuple(
        measure_lambda(lam, seeds, budget_per_order, margin_rate, n_live, n_history)
        for lam in grid
    )

    xs = [p.lam for p in points]
    corr = [p.correlation.mean for p in points]
    mean_diff = [p.gate.mean for p in points]
    # A win is "not excluded" as soon as the interval's upper end clears zero, and "established"
    # only once its lower end does. Those two lambdas bracket the break-even.
    optimistic_diff = [p.gate.ci_high for p in points]
    pessimistic_diff = [p.gate.ci_low for p in points]

    lam_point = crossing(xs, mean_diff)
    lam_opt = crossing(xs, optimistic_diff)
    lam_pess = crossing(xs, pessimistic_diff)

    return BoundaryScan(
        points=points,
        lambda_boundary=Boundary(point=lam_point, optimistic=lam_opt, pessimistic=lam_pess),
        # Correlation is monotone in lambda, so reading the corr curve at the break-even lambdas
        # is the same boundary expressed in units a merchant can measure without a lambda.
        correlation_boundary=Boundary(
            point=interpolate_at(xs, corr, lam_point),
            optimistic=interpolate_at(xs, corr, lam_opt),
            pessimistic=interpolate_at(xs, corr, lam_pess),
        ),
        n_live=n_live,
        n_history=n_history,
        budget_per_order=budget_per_order,
        seeds=tuple(seeds),
    )
