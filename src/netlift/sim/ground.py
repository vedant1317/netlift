"""Calibrating the simulator to published base rates, and validating that it stayed there.

`beta0` and `city_sigma` are solved numerically rather than chosen. That distinction is the
whole grounding claim: if a human picks the parameter that makes the marginal look right, the
"grounded in real data" line in the pitch is not true (ADR-0003).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from netlift.config import PROJECT_ROOT, get_seed
from netlift.sim.world import CalibrationError, WorldConfig, baseline_p, draw_population

CALIBRATION_CACHE = PROJECT_ROOT / "data" / "processed" / "calibration.json"

PROBE_N = 200_000
#: Below this, sampling noise exceeds the calibration tolerance and the checks are meaningless.
MIN_VALIDATION_N = 1_000


def _mean_rate(pop: dict, beta0: float, city_sigma: float) -> float:
    return float(baseline_p(pop, beta0, city_sigma).mean())


def _city_rates(pop: dict, beta0: float, city_sigma: float, n_cities: int) -> np.ndarray:
    p = baseline_p(pop, beta0, city_sigma)
    city = pop["city"]
    return np.array([p[city == c].mean() for c in range(n_cities) if (city == c).any()])


def _solve_beta0(pop: dict, city_sigma: float, target: float, n_cities: int) -> float:
    """Bisection on the intercept. Mean rate is monotone increasing in beta0."""
    lo, hi = -20.0, 20.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if _mean_rate(pop, mid, city_sigma) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def calibrate(
    cfg: WorldConfig,
    seed: int | None = None,
    probe_n: int = PROBE_N,
    tol: float = 0.005,
) -> WorldConfig:
    """Solve for (beta0, city_sigma) so the DGP reproduces the published base rates.

    Nested bisection: the outer loop matches the geographic spread, the inner loop matches the
    national mean. Both are monotone in their parameter, so bisection is sufficient and there is
    no optimiser seed to fiddle with.

    Raises CalibrationError if the targets cannot be reached -- see ADR-0003's reversal
    condition. A silent fudge here would invalidate everything downstream.
    """
    rng = np.random.default_rng((seed if seed is not None else get_seed()) + 991)
    pop = draw_population(probe_n, cfg, rng)

    target_spread = cfg.target_city_rate_high - cfg.target_city_rate_low

    def spread_at(city_sigma: float) -> tuple[float, float]:
        b0 = _solve_beta0(pop, city_sigma, cfg.target_cod_rto_rate, cfg.n_cities)
        rates = _city_rates(pop, b0, city_sigma, cfg.n_cities)
        return float(np.percentile(rates, 95) - np.percentile(rates, 5)), b0

    lo, hi = 0.0, 4.0
    if spread_at(hi)[0] < target_spread:
        raise CalibrationError(
            f"cannot reach the published city spread of {target_spread:.3f}; "
            f"max achievable is {spread_at(hi)[0]:.3f} at city_sigma={hi}"
        )
    beta0 = 0.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        s, beta0 = spread_at(mid)
        if s < target_spread:
            lo = mid
        else:
            hi = mid
    city_sigma = 0.5 * (lo + hi)
    _, beta0 = spread_at(city_sigma)

    achieved = _mean_rate(pop, beta0, city_sigma)
    if abs(achieved - cfg.target_cod_rto_rate) > tol:
        raise CalibrationError(
            f"calibrated marginal RTO rate {achieved:.4f} misses the published target "
            f"{cfg.target_cod_rto_rate:.4f} by more than {tol}"
        )
    return cfg.with_calibration(beta0=beta0, city_sigma=city_sigma)


def _config_fingerprint(cfg: WorldConfig, seed: int, probe_n: int) -> str:
    """Hash every input that could change the solution, so a stale cache cannot be used."""
    payload = {k: v for k, v in asdict(cfg).items() if k not in {"beta0", "city_sigma"}}
    payload["_seed"] = seed
    payload["_probe_n"] = probe_n
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def calibrated_config(
    seed: int | None = None,
    probe_n: int = PROBE_N,
    use_cache: bool = True,
    cache_path: Path | None = None,
) -> WorldConfig:
    """The standard entry point: priors -> config -> calibrated config.

    Calibration takes ~10s, so the solution is cached against a fingerprint of every input that
    could change it. Any edit to priors.yaml or a structural coefficient invalidates the cache
    automatically -- a stale calibration would silently break the grounding claim.
    """
    cfg = WorldConfig.from_priors()
    seed = seed if seed is not None else get_seed()
    path = cache_path or CALIBRATION_CACHE
    fingerprint = _config_fingerprint(cfg, seed, probe_n)

    if use_cache and path.exists():
        try:
            cached = json.loads(path.read_text())
            if cached.get("fingerprint") == fingerprint:
                return cfg.with_calibration(cached["beta0"], cached["city_sigma"])
        except (json.JSONDecodeError, KeyError):
            pass  # a corrupt cache is not worth failing over; just re-solve

    solved = calibrate(cfg, seed=seed, probe_n=probe_n)
    if use_cache:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "fingerprint": fingerprint,
                    "beta0": solved.beta0,
                    "city_sigma": solved.city_sigma,
                    "note": "Solved by netlift.sim.ground.calibrate. Delete to force a re-solve.",
                },
                indent=2,
            )
        )
    return solved


@dataclass(frozen=True)
class ValidationReport:
    """Realised properties of a generated population, checked against published sources."""

    n: int
    cod_rto_rate: float
    city_rate_low: float
    city_rate_high: float
    prepaid_rto_rate: float
    prepaid_conversion_rate: float
    sleeping_dog_share: float
    address_defect_share: float
    mean_order_value: float
    median_order_value: float

    def as_rows(self, cfg: WorldConfig) -> list[tuple[str, str, str, bool]]:
        """(metric, realised, target, ok) -- rendered by `netlift simulate`."""
        checks = [
            (
                "COD RTO rate",
                f"{self.cod_rto_rate:.4f}",
                f"{cfg.target_cod_rto_rate:.2f} (sourced)",
                abs(self.cod_rto_rate - cfg.target_cod_rto_rate) < 0.01,
            ),
            (
                "City rate, 5th pct",
                f"{self.city_rate_low:.4f}",
                f"~{cfg.target_city_rate_low:.2f} (sourced)",
                abs(self.city_rate_low - cfg.target_city_rate_low) < 0.03,
            ),
            (
                "City rate, 95th pct",
                f"{self.city_rate_high:.4f}",
                f"~{cfg.target_city_rate_high:.2f} (sourced)",
                abs(self.city_rate_high - cfg.target_city_rate_high) < 0.03,
            ),
            (
                "RTO rate if prepaid",
                f"{self.prepaid_rto_rate:.4f}",
                f"{cfg.prepaid_rto_rate:.2f} (sourced)",
                abs(self.prepaid_rto_rate - cfg.prepaid_rto_rate) < 0.01,
            ),
            (
                "Prepaid conversion",
                f"{self.prepaid_conversion_rate:.4f}",
                "ASSUMPTION",
                True,
            ),
            (
                "Sleeping dogs",
                f"{self.sleeping_dog_share:.4f}",
                f"{cfg.sleeping_dog_rate:.2f} (ASSUMPTION)",
                abs(self.sleeping_dog_share - cfg.sleeping_dog_rate) < 0.02,
            ),
            (
                "Defective addresses",
                f"{self.address_defect_share:.4f}",
                f"{cfg.address_defect_prevalence:.2f} (ASSUMPTION)",
                abs(self.address_defect_share - cfg.address_defect_prevalence) < 0.02,
            ),
        ]
        return checks


def validate(df: pd.DataFrame, cfg: WorldConfig) -> ValidationReport:
    """Measure what the generated population actually looks like."""
    if len(df) < MIN_VALIDATION_N:
        raise ValueError(
            f"validation needs at least {MIN_VALIDATION_N} rows; "
            "sampling noise dominates below that"
        )
    city_rates = df.groupby("city")["y_rto__ship_cod"].mean().to_numpy()
    converted = df.loc[df["converts_prepaid"]]
    return ValidationReport(
        n=len(df),
        cod_rto_rate=float(df["y_rto__ship_cod"].mean()),
        city_rate_low=float(np.percentile(city_rates, 5)),
        city_rate_high=float(np.percentile(city_rates, 95)),
        prepaid_rto_rate=float(converted["y_rto__prepaid_offer"].mean()) if len(converted) else 0.0,
        prepaid_conversion_rate=float(df["converts_prepaid"].mean()),
        sleeping_dog_share=float(df["is_sleeping_dog"].mean()),
        address_defect_share=float((df["address_defect_count"] > 0).mean()),
        mean_order_value=float(df["order_value"].mean()),
        median_order_value=float(df["order_value"].median()),
    )
