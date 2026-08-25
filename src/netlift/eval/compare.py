"""Policy comparison for falsification condition F3.

ORACLE. Uses potential outcomes to score policies exactly, so it lives behind the same boundary as
`ledger.py` and never touches the product path.

The design was committed before the result (docs/01-methodology/economics.md section 5): five arms
including the null, the bucket bar tuned with the same information NetLift gets, exploration cost
charged to NetLift, and results averaged over multiple worlds with a standard deviation.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from netlift.decide.economics import MerchantEconomics
from netlift.decide.policy import EVPolicy, OracleEVPolicy, ShipAll
from netlift.decide.tuning import tune_bucket_threshold
from netlift.eval.ledger import oracle_ledger
from netlift.eval.stats import PairedDifference, paired_difference_of
from netlift.models.risk import RiskModel
from netlift.scenario import build_scenario
from netlift.sim.policies import log_decisions

ARMS: tuple[str, ...] = ("ship_all", "bucket", "netlift_ev", "netlift_ev_explore", "oracle_ev")


@dataclass(frozen=True)
class ComparisonResult:
    margin_rate: float
    table: pd.DataFrame  # one row per arm: mean, sd of net rupees vs shipping everything
    ev_minus_bucket: float
    ev_minus_bucket_sd: float
    difference: PairedDifference
    """Paired across-world test of EV minus bucket. See ADR-0009."""
    ev_block_rate: float
    bucket_block_rate: float
    bucket_switched_off: int
    n_worlds: int

    @property
    def verdict(self) -> str:
        return self.difference.verdict("EV", "bucket")

    @property
    def gate_passed(self) -> bool:
        """F3: EV must beat the tuned bucket, not merely differ from it."""
        return self.difference.significant and self.difference.favours_a

    @property
    def oracle_share(self) -> float:
        """Fraction of the achievable lift that NetLift actually captures."""
        m = self.table.set_index("arm")["mean"]
        return float(m["netlift_ev"] / m["oracle_ev"]) if m["oracle_ev"] else float("nan")

    @property
    def exploration_cost(self) -> float:
        m = self.table.set_index("arm")["mean"]
        return float(m["netlift_ev"] - m["netlift_ev_explore"])


def _run_world(
    seed: int, margin_rate: float, epsilon: float, n_live: int, n_history: int
) -> dict[str, float]:
    scenario = build_scenario(
        n_history=n_history, n_live=n_live, epsilon=epsilon, seed=seed
    )
    econ = MerchantEconomics(margin_rate=margin_rate)
    live = scenario.live.copy()
    live["contribution_margin"] = econ.margin(live)
    cfg = replace(scenario.cfg, margin_rate=margin_rate)

    rng = np.random.default_rng(seed)
    in_train = rng.random(len(live)) < 0.5
    train_ids = set(live.loc[in_train, "order_id"])
    train_log = scenario.log_exploring[scenario.log_exploring["order_id"].isin(train_ids)]
    model = RiskModel().fit(train_log)

    train_pop = live.loc[in_train].reset_index(drop=True)
    test_pop = live.loc[~in_train].reset_index(drop=True)

    def net(policy, population: pd.DataFrame) -> float:
        log = log_decisions(policy, population, cfg, np.random.default_rng(seed + 5))
        return oracle_ledger(log, population, cfg, policy.name).net_rupees

    tuned = tune_bucket_threshold(model.score, train_pop, net, seed=seed)

    return {
        "ship_all": net(ShipAll(), test_pop),
        "bucket": net(tuned.policy(model.score), test_pop),
        "netlift_ev": net(EVPolicy(model.score, econ, epsilon=0.0), test_pop),
        "netlift_ev_explore": net(EVPolicy(model.score, econ, epsilon=epsilon), test_pop),
        "oracle_ev": net(OracleEVPolicy(econ), test_pop),
        "_ev_block_rate": float((model.score(test_pop) > econ.breakeven(test_pop)).mean()),
        "_bucket_block_rate": tuned.block_rate,
        "_bucket_off": float(tuned.blocks_nothing),
    }


def compare_policies(
    margin_rate: float = 0.10,
    seeds: tuple[int, ...] = (11, 22, 33, 44, 55),
    epsilon: float = 0.10,
    n_live: int = 60_000,
    n_history: int = 30_000,
) -> ComparisonResult:
    """Run the F3 comparison across independent worlds. A single-world win is not a result."""
    rows = [_run_world(s, margin_rate, epsilon, n_live, n_history) for s in seeds]
    table = pd.DataFrame(
        [
            {
                "arm": arm,
                "mean": float(np.mean([r[arm] for r in rows])),
                "sd": float(np.std([r[arm] for r in rows])),
            }
            for arm in ARMS
        ]
    )
    diff = np.array([r["netlift_ev"] for r in rows]) - np.array([r["bucket"] for r in rows])
    difference = paired_difference_of(diff)
    return ComparisonResult(
        margin_rate=margin_rate,
        table=table,
        ev_minus_bucket=difference.mean,
        ev_minus_bucket_sd=difference.sd,
        difference=difference,
        ev_block_rate=float(np.mean([r["_ev_block_rate"] for r in rows])),
        bucket_block_rate=float(np.mean([r["_bucket_block_rate"] for r in rows])),
        bucket_switched_off=int(sum(r["_bucket_off"] for r in rows)),
        n_worlds=len(seeds),
    )


def threshold_spread(population: pd.DataFrame, econ: MerchantEconomics, scores: np.ndarray) -> dict:
    """Why bucketing by risk fails: break-even varies more than risk does.

    A single threshold on p can only separate orders along the risk axis. When the decision is
    dominated by order value -- which enters through break-even, not through p -- that axis is
    close to the wrong one.
    """
    be = econ.breakeven(population)
    return {
        "breakeven_p05": float(np.percentile(be, 5)),
        "breakeven_p95": float(np.percentile(be, 95)),
        "breakeven_spread": float(np.percentile(be, 95) - np.percentile(be, 5)),
        "score_p05": float(np.percentile(scores, 5)),
        "score_p95": float(np.percentile(scores, 95)),
        "score_spread": float(np.percentile(scores, 95) - np.percentile(scores, 5)),
    }
