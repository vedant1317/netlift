"""Tests for the risk model and calibration diagnostics.

The headline finding these pin down (ADR-0005): recalibration reduces bias on blocked orders and
makes decisions worse, because the bias lives in the high-risk tail while the decision fires near
break-even. If that ever stops being true, ADR-0005 must be superseded rather than ignored.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from netlift.models.calibration import (
    CalibrationReport,
    Calibrator,
    calibration_report,
    decision_band_mask,
    expected_calibration_error,
    fit_and_evaluate,
    ips_weights,
)
from netlift.models.risk import RiskModel
from netlift.scenario import build_scenario


@pytest.fixture(scope="session")
def scn():
    return build_scenario(n_history=30_000, n_live=60_000)


@pytest.fixture(scope="session")
def fitted(scn):
    return fit_and_evaluate(scn.log_exploring)


# --- the model ----------------------------------------------------------------------------


def test_model_trains_only_on_orders_with_outcomes(scn) -> None:
    """Blocked orders have no outcome. Training on them would be inventing data."""
    log = scn.log_exploring
    model = RiskModel().fit(log)
    assert model.model is not None
    with pytest.raises(ValueError, match="no shipped orders"):
        RiskModel().fit(log.loc[log["action"] == "block"])


def test_model_beats_chance_but_not_the_stochastic_ceiling(fitted) -> None:
    """RTO is genuinely stochastic; the oracle ceiling is 0.677. Anything near 1.0 means leakage."""
    assert 0.55 < fitted.auc < 0.72


def test_score_is_not_recalibrated_before_decisions(fitted, scn) -> None:
    """ADR-0005: the EV policy consumes the raw score. Recalibrating costs decision value."""
    shipped = scn.log_exploring.loc[scn.log_exploring["action"] == "ship_cod"]
    assert np.allclose(fitted.predict(shipped), fitted.model.score(shipped))


# --- Q5: the failure the exploration arm exists to reveal ---------------------------------


def test_model_underpredicts_risk_on_blocked_orders(fitted) -> None:
    """The Q5 finding. Systematic, not noisy, and invisible without an exploration arm."""
    assert fitted.report.blocked_bias < -0.03


def test_aggregate_calibration_hides_the_failure(fitted) -> None:
    """The trap this project exists to point at, met again in a statistical costume.

    Population-weighted ECE is dominated by the easy low-risk region where most orders sit. A model
    can look well calibrated overall while being badly wrong exactly where it makes decisions.
    """
    r = fitted.report
    assert r.ece_population < r.ece_blocked / 3
    assert r.ece_natural < r.ece_blocked / 3


def test_calibration_report_has_no_scalar_ece() -> None:
    """Structural guard: there must be no single headline number to quote.

    Enforced on the dataclass itself, so no future edit can reintroduce one without this failing.
    """
    fields = {f.name for f in dataclasses.fields(CalibrationReport)}
    assert "ece" not in fields
    assert {"ece_natural", "ece_blocked", "ece_population", "ece_decision_band"} <= fields


# --- ADR-0005: recalibration does what it claims, and it is not worth it -------------------


def test_recalibration_does_reduce_the_blocked_bias(fitted) -> None:
    """It works. That is what makes the result interesting rather than a bug."""
    assert abs(fitted.report_recalibrated.blocked_bias) < abs(fitted.report.blocked_bias)


def test_recalibration_worsens_the_decision_band(fitted) -> None:
    """...and it pays for that with accuracy where the block/ship choice actually flips.

    This is the whole of ADR-0005. If this assertion ever fails, the ADR must be revisited.
    """
    assert fitted.report_recalibrated.ece_decision_band > fitted.report.ece_decision_band


def test_decision_band_is_per_order_not_a_global_threshold(scn) -> None:
    """Break-even depends on the order's own margin and RTO cost, so the band cannot be global."""
    log = scn.log_exploring
    shipped = log.loc[log["action"] == "ship_cod"].reset_index(drop=True)
    p = np.full(len(shipped), 0.30)
    band = decision_band_mask(p, shipped)
    assert 0 < band.sum() < len(shipped)
    margin = shipped["contribution_margin"].to_numpy()
    rto = shipped["rto_cost"].to_numpy()
    breakeven = margin / (margin + rto)
    assert breakeven[band].std() > 0, "band must span different break-even points"


# --- calibration must be checkable at all --------------------------------------------------


def test_calibration_cannot_be_assessed_without_an_exploration_arm(scn) -> None:
    """No arm means no unbiased sample of the blocked region -- fail loudly, never silently fit."""
    log = scn.log_incumbent  # deterministic, no exploration
    shipped = log.loc[log["action"] == "ship_cod"]
    model = RiskModel().fit(log)
    with pytest.raises(ValueError, match="exploration arm"):
        calibration_report(model.score(shipped), log)
    with pytest.raises(ValueError, match="exploration arm"):
        Calibrator().fit(model.score(shipped), log)


def test_ips_weights_upweight_only_explored_orders(scn) -> None:
    log = scn.log_exploring.loc[scn.log_exploring["action"] == "ship_cod"]
    w = ips_weights(log)
    wb = log["would_block"].to_numpy()
    assert np.allclose(w[~wb], 1.0)
    assert (w[wb] > 1.0).all()
    assert np.allclose(w[wb], 1.0 / log.loc[wb, "propensity"].to_numpy())


# --- honesty of the reporting itself -------------------------------------------------------


def test_report_comes_from_held_out_data(scn) -> None:
    """Isotonic is exactly calibrated on its own training sample -- ECE there is ~0 and meaningless.

    `fit_and_evaluate` exists so that trap cannot be fallen into by accident.
    """
    f = fit_and_evaluate(scn.log_exploring, test_frac=0.3, seed=1)
    assert f.n_test > 1000
    assert f.report.ece_population > 0.001, "suspiciously perfect: reporting on training data?"


def test_ece_is_nan_not_zero_for_an_empty_region() -> None:
    """A region with no data must not silently look perfectly calibrated."""
    assert np.isnan(expected_calibration_error(np.array([0.3, 0.4]), np.array([0, 1])))


def test_fitting_is_deterministic(scn) -> None:
    a = fit_and_evaluate(scn.log_exploring, seed=3)
    b = fit_and_evaluate(scn.log_exploring, seed=3)
    assert a.auc == b.auc
    assert a.report.blocked_bias == b.report.blocked_bias
