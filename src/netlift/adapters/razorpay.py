"""The Razorpay boundary: test-mode Orders, Payment Links, and verified webhooks.

Deliberately thin. It normalises payloads and hands them to `decide/`; it never decides anything,
because business logic on an integration boundary is how integrations become unreplaceable.

Deliberately honest about where it stops: Razorpay exposes no RTO-scoring API -- that surface is
dashboard-only -- so NetLift computes its own score and the logistics feed is simulated.

Contract: docs/02-architecture/lld/adapters.md
Research: docs/04-operations/razorpay-integration.md
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

# Imported for its side effect: netlift.config loads .env before anything reads os.environ.
from netlift import config as _config  # noqa: F401

TEST_KEY_PREFIX = "rzp_test_"
SIGNATURE_HEADER = "X-Razorpay-Signature"


class LiveKeyRefused(RuntimeError):
    """Raised when a non-test key is supplied.

    This project creates orders and payment links. Pointed at a live account it would create real
    ones. There is deliberately no override flag.
    """


def rupees_to_paise(rupees: float) -> int:
    """Razorpay takes currency subunits. Rounded half-up, once, at the boundary."""
    return int(Decimal(str(rupees)).quantize(Decimal("0.01"), ROUND_HALF_UP) * 100)


def paise_to_rupees(paise: int) -> float:
    return float(Decimal(paise) / 100)


def verify_webhook_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    """HMAC-SHA256 over the RAW request body, compared in constant time.

    Two details that are easy to get wrong and silent when wrong:
      * the raw bytes are hashed, never a re-serialised dict -- `json.dumps(json.loads(body))`
        changes whitespace and key order, and the signature will not match;
      * `hmac.compare_digest`, not `==` -- a naive comparison on an HMAC is a timing oracle.
    """
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def sign_payload(raw_body: bytes, secret: str) -> str:
    """Sign a payload as Razorpay would. Used to build fixtures and to test verification."""
    return hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class RazorpayConfig:
    """Credentials. Secrets are `repr=False` so they cannot be printed by accident.

    The default dataclass repr printed `key_secret` in full, and it reached a terminal on Day 15
    during setup. A credential that is one careless print away from a log or a screen share is a
    credential that will eventually end up in one -- so the type refuses to render it at all.
    """

    key_id: str
    key_secret: str = field(repr=False, default="")
    webhook_secret: str = field(repr=False, default="")

    def __repr__(self) -> str:
        return (
            f"RazorpayConfig(key_id={self.key_id!r}, "
            f"key_secret={'<set>' if self.key_secret else '<unset>'}, "
            f"webhook_secret={'<set>' if self.webhook_secret else '<unset>'})"
        )

    def __post_init__(self) -> None:
        if self.key_id and not self.key_id.startswith(TEST_KEY_PREFIX):
            raise LiveKeyRefused(
                f"key_id must start with {TEST_KEY_PREFIX!r}; refusing to run against a live "
                "account because this creates orders and payment links"
            )

    @property
    def is_test_mode(self) -> bool:
        return self.key_id.startswith(TEST_KEY_PREFIX)

    @classmethod
    def from_env(cls) -> RazorpayConfig | None:
        """Returns None when unconfigured, so the caller falls back to fixtures."""
        key_id = os.environ.get("RAZORPAY_KEY_ID", "")
        key_secret = os.environ.get("RAZORPAY_KEY_SECRET", "")
        if not key_id or not key_secret:
            return None
        return cls(
            key_id=key_id,
            key_secret=key_secret,
            webhook_secret=os.environ.get("RAZORPAY_WEBHOOK_SECRET", ""),
        )


@dataclass(frozen=True)
class WebhookEvent:
    """A normalised, verified webhook. `verified=False` means nothing downstream may run."""

    verified: bool
    handled: bool
    event: str
    order_id: str
    razorpay_order_id: str
    amount_rupees: float
    payload: dict[str, Any] = field(repr=False, default_factory=dict)
    reason: str = ""


HANDLED_EVENTS = ("order.paid", "payment.captured", "payment.failed", "payment_link.paid")


@dataclass
class RazorpayAdapter:
    """Test-mode Razorpay client, or a fixture-backed stand-in when unconfigured."""

    config: RazorpayConfig | None = None
    _client: Any = field(default=None, repr=False)

    @classmethod
    def from_env(cls) -> RazorpayAdapter:
        return cls(config=RazorpayConfig.from_env())

    @property
    def live(self) -> bool:
        """True only when real test-mode calls are possible."""
        if self.config is None:
            return False
        try:
            import razorpay  # noqa: F401
        except ImportError:
            return False
        return True

    def _get_client(self) -> Any:
        if self._client is None:
            import razorpay

            assert self.config is not None
            self._client = razorpay.Client(auth=(self.config.key_id, self.config.key_secret))
        return self._client

    # --- outbound ---------------------------------------------------------------------

    def create_order(
        self, order_id: str, order_value: float, notes: dict[str, str] | None = None
    ) -> dict[str, Any]:
        """Create a test-mode Order. Falls back to a fixture-shaped response when unconfigured."""
        payload = {
            "amount": rupees_to_paise(order_value),
            "currency": "INR",
            "receipt": order_id,
            "notes": notes or {},
        }
        if not self.live:
            from netlift.adapters.fixtures import fixture_order

            return fixture_order(order_id, payload)
        return self._get_client().order.create(payload)

    def create_payment_link(
        self,
        order_id: str,
        amount: float,
        discount_pct: float = 0.0,
        description: str = "Prepay and save",
    ) -> dict[str, Any]:
        """A Payment Link for the COD -> prepaid conversion intervention."""
        discounted = amount * (1.0 - discount_pct)
        payload = {
            "amount": rupees_to_paise(discounted),
            "currency": "INR",
            "description": description,
            "reference_id": order_id,
            "notes": {"netlift_intervention": "prepaid_offer", "discount_pct": str(discount_pct)},
        }
        if not self.live:
            from netlift.adapters.fixtures import fixture_payment_link

            return fixture_payment_link(order_id, payload)
        return self._get_client().payment_link.create(payload)

    # --- inbound ----------------------------------------------------------------------

    def handle_webhook(self, raw_body: bytes, signature: str) -> WebhookEvent:
        """Verify, then normalise. An unverified webhook is never processed."""
        secret = self.config.webhook_secret if self.config else ""
        if not secret:
            from netlift.adapters.fixtures import FIXTURE_WEBHOOK_SECRET

            secret = FIXTURE_WEBHOOK_SECRET

        if not verify_webhook_signature(raw_body, signature, secret):
            return WebhookEvent(
                verified=False,
                handled=False,
                event="",
                order_id="",
                razorpay_order_id="",
                amount_rupees=0.0,
                reason="signature mismatch",
            )

        try:
            body = json.loads(raw_body)
        except json.JSONDecodeError:
            return WebhookEvent(
                verified=True,
                handled=False,
                event="",
                order_id="",
                razorpay_order_id="",
                amount_rupees=0.0,
                reason="body is not valid JSON",
            )

        event = body.get("event", "")
        entity = _first_entity(body)
        return WebhookEvent(
            verified=True,
            handled=event in HANDLED_EVENTS,
            event=event,
            order_id=str(entity.get("receipt") or entity.get("reference_id") or ""),
            razorpay_order_id=str(entity.get("id", "")),
            amount_rupees=paise_to_rupees(int(entity.get("amount", 0) or 0)),
            payload=body,
            reason="" if event in HANDLED_EVENTS else f"unhandled event {event!r}",
        )


def _first_entity(body: dict[str, Any]) -> dict[str, Any]:
    """Pull the entity carrying our own reference out of payload.<type>.entity.

    An `order.paid` webhook nests BOTH a payment and an order entity. Only the order carries
    `receipt` -- our order id -- while the payment carries `order_id`. Taking whichever comes
    first in dict order would silently return an empty order id for half the event types.
    """
    entities = [
        w["entity"]
        for w in (body.get("payload") or {}).values()
        if isinstance(w, dict) and isinstance(w.get("entity"), dict)
    ]
    for entity in entities:
        if entity.get("receipt") or entity.get("reference_id"):
            return entity
    return entities[0] if entities else {}
