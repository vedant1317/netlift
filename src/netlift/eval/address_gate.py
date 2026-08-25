"""The ADR-0007 gate: does the address scorer earn a place in the risk model?

ORACLE. One of the four arms is fitted on the simulator's own `address_has_*` flags, and the
decision-value half scores policies through `eval/ledger.oracle_ledger`, which reads potential
outcomes. So this module lives behind the same boundary as `ledger.py`, `compare.py` and
`uplift_compare.py`, and never touches the product path.

The gate itself was written into ADR-0002 before the scorer was built:

    If the address scorer does not measurably improve the risk model on held-out data, it stays
    in the demo as a feature-extraction and explainability component but is dropped from the
    model's feature set.

ADR-0007 reports that the gate was run and failed. It was not run *by any code in this repo*:
`cli.py address` printed the AUC table and the +Rs 508 figure as string literals, while
`artifacts.build_gates()` named `uv run netlift address` as the command that reproduces them.
This module is the missing leaf of that chain. Every number it reports is computed here.

Four feature sets, all evaluated on held-out orders:

===================  ==========================================================================
`none`               No address information at all. The honest baseline: a merchant has address
                     *text*, not labelled defects.
`defect_count`       Plus `address_defect_count` -- roughly what one regex gets you.
`scorer`             Plus `llm.address.ADDRESS_FEATURES`, derived from the address **text** by
                     the scorer. This is the arm the gate is actually about.
`oracle_flags`       Plus the simulator's true defect flags. ADR-0007 labels these "unavailable
                     in reality"; they are here as a ceiling, and because they are what
                     `models.risk.FEATURES` was silently using until ADR-0007's Decision 1 was
                     finally implemented.
===================  ==========================================================================

`oracle_flags` minus `none` is therefore also the blast radius of that fix: what the shipped
model gives up by no longer training on features no merchant has.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from netlift.decide.economics import MerchantEconomics
from netlift.decide.policy import EVPolicy
from netlift.eval.ledger import oracle_ledger
from netlift.eval.stats import PairedDifference, paired_difference, paired_difference_of
from netlift.llm.address import ADDRESS_FEATURES, LLMAddressScorer, score_addresses
from netlift.models.risk import ADDRESS_ORACLE_COLUMNS, FEATURES, RiskModel
from netlift.scenario import build_scenario
from netlift.sim.policies import log_decisions

#: Evaluation order, baseline first. Also the row order of `AddressGateResult.table`.
ARMS: tuple[str, ...] = ("none", "defect_count", "scorer", "oracle_flags")

BASELINE_ARM = "none"
SCORER_ARM = "scorer"
ORACLE_ARM = "oracle_flags"

#: What each arm feeds the model. `none` is `models.risk.FEATURES`, i.e. literally the shipped
#: feature set, so the baseline arm is not a special construction built for this gate.
FEATURE_SETS: dict[str, tuple[str, ...]] = {
    "none": FEATURES,
    "defect_count": FEATURES + ("address_defect_count",),
    "scorer": FEATURES + ADDRESS_FEATURES,
    "oracle_flags": FEATURES + ADDRESS_ORACLE_COLUMNS,
}

HUMAN_LABELS: dict[str, str] = {
    "none": "no address information",
    "defect_count": "+ true defect count (a regex only approximates it)",
    "scorer": "+ scorer features from text",
    "oracle_flags": "+ true defect flags (unavailable in reality)",
}


@dataclass(frozen=True)
class AddressGateResult:
    """Everything the gate measured, with the tests that decide it.

    `table` is one row per arm: mean and sample sd of held-out AUC and of decision value in net
    rupees across worlds, plus the mean difference from the baseline arm. The means are there to
    be read; the *verdicts* come from the paired tests, never from comparing two means with
    overlapping spreads.
    """

    margin_rate: float
    n_worlds: int
    seeds: tuple[int, ...]
    table: pd.DataFrame
    auc_vs_baseline: dict[str, PairedDifference]
    """Paired across-world test of each arm's held-out AUC minus the baseline's. See ADR-0009."""
    value_vs_baseline: dict[str, PairedDifference]
    """The same test on decision value in net rupees."""
    scorer_source: str
    """`llm` or `heuristic`. With no ANTHROPIC_API_KEY the heuristic fallback is the real path,
    and ADR-0007's own Consequences section says the LLM path has never been executed."""
    n_test_orders: int
    n_train_orders: int

    # --- the gate -------------------------------------------------------------------------

    @property
    def auc_difference(self) -> PairedDifference:
        """The scorer's held-out AUC gain over no address information at all."""
        return self.auc_vs_baseline[SCORER_ARM]

    @property
    def value_difference(self) -> PairedDifference:
        """The scorer's decision value in net rupees over no address information at all."""
        return self.value_vs_baseline[SCORER_ARM]

    @property
    def gate_passed(self) -> bool:
        """ADR-0002's gate: the scorer must *measurably improve* the model on held-out data.

        Measurably improve means a significant difference **in the scorer's favour**. A
        significant loss is not a pass, and a tie is not a pass -- which is the same rule
        `compare.py` and `uplift_compare.py` use, for the same reason (ADR-0009).

        Decided on decision value rather than AUC: the project's stated unit of merit is rupees,
        and an AUC gain that does not move a decision is not worth a feature. `auc_gate_passed`
        is available separately for anyone who wants the weaker reading.
        """
        d = self.value_difference
        return d.significant and d.favours_a

    @property
    def auc_gate_passed(self) -> bool:
        """The same test on held-out AUC, reported so both readings are on the record."""
        d = self.auc_difference
        return d.significant and d.favours_a

    @property
    def verdict(self) -> str:
        return self.value_difference.verdict("scorer", "no address features")

    # --- ADR-0007 Decision 1, priced ------------------------------------------------------

    @property
    def blast_radius_auc(self) -> PairedDifference:
        """Held-out AUC given up by dropping the oracle address flags from `FEATURES`.

        Signed as `oracle_flags - none`, so a positive mean is what the fix costs.
        """
        return self.auc_vs_baseline[ORACLE_ARM]

    @property
    def blast_radius_value(self) -> PairedDifference:
        """Net rupees given up by the same fix, same sign convention."""
        return self.value_vs_baseline[ORACLE_ARM]

    @property
    def regex_beats_scorer(self) -> bool:
        """ADR-0007's sharpest claim, restated honestly.

        The ADR says "a one-line regex counting defects beats the full scorer feature set". The
        arm actually feeds `address_defect_count`, which is the simulator's **ground-truth** defect
        count -- an upper bound on what any regex over the text could recover, not a regex output.
        The comparison reproduces; the ADR's phrasing overstates what was compared.
        """
        m = self.table.set_index("arm")["auc_mean"]
        return bool(m["defect_count"] > m[SCORER_ARM])

    def summary(self) -> str:
        return (
            f"scorer vs no-address: AUC {self.auc_difference.summary()} | "
            f"net rupees {self.value_difference.summary()} | "
            f"gate {'PASSED' if self.gate_passed else 'FAILED'}"
        )


