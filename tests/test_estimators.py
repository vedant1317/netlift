"""Tests for the off-policy estimators.

The acceptance bar was stated before the results (estimators.md section 7):
DM is expected to fail; IPS, SNIPS and DR must recover the oracle value within their intervals.
An estimator that fails its own unbiasedness test does not go in the pitch.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import numpy as np
import pytest

from netlift.eval import estimators as est_module
from netlift.eval.estimators import (
    UNBIASED_ESTIMATORS,
    estimate_on_blocked,
    estimated_ledger,
)
from netlift.eval.ledger import oracle_ledger
from netlift.scenario import build_scenario
from netlift.sim.world import ACTIONS, LATENT_COLUMNS


@pytest.fixture(scope="session")
def scn():
    return build_scenario(n_history=30_000, n_live=50_000)


@pytest.fixture(scope="session")
def truth_rate(scn) -> float:
    """Oracle: the real RTO rate among orders the incumbent would block."""
    wb = scn.log_exploring["would_block"].to_numpy()
    return float(scn.live.loc[wb, "y_rto__ship_cod"].mean())


# --- the hard constraint ------------------------------------------------------------------


def test_estimators_never_touch_counterfactuals() -> None:
    """Source-level guard. If an estimator can see the answer, validating it proves nothing.

    Checked against the source text rather than behaviour, because a leak that only fires on
    some code path would pass a behavioural test and still invalidate every published number.
    """
    source = Path(inspect.getfile(est_module)).read_text()
    for action in ACTIONS:
        assert f"y_rto__{action}" not in source
        assert f"p_rto__{action}" not in source
    for latent in LATENT_COLUMNS:
        assert latent not in source, f"estimators.py references the latent column {latent!r}"
    # and it must not reach the oracle ledger, which is allowed to read counterfactuals
    assert "oracle_ledger" not in source
    assert "from netlift.eval.ledger" not in source
    assert "from netlift.sim.world" not in source


def test_estimators_run_on_a_log_alone(scn) -> None:
    """No population, no config, no counterfactuals -- just what production could record."""
    e = estimate_on_blocked(scn.log_exploring, "y_rto", "dr")
    assert 0.0 < e.value < 1.0


# --- the acceptance bar -------------------------------------------------------------------


def test_direct_method_is_biased_and_confidently_wrong(scn, truth_rate) -> None:
    """DM is implemented so the demo can show it failing.

    Its interval is roughly an order of magnitude narrower than the honest estimators' and does
    not contain the truth. That combination -- precise and wrong -- is the whole warning.
    """
    dm = estimate_on_blocked(scn.log_exploring, "y_rto", "dm")
    dr = estimate_on_blocked(scn.log_exploring, "y_rto", "dr")
    assert not dm.covers(truth_rate)
    assert abs(dm.value - truth_rate) > 0.03
    assert (dm.ci_high - dm.ci_low) < (dr.ci_high - dr.ci_low) / 5


def test_unbiased_estimators_cover_the_truth(scn, truth_rate) -> None:
    for method in UNBIASED_ESTIMATORS:
        e = estimate_on_blocked(scn.log_exploring, "y_rto", method)
        assert e.covers(truth_rate), f"{method} interval {e.ci_low:.4f}-{e.ci_high:.4f}"


def test_ips_is_unbiased_on_average_across_worlds() -> None:
    """The real unbiasedness check: error must average to ~zero, not merely be small once."""
    errors = []
    for seed in (11, 22, 33, 44, 55):
        s = build_scenario(n_history=15_000, n_live=25_000, seed=seed)
        wb = s.log_exploring["would_block"].to_numpy()
        truth = float(s.live.loc[wb, "y_rto__ship_cod"].mean())
        e = estimate_on_blocked(s.log_exploring, "y_rto", "ips", n_bootstrap=50)
        errors.append(e.value - truth)
    assert abs(np.mean(errors)) < 0.02
    assert np.mean(np.abs(errors)) < 0.05


def test_snips_cannot_leave_the_observed_range(scn) -> None:
    """Plain IPS can return an RTO rate below 0 or above 1. SNIPS cannot, by construction."""
    e = estimate_on_blocked(scn.log_exploring, "y_rto", "snips")
    assert 0.0 <= e.value <= 1.0
    assert 0.0 <= e.ci_low and e.ci_high <= 1.0


def test_doubly_robust_reduces_variance_against_ips(scn) -> None:
    """DR's correction acts on residuals, so its interval should be no wider than IPS's."""
    ips = estimate_on_blocked(scn.log_exploring, "y_rto", "ips")
    dr = estimate_on_blocked(scn.log_exploring, "y_rto", "dr")
    assert (dr.ci_high - dr.ci_low) <= (ips.ci_high - ips.ci_low)


def test_dr_survives_a_biased_outcome_model(scn, truth_rate) -> None:
    """The point of DR here: the outcome model IS biased -- fitted on shipped orders only.

    DR still covers the truth because the propensities are correct by logging, and being right
    about either one is enough.
    """
    dm = estimate_on_blocked(scn.log_exploring, "y_rto", "dm")
    dr = estimate_on_blocked(scn.log_exploring, "y_rto", "dr")
    assert abs(dm.value - truth_rate) > abs(dr.value - truth_rate)
    assert dr.covers(truth_rate)


# --- diagnostics --------------------------------------------------------------------------


def test_effective_n_scales_with_exploration() -> None:
    """The number that tells you whether an estimate is evidence or arithmetic."""
    small = build_scenario(n_history=15_000, n_live=25_000, epsilon=0.02)
    large = build_scenario(n_history=15_000, n_live=25_000, epsilon=0.20)
    e_small = estimate_on_blocked(small.log_exploring, "y_rto", "dr", n_bootstrap=50)
    e_large = estimate_on_blocked(large.log_exploring, "y_rto", "dr", n_bootstrap=50)
    assert e_large.effective_n > e_small.effective_n * 5
    assert (e_large.ci_high - e_large.ci_low) < (e_small.ci_high - e_small.ci_low)


def test_more_exploration_narrows_the_interval_monotonically() -> None:
    widths = []
    for eps in (0.02, 0.05, 0.10, 0.20):
        s = build_scenario(n_history=15_000, n_live=25_000, epsilon=eps)
        e = estimate_on_blocked(s.log_exploring, "y_rto", "dr", n_bootstrap=100)
        widths.append(e.ci_high - e.ci_low)
    assert widths == sorted(widths, reverse=True)


def test_no_exploration_means_no_estimate(scn) -> None:
    """With eps = 0 there is no information. No estimator can manufacture it."""
    log = scn.log_incumbent  # deterministic policy, no exploration arm
    e = estimate_on_blocked(log, "y_rto", "ips", n_bootstrap=20)
    assert e.n_explored == 0
    assert e.effective_n == 0.0
    assert not e.is_trustworthy


def test_unknown_method_raises(scn) -> None:
    with pytest.raises(ValueError, match="unknown estimator"):
        estimate_on_blocked(scn.log_exploring, "y_rto", "magic")


# --- the estimated ledger -----------------------------------------------------------------


def test_estimated_ledger_covers_the_oracle_ledger(scn) -> None:
    """The headline claim: a merchant could compute this, and it would be right."""
    truth = oracle_ledger(scn.log_incumbent, scn.live, scn.cfg, "incumbent")
    est = estimated_ledger(scn.log_exploring, method="dr")
    assert est.net_ci[0] <= truth.net_rupees <= est.net_ci[1]
    assert est.fpr_ci[0] <= truth.false_positive_rate <= est.fpr_ci[1]


def test_estimand_is_the_base_policy_not_the_exploring_one(scn) -> None:
    """Regression test for the 2026-08-26 estimand bug.

    Scaling by orders actually blocked rather than orders the base policy WOULD block silently
    answers a different question, with a bias proportional to epsilon.
    """
    log = scn.log_exploring
    est = estimated_ledger(log, method="dr", n_bootstrap=50)
    assert est.n_would_block == int(log["would_block"].sum())
    assert est.n_would_block > int((log["action"] == "block").sum())


def test_estimated_ledger_covers_truth_across_exploration_rates() -> None:
    for eps in (0.02, 0.05, 0.10, 0.20):
        s = build_scenario(n_history=15_000, n_live=25_000, epsilon=eps)
        truth = oracle_ledger(s.log_incumbent, s.live, s.cfg, "incumbent")
        est = estimated_ledger(s.log_exploring, method="dr", n_bootstrap=200)
        assert est.net_ci[0] <= truth.net_rupees <= est.net_ci[1], f"eps={eps}"


def test_rates_are_easier_to_estimate_than_rupees(scn) -> None:
    """An honest limitation, asserted so it cannot quietly stop being true.

    Order value is lognormal, so V(ship) is heavy-tailed and its IPS estimate is noisier than the
    RTO rate's. The false-positive rate is tight long before the rupee figure is.
    """
    rate = estimate_on_blocked(scn.log_exploring, "y_rto", "dr")
    value = estimate_on_blocked(scn.log_exploring, "ship_value", "dr")
    rel_rate = (rate.ci_high - rate.ci_low) / abs(rate.value)
    rel_value = (value.ci_high - value.ci_low) / abs(value.value)
    assert rel_rate < rel_value
