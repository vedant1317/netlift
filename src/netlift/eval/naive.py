"""Reproductions of the incumbent industry metric, so we beat the real thing.

Razorpay's RTO Insights dashboard reports "Cost Saved by COD Intelligence", derived from the
orders the system blocked:
https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/  (checked 2026-08-23)

We implement two readings. Beating only the most naive one would be a straw man; the charitable
variant is the one that matters, because it is what a competent vendor would actually ship -- and
it is biased for the same structural reason.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class NaiveSaving:
    """What the dashboard would report. Not a measurement -- a count dressed as one."""

    variant: str
    rupees: float
    blocked_orders: int
    description: str


def naive_blocked_count(log: pd.DataFrame) -> NaiveSaving:
    """The literal reading: every blocked order counted as one averted return.

    Assigns Y(ship) = 1 to orders whose outcome was never observed. Cannot be wrong in the
    merchant's favour -- there is no input that would make it too low.
    """
    blocked = log.loc[log["action"] == "block"]
    return NaiveSaving(
        variant="blocked_count",
        rupees=float(blocked["rto_cost"].sum()),
        blocked_orders=len(blocked),
        description="every blocked order counted as an averted RTO",
    )


def naive_risk_weighted(log: pd.DataFrame) -> NaiveSaving:
    """The charitable reading: weight each blocked order by its own predicted risk.

    Strictly better than counting them all, and still structurally wrong: it has no term for the
    margin forgone on genuine customers who were suppressed. The error stays one-directional.
    """
    blocked = log.loc[log["action"] == "block"]
    return NaiveSaving(
        variant="risk_weighted",
        rupees=float((blocked["risk_score"] * blocked["rto_cost"]).sum()),
        blocked_orders=len(blocked),
        description="blocked orders weighted by predicted risk; still no term for forgone margin",
    )


def all_naive_variants(log: pd.DataFrame) -> list[NaiveSaving]:
    return [naive_blocked_count(log), naive_risk_weighted(log)]