# --- one world ------------------------------------------------------------------------------


def _attach_scorer_features(
    frame: pd.DataFrame, features_by_order: pd.DataFrame
) -> pd.DataFrame:
    """Join the scorer's numeric features onto a log or a population, by `order_id`.

    Joined rather than recomputed per frame so the train split, the test split and the live
    population all see byte-identical values for the same order -- a scorer that disagreed with
    itself between fit and score would show up as a phantom AUC gain.
    """
    out = frame.copy()
    aligned = features_by_order.reindex(frame["order_id"].to_numpy())
    for col in ADDRESS_FEATURES:
        out[col] = aligned[col].to_numpy()
    return out


def _scorer_source(engine: LLMAddressScorer, n_addresses: int) -> str:
    """What actually produced the features, rather than what was asked for.

    `LLMAddressScorer.assess` consults its disk cache **before** it checks `enabled`, so a cache
    left behind by an earlier keyed run is served even with no `ANTHROPIC_API_KEY` present and
    even with `use_llm=False`. Reading the source off `engine.enabled` would then label those
    numbers `heuristic` when Claude produced them -- precisely the mislabelled provenance
    ADR-0007's Consequences section puts on the record.

    `fallbacks` counts every assessment that fell through to `heuristic_assess`, for any reason;
    the rest came from the API or from its cache.
    """
    if engine.fallbacks == n_addresses:
        return "heuristic"
    if engine.fallbacks == 0:
        return "llm"
    return "mixed"


def _one_world(
    seed: int,
    margin_rate: float,
    n_live: int,
    n_history: int,
    epsilon: float,
    use_llm: bool,
) -> tuple[dict[str, dict[str, float]], str, int, int]:
    """Held-out AUC and decision value for every arm, in one independent world."""
    scenario = build_scenario(
        n_history=n_history, n_live=n_live, epsilon=epsilon, seed=seed
    )
    econ = MerchantEconomics(margin_rate=margin_rate)
    cfg = replace(scenario.cfg, margin_rate=margin_rate)

    live = scenario.live.copy()
    live["contribution_margin"] = econ.margin(live)

    # The scorer reads text and nothing else, so it is run once over the whole population and
    # indexed by order_id. `use_llm=True` self-detects the API key and degrades to
    # `heuristic_assess`; with no key in this environment the heuristic IS the measured path.
    engine = LLMAddressScorer(enabled=None if use_llm else False)
    addr = score_addresses(live["address_text"], use_llm=use_llm, scorer=engine)
    addr.index = pd.Index(live["order_id"].to_numpy())
    source = _scorer_source(engine, len(live))

    # Same split idiom as compare.py and uplift_compare.py: a coin flip per order, taken from a
    # generator seeded by the world seed, partitioning by order_id so the log and the population
    # split identically.
    rng = np.random.default_rng(seed)
    in_train = rng.random(len(live)) < 0.5
    train_ids = set(live.loc[in_train, "order_id"])

    log = scenario.log_exploring
    is_train_row = log["order_id"].isin(train_ids).to_numpy()
    train_log = _attach_scorer_features(log.loc[is_train_row], addr)
    test_log = _attach_scorer_features(log.loc[~is_train_row], addr)
    test_pop = _attach_scorer_features(live.loc[~in_train].reset_index(drop=True), addr)

    def net(score_fn) -> float:
        policy = EVPolicy(score_fn, econ, epsilon=0.0)
        decisions = log_decisions(policy, test_pop, cfg, np.random.default_rng(seed + 5))
        return oracle_ledger(decisions, test_pop, cfg, policy.name).net_rupees

    out: dict[str, dict[str, float]] = {}
    for arm in ARMS:
        model = RiskModel(features=FEATURE_SETS[arm]).fit(train_log)
        out[arm] = {"auc": model.auc(test_log), "net_rupees": net(model.score)}

    n_test_shipped = int((test_log["action"] == "ship_cod").sum())
    n_train_shipped = int((train_log["action"] == "ship_cod").sum())
    return out, source, n_test_shipped, n_train_shipped


