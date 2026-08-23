"""The central proposition, and the falsification conditions committed to before the results.

These tests exist so the project's headline claims cannot quietly stop being true. The
falsification conditions were written into the problem statement before any of this was measured;
if one of them ever starts failing, the corresponding claim must come out of the pitch.
"""

from __future__ import annotations

import numpy as np
import pytest

from netlift.eval.ledger import block_rate_sweep, oracle_ledger
from netlift.eval.naive import naive_blocked_count
from netlift.scenario import build_scenario
from netlift.sim.policies import IncumbentPolicy, log_decisions


@pytest.fixture(scope="session")
def scn():
    return build_scenario(n_history=30_000, n_live=40_000)


# --- the central proposition ---------------------------------------------------------------


def test_naive_metric_is_monotone_in_the_blocked_set(scn) -> None:
    """Structural, not empirical.

    naive_saving = sum of non-negative rto_cost over blocked orders. Blocking one more order can
    only add a non-negative term. So a policy blocking a SUPERSET must report at least as much.
    This holds for any population whatsoever -- no dependence on base rate, margin, or model.
    """
    previous = -1.0
    for rate in (0.05, 0.10, 0.20, 0.35, 0.50):
        policy = IncumbentPolicy.at_block_rate(scn.scorer, scn.live, rate)
        log = log_decisions(policy, scn.live, scn.cfg, np.random.default_rng(77))
        value = naive_blocked_count(log).rupees
        assert value >= previous
        previous = value


def test_naive_metric_has_no_interior_optimum(scn) -> None:
    """Its argmax is 'block everything'. There is nothing to optimise toward."""
    sweep = block_rate_sweep(scn, margin_rate=0.10)
    assert sweep["dashboard_rupees"].is_monotonic_increasing
    assert sweep["dashboard_rupees"].idxmax() == sweep.index[-1]


def test_true_value_does_have_an_interior_optimum(scn) -> None:
    """The contrast that makes the proposition damaging.

    In a regime where blocking genuinely earns money, true value peaks and then falls. Following
    the dashboard past that peak destroys real value while the reported figure keeps rising.
    """
    sweep = block_rate_sweep(scn, margin_rate=0.10)
    best = sweep["true_net_rupees"].idxmax()
    assert best not in (sweep.index[0], sweep.index[-1]), "optimum is at an endpoint"
    assert sweep["true_net_rupees"].iloc[-1] < 0
    assert sweep["true_net_rupees"].loc[best] > 0


def test_following_the_dashboard_destroys_value(scn) -> None:
    """The headline number in the demo, asserted."""
    sweep = block_rate_sweep(scn, margin_rate=0.10)
    best = sweep.loc[sweep["true_net_rupees"].idxmax()]
    worst = sweep.iloc[-1]
    assert best.true_net_rupees - worst.true_net_rupees > 100_000
    assert worst.dashboard_rupees > best.dashboard_rupees * 2


# --- F1: is the naive metric ever roughly right? -------------------------------------------


def test_f1_no_regime_where_the_naive_metric_is_close() -> None:
    """Falsification condition F1, from problem-statement.md section 8.

    If the dashboard figure were close to truth at realistic block rates, the criticism would be
    uninteresting and the pitch would have to be softened. Tested across the plausible range, in a
    regime where blocking genuinely works. The smallest overstatement found is ~8x.
    """
    scn = build_scenario(n_history=20_000, n_live=30_000)
    sweep = block_rate_sweep(scn, block_rates=(0.02, 0.05, 0.10, 0.18), margin_rate=0.10)
    assert (sweep["true_net_rupees"] > 0).all(), "expected a profitable regime for a fair test"
    overstatement = sweep["dashboard_rupees"] / sweep["true_net_rupees"]
    assert overstatement.min() > 4.0, f"found a near-accurate regime: {overstatement.min():.1f}x"


def test_f1_false_positives_stay_high_even_when_blocking_very_little(scn) -> None:
    """Even at a 2% block rate -- only the very highest risk -- a majority of blocks are wrong."""
    policy = IncumbentPolicy.at_block_rate(scn.scorer, scn.live, 0.02)
    log = log_decisions(policy, scn.live, scn.cfg, np.random.default_rng(77))
    led = oracle_ledger(log, scn.live, scn.cfg, "incumbent")
    assert led.false_positive_rate > 0.45


# --- reproducibility of the headline -------------------------------------------------------


def test_headline_numbers_are_reproducible() -> None:
    """Every figure in the pitch must survive a clean clone at a fixed seed."""
    a = build_scenario(n_history=20_000, n_live=20_000, seed=20260905)
    b = build_scenario(n_history=20_000, n_live=20_000, seed=20260905)
    la = oracle_ledger(a.log_incumbent, a.live, a.cfg, "incumbent")
    lb = oracle_ledger(b.log_incumbent, b.live, b.cfg, "incumbent")
    assert la == lb
    assert naive_blocked_count(a.log_incumbent).rupees == (
        naive_blocked_count(b.log_incumbent).rupees
    )
