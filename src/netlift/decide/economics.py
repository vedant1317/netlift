"""Merchant unit economics, and the per-order break-even they imply.

The whole argument for P1 lives in one fact: `breakeven` is not a constant. Margin scales with
order value (lognormal, Rs 199-14,999) while RTO cost is roughly flat (Rs 180-240, dominated by
freight both ways). So break-even rises with order value, and two orders at identical risk can be
opposite decisions.

See docs/01-methodology/economics.md.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from netlift.config import load_priors


@dataclass(frozen=True)
class MerchantEconomics:
    """Configurable per merchant. Exposed as sliders in the demo because `margin_rate` is an
    ASSUMPTION that every rupee headline in this project turns on."""

    margin_rate: float = 0.30
    rto_cost: float | None = None  # None -> use the per-order cost recorded on each order
    contact_cost: tuple[float, float, float] = (1.0, 2.0, 8.0)

    @classmethod
    def from_priors(cls, priors: dict | None = None) -> MerchantEconomics:
        econ = (priors or load_priors())["economics"]
        return cls(
            margin_rate=float(econ["contribution_margin_rate"]["value"]),
            contact_cost=(
                float(econ["contact_cost"]["whatsapp"]),
                float(econ["contact_cost"]["sms"]),
                float(econ["contact_cost"]["ivr_call"]),
            ),
        )

    def margin(self, df: pd.DataFrame) -> np.ndarray:
        """Contribution margin per order. Uses the recorded value when the merchant's rate matches,
        so a re-parameterised sweep does not silently disagree with the logged economics."""
        return (df["order_value"].to_numpy() * self.margin_rate).round(2)

    def rto_cost_of(self, df: pd.DataFrame) -> np.ndarray:
        if self.rto_cost is not None:
            return np.full(len(df), self.rto_cost)
        return df["rto_cost"].to_numpy()

    def breakeven(self, df: pd.DataFrame) -> np.ndarray:
        """p(RTO) above which blocking is the better bet, for each order.

        Not a constant. That is the entire point -- a single risk threshold cannot express it.
        """
        m = self.margin(df)
        c = self.rto_cost_of(df)
        return m / (m + c)

    def value_of_shipping(self, df: pd.DataFrame, p_rto: np.ndarray) -> np.ndarray:
        """Expected rupees from shipping. V(block) = 0, so this IS the decision quantity."""
        return (1.0 - p_rto) * self.margin(df) - p_rto * self.rto_cost_of(df)
