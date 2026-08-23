"""Recorded Razorpay payloads, so the whole path -- signature verification included -- runs
without credentials.

Same discipline as the address scorer's deterministic fallback, and for the same reason: a demo
that depends on a live network call is a demo that fails live.

Shapes follow the documented Razorpay responses. Ids are obviously fake so nobody mistakes a
fixture run for a live one.
"""

from __future__ import annotations

import json
from typing import Any

from netlift.adapters.razorpay import rupees_to_paise, sign_payload

#: Not a secret. Fixtures are signed with it so verification is exercised offline.
FIXTURE_WEBHOOK_SECRET = "netlift_fixture_secret_not_a_real_key"

FIXTURE_ACCOUNT = "acc_FIXTURExxxxxxx"


def _fake_id(prefix: str, order_id: str) -> str:
    return f"{prefix}_FIXTURE{abs(hash(order_id)) % 10**10:010d}"


def fixture_order(order_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Shaped like a real `order.create` response, marked as a fixture."""
    return {
        "id": _fake_id("order", order_id),
        "entity": "order",
        "amount": payload["amount"],
        "amount_paid": 0,
        "amount_due": payload["amount"],
        "currency": payload["currency"],
        "receipt": payload["receipt"],
        "status": "created",
        "attempts": 0,
        "notes": payload.get("notes", {}),
        "created_at": 1789000000,
        "_netlift_fixture": True,
    }


def fixture_payment_link(order_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    link_id = _fake_id("plink", order_id)
    return {
        "id": link_id,
        "entity": "payment_link",
        "amount": payload["amount"],
        "currency": payload["currency"],
        "description": payload["description"],
        "reference_id": payload["reference_id"],
        "short_url": f"https://rzp.io/i/{link_id[-8:]}",
        "status": "created",
        "notes": payload.get("notes", {}),
        "created_at": 1789000000,
        "_netlift_fixture": True,
    }


def make_webhook(
    event: str,
    order_id: Any,
    amount_rupees: float,
    secret: str = FIXTURE_WEBHOOK_SECRET,
) -> tuple[bytes, str]:
    """Build a signed webhook exactly as Razorpay would send it.

    Returns the RAW bytes and the signature. Tests and the demo must pass those bytes through
    unchanged -- re-serialising the parsed dict changes whitespace and breaks the signature,
    which is the most common way this integration fails in production.
    """
    # numpy scalars are not JSON-serialisable and pandas hands them out everywhere. Coerce at
    # the boundary rather than discovering it in the first live webhook.
    order_id = str(order_id)
    paise = rupees_to_paise(float(amount_rupees))
    order_entity = {
        "id": _fake_id("order", order_id),
        "entity": "order",
        "amount": paise,
        "amount_paid": paise if event in ("order.paid", "payment_link.paid") else 0,
        "currency": "INR",
        "receipt": order_id,
        "status": "paid" if event == "order.paid" else "attempted",
    }
    payment_entity = {
        "id": _fake_id("pay", order_id),
        "entity": "payment",
        "amount": paise,
        "currency": "INR",
        "status": "captured" if event == "payment.captured" else "failed",
        "order_id": order_entity["id"],
        "method": "upi",
        "error_code": None if event != "payment.failed" else "BAD_REQUEST_ERROR",
    }
    body = {
        "entity": "event",
        "account_id": FIXTURE_ACCOUNT,
        "event": event,
        "contains": ["order", "payment"],
        # Payment first, deliberately: only the order entity carries `receipt`, so this ordering
        # would break a naive "take the first entity" reader.
        "payload": {"payment": {"entity": payment_entity}, "order": {"entity": order_entity}},
        "created_at": 1789000000,
    }
    raw = json.dumps(body, separators=(",", ":")).encode()
    return raw, sign_payload(raw, secret)
