"""Decision policies: per-order expected value, and the bucket threshold it is measured against.

Both implement the same `action_probabilities` contract as the simulator's policies, so they run
through the identical `log_decisions` seam and produce logs the evaluation harness cannot tell
apart. That is deliberate: the comparison must not depend on which code path produced the log.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from netlift.decide.economics import MerchantEconomics
from netlift.sim.world import ACTIONS

ScoreFn = Callable[[pd.DataFrame], np.ndarray]


def _probs(blocked: np.ndarray, epsilon: float, n: int) -> pd.DataFrame:
    """Action distribution for a block/ship policy with a logged exploration arm.

    Only block -> ship is randomised. Orders the policy already ships need no exploration: their
    outcome is observed, and V(block) = 0 is known analytically rather than estimated.
    """
    p = pd.DataFrame(0.0, index=np.arange(n), columns=list(ACTIONS))
    p.loc[blocked, "block"] = 1.0 - epsilon
    p.loc[blocked, "ship_cod"] = epsilon
    p.loc[~blocked, "ship_cod"] = 1.0
    return p


@dataclass
class EVPolicy:
    """Block when shipping loses money in expectation, order by order.

    Consumes the model score directly -- it is not recalibrated, per ADR-0005. The score is
    knowingly biased low on high-risk orders; that bias is reported, not silently corrected.
    """

    score_fn: ScoreFn
    economics: MerchantEconomics
    epsilon: float = 0.10
    name: str = "netlift_ev"

    def evaluate(self, df: pd.DataFrame) -> pd.DataFrame:
        """Per-order economics behind the decision. This is what the dashboard renders."""
        p = self.score_fn(df)
        ev_ship = self.economics.value_of_shipping(df, p)
        return pd.DataFrame(
            {
                "p_rto": p,
                "breakeven": self.economics.breakeven(df),
                "margin": self.economics.margin(df),
                "rto_cost": self.economics.rto_cost_of(df),
                "ev_ship": ev_ship,
                "ev_block": 0.0,
                "block": ev_ship < 0.0,
            }
        )

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        return _probs(self.evaluate(df)["block"].to_numpy(), self.epsilon, len(df))

    def justify(self, df: pd.DataFrame) -> list[str]:
        """One rupee-denominated sentence per order.

        A risk bucket cannot produce this sentence, which is the point: the output is a decision
        with its arithmetic attached, not a colour.
        """
        e = self.evaluate(df)
        out = []
        for _, r in e.iterrows():
            if r.block:
                out.append(
                    f"Block: {r.p_rto:.0%} RTO risk on a Rs {r.margin:,.0f} margin means shipping "
                    f"loses Rs {abs(r.ev_ship):,.0f} in expectation "
                    f"(break-even is {r.breakeven:.0%})."
                )
            else:
                out.append(
                    f"Ship: {r.p_rto:.0%} RTO risk is below the {r.breakeven:.0%} break-even for a "
                    f"Rs {r.margin:,.0f} margin; shipping earns Rs {r.ev_ship:,.0f} in expectation."
                )
        return out


@dataclass
class BucketPolicy:
    """A single risk threshold -- the architecture every vendor in this market ships.

    This is the bar for falsification condition F3, and it is tuned with the SAME information
    NetLift gets (the honest ledger). Handicapping it to the dashboard metric would rig the
    comparison.
    """

    score_fn: ScoreFn
    threshold: float
    epsilon: float = 0.10
    name: str = "bucket"

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        return _probs(self.score_fn(df) >= self.threshold, self.epsilon, len(df))


@dataclass
class ShipAll:
    """The null. If nothing beats this, the whole product category is pointless."""

    name: str = "ship_all"
    epsilon: float = 0.0

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        return _probs(np.zeros(len(df), dtype=bool), 0.0, len(df))


@dataclass
class OracleEVPolicy:
    """Per-order EV using the TRUE p(RTO). Simulation only -- an upper bound, not a candidate.

    Its purpose is to separate two questions that otherwise get conflated: is the decision RULE
    right, and is the MODEL good enough to exploit it?
    """

    economics: MerchantEconomics
    epsilon: float = 0.0
    name: str = "oracle_ev"
    _column: str = field(default="p_rto__ship_cod", repr=False)

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        p = df[self._column].to_numpy()
        ev_ship = self.economics.value_of_shipping(df, p)
        return _probs(ev_ship < 0.0, self.epsilon, len(df))
