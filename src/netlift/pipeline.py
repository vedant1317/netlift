"""The live decision path: a webhook arrives, a rupee-denominated decision comes out.

This is the product, assembled. Everything else in the repo either feeds it (simulator, risk
model, economics) or measures it (the evaluation harness).

    Razorpay webhook -> verify -> enrich -> score -> EV decide -> act -> log

The exploration arm's propensity is recorded HERE, at decision time, and never recomputed. That
is what makes the honest ledger computable later.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd

from netlift.adapters.razorpay import RazorpayAdapter, WebhookEvent
from netlift.config import get_seed
from netlift.decide.economics import MerchantEconomics
from netlift.llm.address import AddressAssessment, LLMAddressScorer
from netlift.models.risk import RiskModel


@dataclass(frozen=True)
class Decision:
    """One order's outcome, with the arithmetic that produced it."""

    order_id: str
    action: Literal["ship_cod", "block", "prepaid_offer"]
    p_rto: float
    breakeven: float
    ev_ship: float
    margin: float
    rto_cost: float
    justification: str
    propensity: float
    explored: bool
    address_text: str = ""
    address: AddressAssessment | None = None
    razorpay: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def address_note(self) -> str:
        """Explainability only -- these features are NOT in the risk model (ADR-0007)."""
        if self.address is None:
            return ""
        if not self.address.defects:
            return "Address looks complete."
        return (
            f"Address deliverability {self.address.deliverability:.2f} "
            f"({', '.join(self.address.defects)})."
        )


@dataclass
class DecisionPath:
    """Assembles the product. The merchant's own order records stand in for their database."""

    risk: RiskModel
    economics: MerchantEconomics
    orders: pd.DataFrame
    adapter: RazorpayAdapter = field(default_factory=RazorpayAdapter.from_env)
    epsilon: float = 0.10
    address_scorer: LLMAddressScorer | None = None
    score_addresses: bool = True

    def __post_init__(self) -> None:
        # Order ids are strings once they cross a system boundary -- Razorpay echoes `receipt`
        # back as text. Indexing on the native int silently found nothing and produced no
        # decision, with no error. Normalise once, here.
        indexed = self.orders.copy()
        indexed["order_id"] = indexed["order_id"].astype(str)
        self._by_id = indexed.set_index("order_id")
        if self.address_scorer is None:
            self.address_scorer = LLMAddressScorer()

    def decide(self, order_id: Any, rng: np.random.Generator | None = None) -> Decision:
        """Score one order and choose an action, with the exploration arm applied.

        With no `rng`, the exploration draw is seeded from the order id, so **the same order
        always gets the same decision**. That matters twice over: Razorpay retries webhooks, and
        a retry that re-rolled the exploration coin would produce two different actions for one
        order and a propensity that describes neither. It also means a judge refreshing the
        dashboard sees a stable answer.
        """
        rng = rng if rng is not None else self._rng_for(order_id)
        row = self._by_id.loc[[str(order_id)]].reset_index()

        p = float(self.risk.score(row)[0])
        breakeven = float(self.economics.breakeven(row)[0])
        margin = float(self.economics.margin(row)[0])
        rto_cost = float(self.economics.rto_cost_of(row)[0])
        ev_ship = float(self.economics.value_of_shipping(row, np.array([p]))[0])

        would_block = ev_ship < 0.0
        explored = bool(would_block and rng.random() < self.epsilon)
        action: Literal["ship_cod", "block", "prepaid_offer"] = (
            "ship_cod" if (explored or not would_block) else "block"
        )
        # Propensity of the action actually taken, recorded now. Recomputing it later would
        # reflect a newer model rather than the one that made this decision.
        propensity = (
            (self.epsilon if explored else 1.0 - self.epsilon) if would_block else 1.0
        )

        address_text = str(row.get("address_text", pd.Series([""])).iloc[0])
        assessment = (
            self.address_scorer.assess(address_text)
            if self.score_addresses and address_text
            else None
        )

        return Decision(
            order_id=str(order_id),
            action=action,
            p_rto=p,
            breakeven=breakeven,
            ev_ship=ev_ship,
            margin=margin,
            rto_cost=rto_cost,
            justification=self._justify(p, breakeven, margin, ev_ship, would_block, explored),
            propensity=propensity,
            explored=explored,
            address_text=address_text,
            address=assessment,
        )

    def _rng_for(self, order_id: Any) -> np.random.Generator:
        """A per-order generator, stable across processes and runs."""
        digest = hashlib.sha256(f"{get_seed()}:{order_id}".encode()).digest()[:8]
        return np.random.default_rng(int.from_bytes(digest, "big"))

    @staticmethod
    def _justify(
        p: float, breakeven: float, margin: float, ev: float, would_block: bool, explored: bool
    ) -> str:
        if would_block and explored:
            return (
                f"Shipping loses Rs {abs(ev):,.0f} in expectation ({p:.0%} risk against a "
                f"{breakeven:.0%} break-even) -- shipped anyway as a logged exploration order, "
                f"so this decision can be measured honestly."
            )
        if would_block:
            return (
                f"Block: {p:.0%} RTO risk on a Rs {margin:,.0f} margin means shipping loses "
                f"Rs {abs(ev):,.0f} in expectation (break-even is {breakeven:.0%})."
            )
        return (
            f"Ship: {p:.0%} RTO risk is below the {breakeven:.0%} break-even for a "
            f"Rs {margin:,.0f} margin; shipping earns Rs {ev:,.0f} in expectation."
        )

    def handle_webhook(
        self, raw_body: bytes, signature: str, rng: np.random.Generator | None = None
    ) -> tuple[WebhookEvent, Decision | None]:
        """Verify a Razorpay webhook and decide, if it is one we act on.

        An unverified webhook produces no decision. There is no log-a-warning-and-continue path.
        """
        event = self.adapter.handle_webhook(raw_body, signature)
        if not event.verified or not event.handled:
            return event, None
        if str(event.order_id) not in self._by_id.index:
            return event, None
        return event, self.decide(event.order_id, rng)

    def act(self, decision: Decision) -> dict[str, Any]:
        """Carry the decision out against Razorpay. Fixture-backed when unconfigured."""
        if decision.action == "prepaid_offer":
            return self.adapter.create_payment_link(
                order_id=decision.order_id,
                amount=decision.margin / max(self.economics.margin_rate, 1e-9),
                discount_pct=0.10,
            )
        if decision.action == "ship_cod":
            return self.adapter.create_order(
                order_id=decision.order_id,
                order_value=decision.margin / max(self.economics.margin_rate, 1e-9),
                notes={
                    "netlift_action": decision.action,
                    "netlift_p_rto": f"{decision.p_rto:.4f}",
                    "netlift_explored": str(decision.explored),
                },
            )
        return {"action": "block", "order_id": decision.order_id, "razorpay_call": None}
