"""The P2 gate: does uplift targeting beat propensity targeting under a contact budget?

ORACLE. Scores assignments against the simulator's true treatment effects, so it lives behind the
same boundary as `ledger.py` and never touches the product path.

The gate was written into docs/02-architecture/lld/uplift.md before any of this was measured.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from netlift.decide.economics import MerchantEconomics
from netlift.eval.stats import PairedDifference, paired_difference_of
from netlift.models.risk import RiskModel
from netlift.scenario import build_scenario
from netlift.uplift.assign import (
    Assignment,
    assign_under_budget,
    contact_cost,
    propensity_baseline,
    propensity_baseline_best_channel,
)
from netlift.uplift.tlearner import TLearner, oracle_uplift

ARMS = ("propensity_ivr", "propensity_best_channel", "netlift_uplift", "oracle_uplift")


def realised_effect(
    assignment: Assignment, df: pd.DataFrame, economics: MerchantEconomics
) -> dict[str, float]:
    """True rupee effect of an assignment, from the simulator's counterfactuals."""
    stake = economics.margin(df) + economics.rto_cost_of(df)
    gain = np.zeros(len(df))
    spend = 0.0
    prevented = 0.0
    for arm in np.unique(assignment.action):
        if arm == "":
            continue
        mask = assignment.action == arm
        uplift = (df["p_rto__ship_cod"].to_numpy() - df[f"p_rto__{arm}"].to_numpy())[mask]
        cost = contact_cost(df, economics, arm)[mask]
        gain[mask] = uplift * stake[mask] - cost
        spend += float(cost.sum())
        prevented += float(uplift.sum())
    return {
        "net_rupees": float(gain.sum()),
        "spend": spend,
        "rtos_prevented": prevented,
        "per_100": (prevented / spend * 100) if spend > 0 else 0.0,
        "contacted": int(assignment.contacted.sum()),
    }


@dataclass(frozen=True)
class UpliftComparison:
    budget_per_order: float
    table: pd.DataFrame
    uplift_minus_propensity_per100: float
    uplift_minus_propensity_net: float
    difference: PairedDifference
    """Paired across-world test on RTOs per Rs 100. See ADR-0009."""
    net_difference: PairedDifference
    """The same test on net rupees."""
    n_worlds: int

    @property
    def gate_passed(self) -> bool:
        """Pre-registered: uplift must beat propensity targeting on RTOs per Rs 100.

        Beating means a significant difference *in uplift's favour* -- a significant loss is
        not a pass, which the old `sigma > 2.0` would also have got right only by accident of
        sign.
        """
        return self.difference.significant and self.difference.favours_a

    @property
    def oracle_beats_propensity(self) -> bool:
        """Whether the STRUCTURE is exploitable at all, independent of our model."""
        m = self.table.set_index("arm")["net_rupees"]
        return bool(m["oracle_uplift"] > m["propensity_best_channel"])


def _one_world(seed: int, budget_per_order: float, margin_rate: float, n_live: int) -> dict:
    scenario = build_scenario(n_history=10_000, n_live=n_live, seed=seed)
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
    # Average uplift per arm is available from the same pilot without any per-order model, so the
    # baseline gets it too. Withholding it would beat a strawman on channel choice.
    average = {arm: float(uplift[arm].mean()) for arm in learner.arms}
    scores = risk.score(test)

    assignments = {
        "propensity_ivr": propensity_baseline(scores, test, econ, budget, "ivr"),
        "propensity_best_channel": propensity_baseline_best_channel(
            scores, test, econ, budget, average
        ),
        "netlift_uplift": assign_under_budget(uplift, test, econ, budget),
        "oracle_uplift": assign_under_budget(oracle_uplift(test), test, econ, budget),
    }
    return {name: realised_effect(a, test, econ) for name, a in assignments.items()}


def compare_uplift(
    budget_per_order: float = 1.0,
    seeds: tuple[int, ...] = (11, 22, 33, 44, 55),
    margin_rate: float = 0.10,
    n_live: int = 40_000,
) -> UpliftComparison:
    rows = [_one_world(s, budget_per_order, margin_rate, n_live) for s in seeds]
    table = pd.DataFrame(
        [
            {
                "arm": arm,
                **{
                    metric: float(np.mean([r[arm][metric] for r in rows]))
                    for metric in ("contacted", "spend", "rtos_prevented", "per_100", "net_rupees")
                },
            }
            for arm in ARMS
        ]
    )
    diff = np.array([r["netlift_uplift"]["per_100"] for r in rows]) - np.array(
        [r["propensity_best_channel"]["per_100"] for r in rows]
    )
    difference = paired_difference_of(diff)
    net_diff = np.array([r["netlift_uplift"]["net_rupees"] for r in rows]) - np.array(
        [r["propensity_best_channel"]["net_rupees"] for r in rows]
    )
    net_difference = paired_difference_of(net_diff)
    return UpliftComparison(
        budget_per_order=budget_per_order,
        table=table,
        uplift_minus_propensity_per100=difference.mean,
        uplift_minus_propensity_net=net_difference.mean,
        difference=difference,
        net_difference=net_difference,
        n_worlds=len(seeds),
    )
