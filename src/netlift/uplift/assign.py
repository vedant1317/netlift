"""Turning uplift into rupees, and spending a contact budget on the orders worth contacting.

Ranking by uplift alone is wrong: the same reduction in p(RTO) is worth far more on a high-value
order, and a cheap contact that barely helps can still beat an expensive one that helps a lot.
Assignment maximises rupees per rupee spent.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from netlift.decide.economics import MerchantEconomics
from netlift.uplift.tlearner import TREATMENT_ARMS

#: Cost of the prepaid offer is the discount, not a contact fee; handled separately.
PREPAID_ARM = "prepaid_offer"


def treatment_value(
    uplift: np.ndarray, df: pd.DataFrame, economics: MerchantEconomics, action: str
) -> np.ndarray:
    """Expected rupee gain from applying `action`, per order.

        value = uplift x (margin + rto_cost) - cost(action)

    `(margin + rto_cost)` is what a prevented RTO is worth: the margin retained plus the cost
    avoided. That is why the same uplift is worth far more on an expensive order.
    """
    stake = economics.margin(df) + economics.rto_cost_of(df)
    cost = contact_cost(df, economics, action)
    return uplift * stake - cost


def contact_cost(df: pd.DataFrame, economics: MerchantEconomics, action: str) -> np.ndarray:
    if action == PREPAID_ARM:
        # The prepaid offer costs the discount given away, not a per-contact fee.
        return economics.margin(df) * 0.0 + df["order_value"].to_numpy() * 0.10
    costs = dict(zip(("whatsapp", "sms", "ivr"), economics.contact_cost, strict=True))
    return np.full(len(df), costs.get(action, 0.0))


@dataclass(frozen=True)
class Assignment:
    action: np.ndarray  # per order, "" means no contact
    expected_gain: np.ndarray
    cost: np.ndarray

    @property
    def contacted(self) -> np.ndarray:
        return self.action != ""

    @property
    def total_spend(self) -> float:
        return float(self.cost[self.contacted].sum())

    @property
    def total_expected_gain(self) -> float:
        return float(self.expected_gain[self.contacted].sum())


def best_action_per_order(
    uplift: pd.DataFrame, df: pd.DataFrame, economics: MerchantEconomics
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each order, the treatment with the highest expected rupee gain."""
    arms = [a for a in TREATMENT_ARMS if a in uplift.columns]
    values = np.column_stack(
        [treatment_value(uplift[a].to_numpy(), df, economics, a) for a in arms]
    )
    costs = np.column_stack([contact_cost(df, economics, a) for a in arms])
    best = values.argmax(axis=1)
    rows = np.arange(len(df))
    return np.array(arms)[best], values[rows, best], costs[rows, best]


def assign_under_budget(
    uplift: pd.DataFrame, df: pd.DataFrame, economics: MerchantEconomics, budget: float
) -> Assignment:
    """Spend a contact budget where it earns the most per rupee.

    Ranks every (order, channel) PAIR by value-per-rupee, not each order's single best channel.
    Those differ under a budget: an IVR call may be the highest-value action for an order and
    still be the wrong purchase, because eight WhatsApp messages to other orders beat it for the
    same money. Choosing per order first and ranking afterwards silently spends the budget on
    expensive channels -- it lost to a naive "WhatsApp everyone risky" baseline by 3.2 RTOs per
    Rs 100, with a perfect uplift oracle, which is what exposed it.
    See docs/03-build/failures.md, 2026-09-01.

    Orders with negative expected value are never contacted at any budget: a sleeping dog costs
    money twice, once for the contact and again for the RTO it causes.
    """
    arms = [a for a in TREATMENT_ARMS if a in uplift.columns]
    n = len(df)

    values = np.column_stack(
        [treatment_value(uplift[a].to_numpy(), df, economics, a) for a in arms]
    )
    costs = np.column_stack([contact_cost(df, economics, a) for a in arms])
    ratios = np.where(costs > 0, values / np.maximum(costs, 1e-9), np.where(values > 0, np.inf, 0))

    order_idx, arm_idx = np.unravel_index(np.argsort(-ratios, axis=None), ratios.shape)
    action = np.full(n, "", dtype=object)
    gain = np.zeros(n)
    cost = np.zeros(n)
    taken = np.zeros(n, dtype=bool)
    spent = 0.0

    for i, a in zip(order_idx, arm_idx, strict=True):
        if values[i, a] <= 0:
            break  # ratios are sorted, so everything after this is worthless too
        if taken[i] or spent + costs[i, a] > budget:
            continue
        taken[i] = True
        action[i] = arms[a]
        gain[i] = values[i, a]
        cost[i] = costs[i, a]
        spent += costs[i, a]

    return Assignment(action=action.astype(str), expected_gain=gain, cost=cost)


def propensity_baseline(
    risk_scores: np.ndarray,
    df: pd.DataFrame,
    economics: MerchantEconomics,
    budget: float,
    action: str = "ivr",
) -> Assignment:
    """What the market does today: contact the highest-risk orders until the budget runs out.

    This is the bar uplift has to beat. Same budget, same channel; the only difference is WHO
    gets contacted. See `propensity_baseline_best_channel` for the stronger version that also
    gets to choose its channel -- comparing only against the fixed-IVR version would credit
    uplift for channel selection it did not earn.
    """
    cost = contact_cost(df, economics, action)
    order = np.argsort(-risk_scores)
    chosen = np.zeros(len(df), dtype=bool)
    spent = 0.0
    for i in order:
        if spent + cost[i] > budget:
            continue
        chosen[i] = True
        spent += cost[i]
    return Assignment(
        action=np.where(chosen, action, ""),
        expected_gain=np.zeros(len(df)),
        cost=np.where(chosen, cost, 0.0),
    )


def propensity_baseline_best_channel(
    risk_scores: np.ndarray,
    df: pd.DataFrame,
    economics: MerchantEconomics,
    budget: float,
    average_uplift: dict[str, float],
) -> Assignment:
    """Propensity targeting that ALSO picks its channel well.

    Targets by risk, as the market does, but spends on whichever channel has the best average
    uplift per rupee -- information a merchant could get from the same pilot without any
    per-order uplift model. This isolates the value of TARGETING from the value of CHANNEL
    SELECTION, which the fixed-IVR baseline conflates.
    """
    stake = economics.margin(df) + economics.rto_cost_of(df)
    best_arm, best_ratio = None, -np.inf
    for arm, uplift in average_uplift.items():
        cost = contact_cost(df, economics, arm)
        ratio = float(np.mean(uplift * stake / np.maximum(cost, 1e-9)))
        if ratio > best_ratio:
            best_arm, best_ratio = arm, ratio
    assert best_arm is not None
    return propensity_baseline(risk_scores, df, economics, budget, action=best_arm)
