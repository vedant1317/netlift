"""Tests for the HTTP surface.

The contract that matters: artifact endpoints NEVER compute. A missing artifact must return 503
with the command that builds it, not a number produced a second way -- a second way to produce a
number is a second thing to keep honest.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from netlift import artifacts
from netlift.api.main import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_health_reports_artifact_and_credential_state(client) -> None:
    body = client.get("/api/health").json()
    assert set(body["artifacts"]) == set(artifacts.ARTIFACTS)
    assert "anthropic" in body["external_apis"]
    assert "razorpay_test_mode" in body["external_apis"]
    assert body["build_command"] == "uv run netlift build-artifacts"


@pytest.mark.parametrize("name", artifacts.ARTIFACTS)
def test_every_artifact_endpoint_carries_its_provenance(client, name) -> None:
    """A number on screen must be traceable to a command a judge can run."""
    if artifacts.load(name) is None:
        pytest.skip(f"{name} artifact not built")
    body = client.get(f"/api/{name}").json()
    assert body["artifact"] == name
    assert body["seed"] > 0
    assert body["command"]
    assert body["data"]


def test_missing_artifact_returns_503_with_the_build_command(monkeypatch, client) -> None:
    monkeypatch.setattr(artifacts, "load", lambda name, out_dir=None: None)
    response = client.get("/api/ledger")
    assert response.status_code == 503
    assert "build-artifacts" in response.json()["detail"]


def test_queue_returns_live_decisions_with_justifications(client) -> None:
    body = client.get("/api/queue?limit=5").json()
    assert body["count"] == 5
    for order in body["orders"]:
        assert order["action"] in ("ship_cod", "block", "prepaid_offer")
        assert "Rs " in order["justification"]
        assert 0.0 <= order["p_rto"] <= 1.0
        assert 0.0 < order["propensity"] <= 1.0


def test_queue_limit_is_bounded(client) -> None:
    assert client.get("/api/queue?limit=0").status_code == 422
    assert client.get("/api/queue?limit=9999").status_code == 422


def test_unknown_order_is_404(client) -> None:
    assert client.get("/api/order/does-not-exist").status_code == 404


def test_api_and_cli_decide_identically(client) -> None:
    """One decision path. A second would be a second thing to keep honest."""
    from netlift.api.main import _decision_path

    path = _decision_path()
    order_id = str(path.orders["order_id"].iloc[3])
    api = client.get(f"/api/order/{order_id}").json()
    direct = path.decide(order_id)
    assert api["action"] == direct.action
    assert api["p_rto"] == pytest.approx(direct.p_rto)
    assert api["justification"] == direct.justification


def test_gates_artifact_records_two_failures() -> None:
    """The scorecard is a claim about method; assert it rather than trusting the prose."""
    data = artifacts.load("gates")
    if data is None:
        pytest.skip("gates artifact not built")
    gates = data["data"]["gates"]
    assert len(gates) == 5
    failed = [g for g in gates if not g["passed"]]
    assert {g["id"] for g in failed} == {"ADR-0002", "ADR-0008"}
    for gate in gates:
        assert gate["command"].startswith("uv run")


def test_artifacts_round_trip(tmp_path) -> None:
    payload = artifacts.build_gates()
    (tmp_path / "gates.json").write_text(json.dumps(payload))
    assert artifacts.load("gates", tmp_path) == payload
    assert artifacts.load("missing", tmp_path) is None
