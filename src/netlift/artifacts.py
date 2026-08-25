"""Precomputing everything the dashboard shows, once, at a fixed seed.

The honest numbers are expensive -- bootstrap resampling, five-world comparisons, T-learner fits.
Computing them per request would make the UI slow and, worse, non-deterministic across reloads:
a judge refreshing the page would watch the numbers move. For a demo about honest measurement
that would be an unfortunate irony.

Every artifact records the seed and the command that produced it, so any number on screen is
traceable to something a judge can run themselves.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from netlift.config import PROJECT_ROOT, get_seed

ARTIFACT_DIR = PROJECT_ROOT / "data" / "processed" / "artifacts"
ARTIFACTS = ("ledger", "bias", "calibration", "gates")


def _envelope(name: str, command: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "artifact": name,
        "seed": get_seed(),
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "command": command,
        "data": payload,
    }


def build_ledger(n_live: int = 60_000, epsilon: float = 0.10) -> dict[str, Any]:
    """The four-number ledger: what the dashboard says, and what is actually true."""
    from netlift.eval.estimators import estimated_ledger
    from netlift.eval.ledger import oracle_ledger
    from netlift.eval.naive import all_naive_variants
    from netlift.scenario import build_scenario

    scenario = build_scenario(n_live=n_live, epsilon=epsilon)
    truth = oracle_ledger(scenario.log_incumbent, scenario.live, scenario.cfg, "incumbent")
    estimate = estimated_ledger(scenario.log_exploring, method="dr")

    return _envelope(
        "ledger",
        "uv run netlift estimators",
        {
            "n_orders": truth.n_orders,
            "n_blocked": truth.n_blocked,
            "oracle": {
                "returns_averted": truth.returns_averted,
                "orders_suppressed": truth.orders_suppressed,
                "false_positive_rate": truth.false_positive_rate,
                "contact_spend": truth.contact_spend,
                "net_rupees": truth.net_rupees,
            },
            "estimated": {
                "method": estimate.method,
                "returns_averted": estimate.returns_averted,
                "orders_suppressed": estimate.orders_suppressed,
                "false_positive_rate": estimate.false_positive_rate,
                "fpr_ci": list(estimate.fpr_ci),
                "net_rupees": estimate.net_rupees,
                "net_ci": list(estimate.net_ci),
                "effective_n": estimate.effective_n,
                "trustworthy": estimate.trustworthy,
            },
            "dashboard_metric": [
                {"variant": v.variant, "rupees": v.rupees, "description": v.description}
                for v in all_naive_variants(scenario.log_incumbent)
            ],
        },
    )


def build_bias(n_live: int = 60_000, margin_rate: float = 0.10) -> dict[str, Any]:
    """The headline: the dashboard metric has no interior optimum."""
    from netlift.eval.estimators import estimate_on_blocked
    from netlift.eval.ledger import block_rate_sweep
    from netlift.scenario import build_scenario

    scenario = build_scenario(n_live=n_live)
    sweep = block_rate_sweep(scenario, margin_rate=margin_rate)
    would_block = scenario.log_exploring["would_block"].to_numpy()
    truth_rate = float(scenario.live.loc[would_block, "y_rto__ship_cod"].mean())
    estimators = {
        m: asdict(estimate_on_blocked(scenario.log_exploring, "y_rto", m))
        for m in ("dm", "ips", "snips", "dr")
    }
    best = sweep.loc[sweep["true_net_rupees"].idxmax()]

    return _envelope(
        "bias",
        "uv run netlift bias-demo",
        {
            "margin_rate": margin_rate,
            "truth_rate": truth_rate,
            "estimators": estimators,
            "sweep": sweep.to_dict(orient="records"),
            "true_optimum_block_rate": float(best["block_rate"]),
            "value_destroyed_following_dashboard": float(
                best["true_net_rupees"] - sweep.iloc[-1]["true_net_rupees"]
            ),
            "dashboard_growth_multiple": float(
                sweep.iloc[-1]["dashboard_rupees"] / best["dashboard_rupees"]
            ),
        },
    )


def build_calibration(n_live: int = 80_000) -> dict[str, Any]:
    """Well calibrated where trained, badly calibrated where it decides."""
    from netlift.models.calibration import fit_and_evaluate
    from netlift.scenario import build_scenario

    scenario = build_scenario(n_live=n_live)
    fitted = fit_and_evaluate(scenario.log_exploring)

    def report(r) -> dict[str, Any]:
        return {
            "ece_natural": r.ece_natural,
            "ece_blocked": r.ece_blocked,
            "ece_population": r.ece_population,
            "ece_decision_band": r.ece_decision_band,
            "brier": r.brier,
            "blocked_bias": r.blocked_bias,
            "n_decision_band": r.n_decision_band,
            "trustworthy": r.trustworthy,
            "bins": r.bins.to_dict(orient="records"),
        }

    return _envelope(
        "calibration",
        "uv run netlift calibration",
        {
            "auc": fitted.auc,
            "oracle_auc_ceiling": 0.677,
            "n_train": fitted.n_train,
            "n_test": fitted.n_test,
            "deployed": report(fitted.report),
            "if_recalibrated": report(fitted.report_recalibrated),
        },
    )


def build_gates() -> dict[str, Any]:
    """Every pre-registered gate and how it turned out. Two of five failed.

    Hand-recorded rather than recomputed: re-running all five takes many minutes, which is too slow
    for an artifact build. Each entry names the command that reproduces it, and **every named
    command must actually recompute its claim** -- that was not true until 2026-08-25, when the
    address gate's numbers turned out to exist only as string literals in `cli.py` (ADR-0010).

    `difference` carries the paired across-world test behind the verdict (ADR-0009): mean, 95% CI,
    t, df, p, and the raw per-world differences. n=5 is a small sample and the interface shows the
    interval rather than a scalar so a reader can see that for themselves. Gates F1 and F2 are
    qualitative and carry no interval.
    """
    return _envelope(
        "gates",
        "see per-gate command",
        {
            "gates": [
                {
                    "id": "F1",
                    "claim": "The naive metric is roughly right in some realistic regime",
                    "outcome": "not falsified",
                    "passed": True,
                    "detail": "Smallest overstatement 6.9x, at a 1% block rate where false "
                    "positives are still 55.3%.",
                    "command": "uv run netlift bias-demo",
                    "reference": "docs/01-methodology/evaluation-protocol.md",
                },
                {
                    "id": "F2",
                    "claim": "The estimators cannot recover ground truth",
                    "outcome": "not falsified",
                    "passed": True,
                    "detail": "IPS, SNIPS and DR all cover the oracle at eps in {2,5,10,20}%.",
                    "command": "uv run netlift estimators",
                    "reference": "docs/01-methodology/estimators.md",
                },
                {
                    "id": "F3",
                    "claim": "Per-order EV does not beat a tuned bucket threshold",
                    "outcome": "not falsified at either margin",
                    "passed": True,
                    "detail": "EV wins by Rs 192,562 at a 10% margin (95% CI "
                    "[+175,615, +209,508], t(4)=31.55, p<0.0001) and by Rs 5,738 at 30% "
                    "(CI [+3,126, +8,350], t(9)=4.97, p=0.0008 over 10 worlds, none "
                    "negative), where almost nothing should be blocked. The 30% case read "
                    "as a tie until ADR-0010 removed leaked oracle features and the "
                    "interval tightened fourfold.",
                    "difference": {
                        "n": 5,
                        "mean": 192562.0,
                        "ci_low": 175615.0,
                        "ci_high": 209508.0,
                        "t": 31.55,
                        "df": 4,
                        "p_value": 0.00001,
                        "unit": "rupees",
                        "differences": [176287.0, 179180.0, 200170.0, 203907.0, 203265.0],
                    },
                    "command": "uv run netlift decide",
                    "reference": "docs/01-methodology/economics.md",
                },
                {
                    "id": "ADR-0002",
                    "claim": "The LLM address scorer improves the risk model",
                    "outcome": "FAILED -- features dropped from the model",
                    "passed": False,
                    "detail": "Scorer vs no address information, 5 worlds, held out: "
                    "decision value +Rs 6,522 (95% CI [-3,806, +16,850], p=0.154) and "
                    "+0.0025 AUC (95% CI [-0.0004, +0.0054], p=0.075). Both intervals "
                    "straddle zero. The true defect count beats the scorer's own features.",
                    "difference": {
                        "n": 5,
                        "mean": 6522.0,
                        "ci_low": -3806.0,
                        "ci_high": 16850.0,
                        "t": 1.75,
                        "df": 4,
                        "p_value": 0.154,
                        "unit": "rupees",
                        "differences": [-201.0, 6601.0, 12179.0, 16993.0, -2959.0],
                    },
                    "command": "uv run netlift address",
                    "reference": "docs/02-architecture/adr/"
                    "0007-drop-address-features-from-the-model.md",
                },
                {
                    "id": "ADR-0008",
                    "claim": "Uplift targeting beats propensity targeting",
                    "outcome": "FAILED -- uplift not deployed",
                    "passed": False,
                    "detail": "4.36 vs 5.58 RTOs prevented per Rs 100: -1.221 "
                    "(95% CI [-1.373, -1.070], t(4)=-22.36, p<0.0001). An oracle with true "
                    "effects wins, so the structure is real and our model cannot reach it.",
                    "difference": {
                        "n": 5,
                        "mean": -1.221,
                        "ci_low": -1.373,
                        "ci_high": -1.070,
                        "t": -22.36,
                        "df": 4,
                        "p_value": 0.00003,
                        "unit": "rtos_per_100",
                        "differences": [-1.331, -1.186, -1.073, -1.362, -1.154],
                    },
                    "command": "uv run netlift uplift",
                    "reference": "docs/02-architecture/adr/0008-uplift-fails-its-gate.md",
                },
            ],
            "note": "Both cuttable pillars failed their gates; both were honoured. The two marked "
            "never-cut delivered.",
        },
    )


BUILDERS = {
    "ledger": build_ledger,
    "bias": build_bias,
    "calibration": build_calibration,
    "gates": build_gates,
}


def build_all(out_dir: Path | None = None) -> dict[str, Path]:
    out = out_dir or ARTIFACT_DIR
    out.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for name, builder in BUILDERS.items():
        path = out / f"{name}.json"
        path.write_text(json.dumps(builder(), indent=2, default=str))
        written[name] = path
    return written


def load(name: str, out_dir: Path | None = None) -> dict[str, Any] | None:
    """Read an artifact. Returns None when it has not been built -- never computes a fallback."""
    path = (out_dir or ARTIFACT_DIR) / f"{name}.json"
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
