"""FastAPI surface for the dashboard.

Two kinds of endpoint. **Recorded** results are read from precomputed artifacts -- the honest
numbers are expensive and, computed per request, would drift between page reloads. **Live**
endpoints run the real decision path per order, which is fast.

A missing artifact returns 503 with the command that builds it. It is never silently recomputed a
second way, because a second way to produce a number is a second thing to keep honest.

Contract: docs/02-architecture/lld/api.md
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from netlift import __version__, artifacts
from netlift.config import PROJECT_ROOT, get_seed

WEB_DIST = PROJECT_ROOT / "web" / "dist"

BUILD_COMMAND = "uv run netlift build-artifacts"

app = FastAPI(
    title="NetLift",
    version=__version__,
    description="RTO decisions in rupees, with an honest measurement of their lift.",
)
# The dashboard is served by Vite in development, on a different port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def _decision_path():
    """The product path, built once. Identical to what the CLI uses -- deliberately.

    A second decision path would be a second thing to keep honest.
    """
    from netlift.decide.economics import MerchantEconomics
    from netlift.models.risk import RiskModel
    from netlift.pipeline import DecisionPath
    from netlift.scenario import build_scenario

    scenario = build_scenario(n_history=10_000, n_live=20_000)
    return DecisionPath(
        risk=RiskModel().fit(scenario.log_exploring),
        economics=MerchantEconomics(margin_rate=0.10),
        orders=scenario.live,
        epsilon=0.10,
    )


def _artifact(name: str) -> dict[str, Any]:
    data = artifacts.load(name)
    if data is None:
        raise HTTPException(
            status_code=503,
            detail=f"artifact {name!r} has not been built. Run: {BUILD_COMMAND}",
        )
    return data


@app.get("/api/health")
def health() -> dict[str, Any]:
    """Status, artifact freshness, and an honest note on which external APIs are configured."""
    present = {name: artifacts.load(name) is not None for name in artifacts.ARTIFACTS}
    return {
        "status": "ok" if all(present.values()) else "artifacts missing",
        "version": __version__,
        "seed": get_seed(),
        "artifacts": present,
        "build_command": BUILD_COMMAND,
        "external_apis": {
            "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY")),
            "razorpay_test_mode": bool(os.environ.get("RAZORPAY_KEY_ID")),
        },
    }


@app.get("/api/ledger")
def ledger() -> dict[str, Any]:
    return _artifact("ledger")


@app.get("/api/bias")
def bias() -> dict[str, Any]:
    return _artifact("bias")


@app.get("/api/calibration")
def calibration() -> dict[str, Any]:
    return _artifact("calibration")


@app.get("/api/gates")
def gates() -> dict[str, Any]:
    return _artifact("gates")


@app.get("/api/queue")
def queue(limit: int = Query(default=25, ge=1, le=200)) -> dict[str, Any]:
    """Live per-order decisions, each with the arithmetic that produced it."""
    import numpy as np

    path = _decision_path()
    rng = np.random.default_rng(get_seed())
    order_ids = path.orders["order_id"].head(limit)
    decisions = [path.decide(oid, rng) for oid in order_ids]
    return {
        "count": len(decisions),
        "margin_rate": path.economics.margin_rate,
        "epsilon": path.epsilon,
        "orders": [_serialise(d) for d in decisions],
    }


@app.get("/api/order/{order_id}")
def order(order_id: str) -> dict[str, Any]:
    path = _decision_path()
    if order_id not in path._by_id.index:
        raise HTTPException(status_code=404, detail=f"unknown order {order_id!r}")
    return _serialise(path.decide(order_id))


def mount_dashboard() -> bool:
    """Serve the built dashboard from the same process, so the demo is one command.

    Mounted last so it never shadows /api. Absent build -> API-only, which is fine: every number
    the dashboard shows is also available from the CLI.
    """
    if not (WEB_DIST / "index.html").exists():
        return False
    # Mount every static directory Vite emits, not just /assets. Hashed bundles live in assets/,
    # but anything from web/public keeps its own path -- and a missing mount there fails silently
    # as a broken image rather than an error anyone would notice.
    for directory in sorted(p for p in WEB_DIST.iterdir() if p.is_dir()):
        app.mount(f"/{directory.name}", StaticFiles(directory=directory), name=directory.name)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB_DIST / "index.html")

    return True


def _serialise(decision: Any) -> dict[str, Any]:
    return {
        "order_id": decision.order_id,
        "action": decision.action,
        "p_rto": decision.p_rto,
        "breakeven": decision.breakeven,
        "ev_ship": decision.ev_ship,
        "margin": decision.margin,
        "rto_cost": decision.rto_cost,
        "order_value": round(decision.margin / 0.10, 2),
        "justification": decision.justification,
        "propensity": decision.propensity,
        "explored": decision.explored,
        "address_text": decision.address_text,
        "address_note": decision.address_note,
        "address_deliverability": (
            decision.address.deliverability if decision.address else None
        ),
    }


DASHBOARD_MOUNTED = mount_dashboard()
