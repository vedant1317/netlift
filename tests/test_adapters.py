"""Tests for the Razorpay boundary and the live decision path.

Signature verification is pure HMAC, so it is fully testable without credentials -- which is
fortunate, because there were none during the build. Everything here runs offline.
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import numpy as np
import pytest

from netlift.adapters import razorpay as rzp_module
from netlift.adapters.fixtures import FIXTURE_WEBHOOK_SECRET, make_webhook
from netlift.adapters.razorpay import (
    TEST_KEY_PREFIX,
    LiveKeyRefused,
    RazorpayAdapter,
    RazorpayConfig,
    paise_to_rupees,
    rupees_to_paise,
    sign_payload,
    verify_webhook_signature,
)
from netlift.decide.economics import MerchantEconomics
from netlift.models.risk import RiskModel
from netlift.pipeline import DecisionPath
from netlift.scenario import build_scenario


@pytest.fixture(scope="session")
def scn():
    return build_scenario(n_history=10_000, n_live=15_000)


@pytest.fixture(scope="session")
def path(scn):
    """Always fixture-backed, never the ambient environment.

    `DecisionPath` defaults its adapter to `RazorpayAdapter.from_env()`. Once real test-mode keys
    exist in .env, that default would make the suite behave differently on a developer's machine
    than in CI -- and `act()` on a ship decision would create real orders. A test suite whose
    behaviour depends on ambient credentials is not a test suite.
    """
    return DecisionPath(
        risk=RiskModel().fit(scn.log_exploring),
        economics=MerchantEconomics(margin_rate=0.10),
        orders=scn.live,
        epsilon=0.10,
        adapter=RazorpayAdapter(config=None),
    )


# --- the safety guard ----------------------------------------------------------------------


def test_live_keys_are_refused() -> None:
    """This code creates orders and payment links. Pointed at a live account it creates real
    ones. There is deliberately no override."""
    with pytest.raises(LiveKeyRefused):
        RazorpayConfig(key_id="rzp_live_abc123", key_secret="s", webhook_secret="w")


def test_test_keys_are_accepted() -> None:
    cfg = RazorpayConfig(key_id=f"{TEST_KEY_PREFIX}abc123", key_secret="s", webhook_secret="w")
    assert cfg.is_test_mode


def test_adapter_without_credentials_uses_fixtures() -> None:
    adapter = RazorpayAdapter(config=None)
    assert adapter.live is False
    order = adapter.create_order("ord-1", 1000.0)
    assert order["_netlift_fixture"] is True
    assert order["amount"] == 100_000


# --- signature verification ----------------------------------------------------------------


def test_genuine_signature_verifies() -> None:
    raw, sig = make_webhook("order.paid", "ord-9", 1499.50)
    assert verify_webhook_signature(raw, sig, FIXTURE_WEBHOOK_SECRET)


def test_forged_signature_is_rejected() -> None:
    raw, _ = make_webhook("order.paid", "ord-9", 1499.50)
    assert not verify_webhook_signature(raw, "deadbeef", FIXTURE_WEBHOOK_SECRET)
    assert not verify_webhook_signature(raw, "", FIXTURE_WEBHOOK_SECRET)


def test_tampered_body_is_rejected() -> None:
    raw, sig = make_webhook("order.paid", "ord-9", 1499.50)
    assert not verify_webhook_signature(raw.replace(b"149950", b"100"), sig, FIXTURE_WEBHOOK_SECRET)


def test_wrong_secret_is_rejected() -> None:
    raw, sig = make_webhook("order.paid", "ord-9", 1499.50)
    assert not verify_webhook_signature(raw, sig, "some-other-secret")


def test_reserialising_the_body_breaks_the_signature() -> None:
    """The single most common way this integration fails in production.

    `json.dumps(json.loads(body))` changes whitespace and key order, so the HMAC no longer
    matches. The bytes that arrived must be the bytes that get hashed.
    """
    raw, sig = make_webhook("order.paid", "ord-9", 1499.50)
    reserialised = json.dumps(json.loads(raw)).encode()
    assert reserialised != raw
    assert not verify_webhook_signature(reserialised, sig, FIXTURE_WEBHOOK_SECRET)


def test_comparison_is_constant_time() -> None:
    """A naive `==` on an HMAC is a timing oracle, and it is one line to avoid."""
    source = Path(inspect.getfile(rzp_module)).read_text()
    assert "hmac.compare_digest" in source


def test_signing_round_trips() -> None:
    body = b'{"event":"order.paid"}'
    assert verify_webhook_signature(body, sign_payload(body, "sec"), "sec")


# --- amounts -------------------------------------------------------------------------------


def test_amounts_cross_the_boundary_in_paise() -> None:
    assert rupees_to_paise(1499.50) == 149_950
    assert rupees_to_paise(199) == 19_900
    assert rupees_to_paise(0.005) == 1  # half-up, once, at the boundary
    assert paise_to_rupees(149_950) == 1499.50


# --- payload normalisation -----------------------------------------------------------------


def test_order_paid_reads_the_order_entity_not_the_payment() -> None:
    """Regression for 2026-08-31.

    An `order.paid` webhook nests both a payment and an order entity, and only the order carries
    `receipt`. Taking whichever came first in dict order returned an empty order id.
    """
    raw, sig = make_webhook("order.paid", "ord-77", 500.0)
    body = json.loads(raw)
    assert list(body["payload"].keys())[0] == "payment", "fixture must put payment first"
    event = RazorpayAdapter(config=None).handle_webhook(raw, sig)
    assert event.order_id == "ord-77"
    assert event.amount_rupees == 500.0


def test_unhandled_event_is_not_an_error() -> None:
    raw, sig = make_webhook("payment.authorized", "ord-1", 100.0)
    event = RazorpayAdapter(config=None).handle_webhook(raw, sig)
    assert event.verified and not event.handled
    assert "unhandled" in event.reason


def test_malformed_json_is_survivable() -> None:
    raw = b"{not json"
    sig = sign_payload(raw, FIXTURE_WEBHOOK_SECRET)
    event = RazorpayAdapter(config=None).handle_webhook(raw, sig)
    assert event.verified and not event.handled
    assert "JSON" in event.reason


# --- the live decision path ----------------------------------------------------------------


def test_unverified_webhook_produces_no_decision(path, scn) -> None:
    """There is no log-a-warning-and-continue path."""
    raw, _ = make_webhook("order.paid", scn.live["order_id"].iloc[0], 500.0)
    event, decision = path.handle_webhook(raw, "forged")
    assert not event.verified
    assert decision is None


def test_verified_webhook_produces_a_decision(path, scn) -> None:
    row = scn.live.iloc[0]
    raw, sig = make_webhook("order.paid", row["order_id"], row["order_value"])
    event, decision = path.handle_webhook(raw, sig)
    assert event.verified
    assert decision is not None
    assert decision.action in ("ship_cod", "block", "prepaid_offer")


def test_order_id_survives_the_string_boundary(path, scn) -> None:
    """Regression for 2026-08-31.

    Order ids are ints internally and come back from Razorpay as text in `receipt`. Indexing on
    the native int found nothing and returned no decision, silently.
    """
    row = scn.live.iloc[5]
    assert isinstance(row["order_id"], np.integer | int)
    raw, sig = make_webhook("order.paid", row["order_id"], row["order_value"])
    _, decision = path.handle_webhook(raw, sig)
    assert decision is not None
    assert decision.order_id == str(row["order_id"])


def test_propensity_matches_the_action_taken(path, scn) -> None:
    """The exploration arm is only honest if the propensity recorded is the one used."""
    rng = np.random.default_rng(0)
    for order_id in scn.live["order_id"].head(200):
        d = path.decide(order_id, rng)
        if d.ev_ship >= 0:
            assert d.action == "ship_cod" and d.propensity == 1.0 and not d.explored
        elif d.explored:
            assert d.action == "ship_cod" and d.propensity == pytest.approx(path.epsilon)
        else:
            assert d.action == "block" and d.propensity == pytest.approx(1 - path.epsilon)


def test_exploration_only_converts_block_into_ship(path, scn) -> None:
    """Never the other way. The harm falls on freight, not on a wrongly denied customer."""
    rng = np.random.default_rng(1)
    decisions = [path.decide(o, rng) for o in scn.live["order_id"].head(400)]
    assert all(d.ev_ship < 0 for d in decisions if d.explored)


def test_justification_is_denominated_in_rupees(path, scn) -> None:
    d = path.decide(scn.live["order_id"].iloc[0])
    assert "Rs " in d.justification
    assert "break-even" in d.justification


def test_address_note_is_explainability_only(path, scn) -> None:
    """The scorer is in the product and out of the model (ADR-0007)."""
    from netlift.llm.address import ADDRESS_FEATURES
    from netlift.models.risk import FEATURES

    d = path.decide(scn.live["order_id"].iloc[0])
    assert d.address is not None
    assert isinstance(d.address_note, str)
    assert not (set(ADDRESS_FEATURES) & set(FEATURES))


def test_the_suite_never_uses_ambient_credentials(path) -> None:
    """Guard the fixture above. If this fails, tests are one call away from real API traffic."""
    assert path.adapter.config is None
    assert path.adapter.live is False


def test_blocked_orders_make_no_razorpay_call(path, scn) -> None:
    rng = np.random.default_rng(2)
    blocked = next(
        d for o in scn.live["order_id"].head(500) if (d := path.decide(o, rng)).action == "block"
    )
    assert path.act(blocked)["razorpay_call"] is None


def test_the_same_order_always_gets_the_same_decision(path, scn) -> None:
    """Regression for 2026-09-03.

    Razorpay retries webhooks. Re-rolling the exploration coin on a retry would produce two
    different actions for one order, and a logged propensity that describes neither. It also
    made the dashboard change its answer on refresh.
    """
    order_id = scn.live["order_id"].iloc[7]
    first = path.decide(order_id)
    second = path.decide(order_id)
    assert first.action == second.action
    assert first.explored == second.explored
    assert first.propensity == second.propensity

    raw, sig = make_webhook("order.paid", order_id, 500.0)
    _, from_webhook = path.handle_webhook(raw, sig)
    assert from_webhook.action == first.action


def test_exploration_still_varies_across_orders(path, scn) -> None:
    """Per-order determinism must not collapse into 'never explore' or 'always explore'."""
    decisions = [path.decide(o) for o in scn.live["order_id"].head(600)]
    blocked_candidates = [d for d in decisions if d.ev_ship < 0]
    assert len(blocked_candidates) > 30
    explored = [d for d in blocked_candidates if d.explored]
    assert 0 < len(explored) < len(blocked_candidates)


def test_credentials_are_never_rendered() -> None:
    """Regression for 2026-09-05.

    The default dataclass repr printed `key_secret` in full and it reached a terminal during
    setup. A credential one careless print away from a log or a screen share will eventually end
    up in one.
    """
    secret = "super-secret-value-do-not-print"
    config = RazorpayConfig(
        key_id=f"{TEST_KEY_PREFIX}visible", key_secret=secret, webhook_secret=secret
    )
    assert secret not in repr(config)
    assert secret not in str(config)
    assert secret not in f"{config}"
    # the key id is not a secret and stays visible, because it is how you check test vs live
    assert "rzp_test_visible" in repr(config)
    assert "<set>" in repr(config)
    assert config.key_secret == secret  # still usable, just not printable


def test_unset_secrets_render_as_unset() -> None:
    config = RazorpayConfig(key_id=f"{TEST_KEY_PREFIX}abc")
    assert "<unset>" in repr(config)