# --- the gate -------------------------------------------------------------------------------


def run_address_gate(
    margin_rate: float = 0.10,
    seeds: tuple[int, ...] = (11, 22, 33, 44, 55),
    n_live: int = 60_000,
    n_history: int = 30_000,
    epsilon: float = 0.10,
    use_llm: bool = True,
) -> AddressGateResult:
    """Run the ADR-0007 gate across independent worlds. A single-world win is not a result.

    Deterministic: every world is a pure function of its seed, and the seeds default to the same
    `(11, 22, 33, 44, 55)` the other two gates use.
    """
    if len(seeds) < 2:
        raise ValueError(f"a paired gate needs at least 2 worlds, got {len(seeds)}")

    rows = [_one_world(s, margin_rate, n_live, n_history, epsilon, use_llm) for s in seeds]
    worlds = [r[0] for r in rows]
    sources = {r[1] for r in rows}
    source = sources.pop() if len(sources) == 1 else "mixed"

    def per_world(arm: str, metric: str) -> np.ndarray:
        return np.array([w[arm][metric] for w in worlds], dtype=float)

    auc_vs_baseline = {
        arm: paired_difference(per_world(arm, "auc"), per_world(BASELINE_ARM, "auc"))
        for arm in ARMS
        if arm != BASELINE_ARM
    }
    value_vs_baseline = {
        arm: paired_difference(
            per_world(arm, "net_rupees"), per_world(BASELINE_ARM, "net_rupees")
        )
        for arm in ARMS
        if arm != BASELINE_ARM
    }

    table = pd.DataFrame(
        [
            {
                "arm": arm,
                "label": HUMAN_LABELS[arm],
                "auc_mean": float(per_world(arm, "auc").mean()),
                "auc_sd": float(per_world(arm, "auc").std(ddof=1)),
                "auc_vs_baseline": (
                    0.0 if arm == BASELINE_ARM else auc_vs_baseline[arm].mean
                ),
                "net_rupees_mean": float(per_world(arm, "net_rupees").mean()),
                "net_rupees_sd": float(per_world(arm, "net_rupees").std(ddof=1)),
                "net_rupees_vs_baseline": (
                    0.0 if arm == BASELINE_ARM else value_vs_baseline[arm].mean
                ),
            }
            for arm in ARMS
        ]
    )

    return AddressGateResult(
        margin_rate=margin_rate,
        n_worlds=len(seeds),
        seeds=tuple(seeds),
        table=table,
        auc_vs_baseline=auc_vs_baseline,
        value_vs_baseline=value_vs_baseline,
        scorer_source=source,
        n_test_orders=int(np.mean([r[2] for r in rows])),
        n_train_orders=int(np.mean([r[3] for r in rows])),
    )


def defect_rto_correlation(
    seeds: tuple[int, ...] = (11, 22, 33, 44, 55), n_live: int = 60_000
) -> PairedDifference:
    """corr(observable address defects, RTO) across worlds -- ADR-0007's reversal condition.

    ADR-0007 stakes its whole "condition, not a verdict" framing on this number being about 0.058
    in our world, and says an address scorer pays for itself at roughly r >= 0.10. That is a
    claim about the DGP, so it is worth being able to recompute rather than quote. Expressed as a
    paired difference against the r = 0.10 threshold, so the CI is directly readable: a CI that
    excludes zero and lies below it means our world is on the wrong side of the reversal
    condition, decisively.
    """
    values = []
    for seed in seeds:
        scenario = build_scenario(n_history=1_000, n_live=n_live, seed=seed)
        live = scenario.live
        r = float(
            np.corrcoef(
                live["address_defect_count"].to_numpy(dtype=float),
                live["y_rto__ship_cod"].to_numpy(dtype=float),
            )[0, 1]
        )
        values.append(r)
    return paired_difference_of(np.array(values) - 0.10)
