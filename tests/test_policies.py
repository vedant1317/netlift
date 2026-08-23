"""Tests for policies, the decision log, and the incumbent metric.

The decision log is the seam between simulation and evaluation. If a potential outcome leaks
across it, every downstream result is meaningless -- so that guard is tested first and hardest.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from netlift.eval.ledger import false_positive_floor, margin_sensitivity, oracle_ledger
from netlift.eval.naive import naive_blocked_count, naive_risk_weighted
from netlift.scenario import build_scenario
from netlift.sim.policies import LOG_COLUMNS, LOG_CORE_COLUMNS, ShipAllPolicy
from netlift.sim.world import ACTIONS, LATENT_COLUMNS


@pytest.fixture(scope="session")
def scn():
    return build_scenario(n_history=30_000, n_live=40_000)


# --- the seam: nothing may leak from the simulator into the log --------------------------


def test_decision_log_contains_no_potential_outcomes(scn) -> None:
    """The single most important guard in the project.

    Estimators must work from what production could actually record. If a counterfactual is
    reachable from the log, validating an estimator against ground truth proves nothing.
    """
    for log in (scn.log_incumbent, scn.log_exploring, scn.log_ship_all):
        assert set(log.columns) == set(LOG_COLUMNS)
        assert set(LOG_CORE_COLUMNS) <= set(log.columns)
        # the allowlist is the guard: nothing latent can reach an estimator
        assert not (set(log.columns) & LATENT_COLUMNS)
        for action in ACTIONS:
            assert f"y_rto__{action}" not in log.columns
            assert f"p_rto__{action}" not in log.columns


def test_revealed_outcome_matches_the_action_taken(scn) -> None:
    """Exactly one potential outcome is revealed per order -- the one the policy chose."""
    log = scn.log_exploring
    truth = scn.live.set_index("order_id")
    for action in ("block", "ship_cod"):
        rows = log.loc[log["action"] == action]
        if rows.empty:
            continue
        expected = truth.loc[rows["order_id"], f"y_rto__{action}"].to_numpy()
        assert (rows["y_rto"].to_numpy() == expected).all()


# --- propensities -------------------------------------------------------------------------


def test_action_probabilities_are_a_distribution(scn) -> None:
    for policy in (scn.incumbent, scn.exploring, ShipAllPolicy()):
        probs = policy.action_probabilities(scn.live)
        assert np.allclose(probs.sum(axis=1), 1.0)
        assert (probs.to_numpy() >= 0).all()


def test_deterministic_policy_has_no_overlap(scn) -> None:
    """The incumbent violates positivity by construction, which is the whole problem.

    P(ship | order the policy blocks) = 0, so no estimator can recover what those orders would
    have done. See causal-framing.md section 4.
    """
    probs = scn.incumbent.action_probabilities(scn.live)
    blocked = scn.incumbent.risk_score(scn.live) >= scn.incumbent.threshold
    assert blocked.sum() > 0
    assert (probs.loc[blocked, "ship_cod"] == 0.0).all()


def test_exploration_arm_restores_overlap(scn) -> None:
    """The minimum intervention: ship a logged fraction of would-block orders."""
    probs = scn.exploring.action_probabilities(scn.live)
    blocked = scn.exploring.base.risk_score(scn.live) >= scn.exploring.base.threshold
    assert np.allclose(probs.loc[blocked, "ship_cod"], scn.exploring.epsilon)

    log = scn.log_exploring
    would_block = log.loc[log["would_block"]]
    shipped_anyway = (would_block["action"] == "ship_cod").mean()
    assert abs(shipped_anyway - scn.exploring.epsilon) < 0.02


def test_logged_propensity_matches_the_sampled_action(scn) -> None:
    """Propensity is stored as used, never recomputed. Recomputation invalidates every estimate."""
    log = scn.log_exploring
    probs = scn.exploring.action_probabilities(scn.live)
    expected = probs.to_numpy()[np.arange(len(log)), [ACTIONS.index(a) for a in log["action"]]]
    assert np.allclose(log["propensity"].to_numpy(), expected)


# --- economics ----------------------------------------------------------------------------


def test_blocking_has_exactly_zero_value(scn) -> None:
    """V(block) = 0: nothing ships, so no revenue and no RTO cost.

    This asymmetry reduces the estimation problem to a single unknown, and the code depends on
    it being exact rather than approximate.
    """
    log = scn.log_incumbent
    assert (log.loc[log["action"] == "block", "value_realised"] == 0.0).all()


def test_shipped_value_follows_the_outcome(scn) -> None:
    log = scn.log_ship_all
    delivered = log.loc[log["y_rto"] == 0]
    returned = log.loc[log["y_rto"] == 1]
    assert np.allclose(delivered["value_realised"], delivered["contribution_margin"])
    assert np.allclose(returned["value_realised"], -returned["rto_cost"])


# --- the incumbent metric -----------------------------------------------------------------


def test_naive_metric_can_never_understate(scn) -> None:
    """A structural property, not an empirical one.

    naive = sum of rto_cost over blocked orders. truth = sum of (y*rto_cost - (1-y)*margin).
    Since y <= 1 and margin >= 0, naive >= truth for every possible population. The error is
    one-directional: no input could make the dashboard figure too low.
    """
    for block_rate in (0.05, 0.18, 0.40):
        s = build_scenario(n_history=20_000, n_live=20_000, block_rate=block_rate)
        led = oracle_ledger(s.log_incumbent, s.live, s.cfg, "incumbent")
        assert naive_blocked_count(s.log_incumbent).rupees >= led.net_rupees


def test_charitable_naive_variant_is_still_biased(scn) -> None:
    """Weighting by predicted risk helps, and still has no term for forgone margin."""
    led = oracle_ledger(scn.log_incumbent, scn.live, scn.cfg, "incumbent")
    charitable = naive_risk_weighted(scn.log_incumbent).rupees
    assert charitable < naive_blocked_count(scn.log_incumbent).rupees
    assert charitable > led.net_rupees


def test_dashboard_metric_is_invariant_to_margin(scn) -> None:
    """The finding that makes the argument fair rather than sensational.

    The true net value depends on contribution margin -- it changes sign across a plausible
    range. The dashboard figure does not move at all. The claim is not that blocking loses
    money; it is that the reported number cannot tell you either way.
    """
    sens = margin_sensitivity(scn)
    assert sens["dashboard_rupees"].nunique() == 1
    assert sens["true_net_rupees"].max() > 0
    assert sens["true_net_rupees"].min() < 0


def test_false_positives_are_not_a_model_quality_problem(scn) -> None:
    """Even a perfect risk model blocks a large share of good orders.

    p(RTO) is simply not near 1 for most of the population, so no amount of extra features moves
    this floor. Only changing the decision rule does, which is what P1 exists for.
    """
    floor = false_positive_floor(scn.live)
    assert (floor["false_positive_rate"] > 0.35).all()
    assert floor["false_positive_rate"].is_monotonic_increasing


def test_replica_scorer_is_a_fair_strawman(scn) -> None:
    """Beating a deliberately weak scorer would prove nothing.

    The replica uses only Razorpay's documented risk reasons and must land respectably close to
    the oracle ceiling, which is itself well below 1.0 because RTO is genuinely stochastic.
    """
    y = scn.live["y_rto__ship_cod"].to_numpy()
    auc = roc_auc_score(y, scn.scorer.score(scn.live))
    ceiling = roc_auc_score(y, scn.live["p_rto__ship_cod"])
    assert auc > 0.55
    assert auc > ceiling - 0.12


# --- ledger -------------------------------------------------------------------------------


def test_ledger_accounts_for_every_blocked_order(scn) -> None:
    led = oracle_ledger(scn.log_incumbent, scn.live, scn.cfg, "incumbent")
    assert led.returns_averted + led.orders_suppressed == led.n_blocked
    assert 0.0 <= led.false_positive_rate <= 1.0


def test_ship_all_baseline_has_zero_net(scn) -> None:
    """Shipping everything is the reference point, so it must net exactly zero against itself."""
    led = oracle_ledger(scn.log_ship_all, scn.live, scn.cfg, "ship_all")
    assert abs(led.net_rupees) < 1e-6
    assert led.n_blocked == 0


def test_ledger_decomposition_is_exact_for_block_ship_policies(scn) -> None:
    """net = averted RTO costs - forgone margin, exactly, when the only actions are block/ship."""
    led = oracle_ledger(scn.log_incumbent, scn.live, scn.cfg, "incumbent")
    assert led.net_rupees == pytest.approx(
        led.averted_cost_benefit - led.suppressed_margin_loss, rel=1e-9
    )


def test_scenario_is_deterministic() -> None:
    a = build_scenario(n_history=5_000, n_live=5_000, seed=42)
    b = build_scenario(n_history=5_000, n_live=5_000, seed=42)
    pd.testing.assert_frame_equal(a.log_exploring, b.log_exploring)
