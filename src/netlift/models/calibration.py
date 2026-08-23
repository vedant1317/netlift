"""Isotonic calibration under selective labels, and the reporting that keeps it honest.

The whole expected-value policy rests on p being a probability rather than a score, so calibration
is load-bearing here. The complication is that only shipped orders have outcomes, and shipped
orders are the ones the incumbent chose not to block -- so a calibrator fitted on them is
calibrated for the wrong population.

Measured in ADR-0004 and then resolved the other way in ADR-0005: every recalibration method tried
reduces bias on blocked orders AND increases decision regret, stably across five worlds. The reason
is that the bias lives in the high-risk tail while the EV decision fires near break-even, in the
bulk -- so correcting the tail distorts the region that actually decides.

So calibration here is a DIAGNOSTIC, not a transform. `Calibrator` exists, is tested, and is off by
default. What matters is `ece_decision_band`: calibration error where the decision actually flips.
See docs/02-architecture/adr/0005-do-not-recalibrate-report-the-decision-band.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

#: Below this effective sample size in the blocked region, isotonic is not stable there.
MIN_BLOCKED_EFFECTIVE_N = 200


def ips_weights(log: pd.DataFrame) -> np.ndarray:
    """Weights that make an observed sample represent the decision population.

    Naturally-shipped orders count once. Explored orders stand in for 1/propensity of the peers
    that were blocked instead, which is what pulls the blocked region into the calibration target.
    """
    return np.where(
        log["would_block"].to_numpy(),
        1.0 / log["propensity"].to_numpy().clip(min=1e-12),
        1.0,
    )


def reliability_curve(
    p: np.ndarray, y: np.ndarray, weights: np.ndarray | None = None, bins: int = 10
) -> pd.DataFrame:
    """Predicted vs actual by quantile bin. The picture behind the ECE number."""
    w = np.ones(len(p)) if weights is None else weights
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    idx = np.digitize(p, edges[1:-1])
    rows = []
    for b in range(bins):
        m = idx == b
        if not m.any():
            continue
        rows.append(
            {
                "bin": b + 1,
                "n": int(m.sum()),
                "weight": float(w[m].sum()),
                "predicted": float(np.average(p[m], weights=w[m])),
                "actual": float(np.average(y[m], weights=w[m])),
            }
        )
    out = pd.DataFrame(rows)
    out["gap"] = out["predicted"] - out["actual"]
    return out


def expected_calibration_error(
    p: np.ndarray, y: np.ndarray, weights: np.ndarray | None = None, bins: int = 10
) -> float:
    """Weighted mean |predicted - actual| across quantile bins. NaN if the sample is too thin."""
    if len(p) < bins * 5:
        return float("nan")
    curve = reliability_curve(p, y, weights, bins)
    return float((curve["gap"].abs() * curve["weight"]).sum() / curve["weight"].sum())


@dataclass(frozen=True)
class CalibrationReport:
    """Calibration quality, reported PER REGION.

    There is deliberately no scalar `ece` field. A single population-weighted figure is dominated
    by the easy naturally-shipped region -- 0.027 for a model whose blocked-region ECE is 0.105 --
    and would conceal exactly the failure this module exists to surface. Averaging away the region
    where decisions are made is the same sin the project criticises.

    `ece_decision_band` is the one that predicts decision quality: calibration error restricted to
    orders whose predicted risk sits near break-even, where the block/ship choice actually flips.
    A model can be excellent on aggregate ECE and poor here, which is exactly what post-hoc
    recalibration produces (ADR-0005).
    """

    ece_natural: float
    ece_blocked: float
    ece_population: float
    ece_decision_band: float
    brier: float
    blocked_bias: float
    blocked_effective_n: float
    n_decision_band: int
    bins: pd.DataFrame = field(repr=False)

    @property
    def trustworthy(self) -> bool:
        return self.blocked_effective_n >= MIN_BLOCKED_EFFECTIVE_N


def decision_band_mask(p: np.ndarray, log: pd.DataFrame, halfwidth: float = 0.08) -> np.ndarray:
    """Orders whose predicted risk sits near their own break-even point.

    Break-even is per-order -- it depends on that order's margin and RTO cost -- so this is not a
    single global band. These are the orders where a small calibration error flips the decision,
    and therefore the only ones where calibration error translates into lost money.
    """
    margin = log["contribution_margin"].to_numpy()
    rto_cost = log["rto_cost"].to_numpy()
    breakeven = margin / (margin + rto_cost)
    return np.abs(p - breakeven) <= halfwidth


def calibration_report(p: np.ndarray, log: pd.DataFrame, bins: int = 10) -> CalibrationReport:
    """Score calibration separately on each region. Requires an exploration arm."""
    shipped = log.loc[log["action"] == "ship_cod"].reset_index(drop=True)
    if len(p) != len(shipped):
        raise ValueError(f"got {len(p)} predictions for {len(shipped)} shipped orders")
    y = shipped["y_rto"].to_numpy()
    w = ips_weights(shipped)
    blocked = shipped["would_block"].to_numpy()

    if not blocked.any():
        raise ValueError(
            "no exploration arm in this log: calibration on the blocked region is unverifiable "
            "at any price. See ADR-0004."
        )

    wb = w[blocked]
    band = decision_band_mask(p, shipped)
    return CalibrationReport(
        ece_natural=expected_calibration_error(p[~blocked], y[~blocked], bins=bins),
        ece_blocked=expected_calibration_error(p[blocked], y[blocked], bins=bins),
        ece_population=expected_calibration_error(p, y, w, bins=bins),
        ece_decision_band=expected_calibration_error(p[band], y[band], w[band], bins=bins),
        brier=float(np.average((p - y) ** 2, weights=w)),
        blocked_bias=float(p[blocked].mean() - y[blocked].mean()),
        blocked_effective_n=float(wb.sum() ** 2 / np.square(wb).sum()) if wb.size else 0.0,
        n_decision_band=int(band.sum()),
        bins=reliability_curve(p, y, w, bins),
    )


@dataclass
class Calibrator:
    """Isotonic regression fitted on the IPS-weighted union of shipped orders.

    OFF BY DEFAULT. Applying this measurably worsens decisions -- it improves calibration in the
    high-risk tail, where the selection bias is, at the cost of the near-break-even region, where
    the decision actually flips. Retained as a diagnostic and for the reversal condition in
    ADR-0005 (thin-margin merchants, whose break-even sits in the tail, should expect the opposite).
    """

    iso: IsotonicRegression | None = field(default=None, repr=False)
    fitted_effective_n: float = 0.0

    def fit(self, scores: np.ndarray, log: pd.DataFrame) -> Calibrator:
        shipped = log.loc[log["action"] == "ship_cod"].reset_index(drop=True)
        if len(scores) != len(shipped):
            raise ValueError(f"got {len(scores)} scores for {len(shipped)} shipped orders")
        blocked = shipped["would_block"].to_numpy()
        if not blocked.any():
            raise ValueError(
                "cannot calibrate without an exploration arm: there is no unbiased sample of the "
                "blocked region. See ADR-0004."
            )
        w = ips_weights(shipped)
        self.iso = IsotonicRegression(out_of_bounds="clip").fit(
            scores, shipped["y_rto"].to_numpy(), sample_weight=w
        )
        wb = w[blocked]
        self.fitted_effective_n = float(wb.sum() ** 2 / np.square(wb).sum())
        return self

    def predict(self, scores: np.ndarray) -> np.ndarray:
        """Calibrated p(RTO). This is the only output that may reach an EV decision."""
        if self.iso is None:
            raise RuntimeError("Calibrator.predict called before fit")
        return np.clip(self.iso.predict(scores), 0.0, 1.0)


@dataclass(frozen=True)
class FittedRisk:
    """A trained model and an honest, held-out report of how well calibrated it is."""

    model: object
    calibrator: Calibrator
    report: CalibrationReport
    report_recalibrated: CalibrationReport
    auc: float
    n_train: int
    n_test: int

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """p(RTO) for new orders -- the model score, NOT recalibrated.

        The score is knowingly biased low on high-risk orders. That bias is reported rather than
        corrected, because correcting it measurably costs decision value (ADR-0005).
        """
        return self.model.score(df)


def fit_and_evaluate(log: pd.DataFrame, test_frac: float = 0.3, seed: int = 0) -> FittedRisk:
    """Train, calibrate, and report calibration on HELD-OUT data.

    Isotonic regression is exactly calibrated on its own weighted training sample -- reporting ECE
    there returns ~0.0000 and means nothing. This function exists so that trap cannot be fallen
    into by accident: the split is not optional and the report always comes from the test fold.
    """
    from sklearn.metrics import roc_auc_score

    from netlift.models.risk import RiskModel

    shipped = log.loc[log["action"] == "ship_cod"].reset_index(drop=True)
    rng = np.random.default_rng(seed)
    train = rng.random(len(shipped)) >= test_frac
    train_log, test_log = shipped.loc[train], shipped.loc[~train]

    model = RiskModel().fit(train_log)
    calibrator = Calibrator().fit(model.score(train_log), train_log)

    raw_test = model.score(test_log)
    # `report` is the DEPLOYED model's calibration -- uncalibrated, per ADR-0005.
    # `report_recalibrated` shows what recalibration WOULD do: the evidence for not doing it.
    return FittedRisk(
        model=model,
        calibrator=calibrator,
        report=calibration_report(raw_test, test_log),
        report_recalibrated=calibration_report(calibrator.predict(raw_test), test_log),
        auc=float(roc_auc_score(test_log["y_rto"].to_numpy(), raw_test)),
        n_train=int(train.sum()),
        n_test=int((~train).sum()),
    )
