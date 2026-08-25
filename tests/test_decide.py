"""Tests for the decision engine and falsification condition F3.

F3's design was committed in docs/01-methodology/economics.md before any of it was measured. If
`test_f3_ev_beats_a_tuned_bucket_threshold` ever fails, the claim comes out of the pitch and P1 is
reported as "the theory is right and the model is not good enough to exploit it".
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from netlift.decide.economics import MerchantEconomics
from netlift.decide.policy import BucketPolicy, EVPolicy, OracleEVPolicy, ShipAll
from netlift.decide.tuning import NEVER_BLOCK, tune_bucket_threshold
from netlift.eval.compare import compare_policies, threshold_spread
from netlift.models.risk import RiskModel
from netlift.scenario import build_scenario
from netlift.sim.policies import LOG_COLUMNS, log_decisions
from netlift.sim.world import ACTIONS, LATENT_COLUMNS


@pytest.fixture(scope="session")
def scn():
    return build_scenario(n_history=20_000, n_live=30_000)


@pytest.fixture(scope="session")
def model(scn):
    return RiskModel().fit(scn.log_exploring)


#: F3 is expensive -- each call builds whole worlds and fits models. Compute once, assert many.
@pytest.fixture(scope="session")
def f3_low():
    return compare_policies(margin_rate=0.10, seeds=(11, 22), n_live=15_000, n_history=10_000)


# --- the core claim of P1 -----------------------------------------------------------------


def test_breakeven_varies_with_order_value(scn) -> None:
    """The whole argument. If break-even were constant, a risk threshold would be optimal."""
    econ = MerchantEconomics(margin_rate=0.30)
    be = econ.breakeven(scn.live)
    assert be.std() > 0.05
    cheap = scn.live["order_value"] < scn.live["order_value"].quantile(0.1)
    dear = scn.live["order_value"] > scn.live["order_value"].quantile(0.9)
    assert be[cheap].mean() < be[dear].mean() - 0.2


def test_identical_risk_gives_opposite_decisions() -> None:
    """A cheap order and an expensive order at the same risk are opposite calls."""
    econ = MerchantEconomics(margin_rate=0.30)
    orders = pd.DataFrame({"order_value": [399.0, 4999.0], "rto_cost": [210.0, 210.0]})
    policy = EVPolicy(score_fn=lambda df: np.full(len(df), 0.50), economics=econ)
    decisions = policy.evaluate(orders)
    assert bool(decisions["block"].iloc[0]) is True
    assert bool(decisions["block"].iloc[1]) is False


def test_breakeven_varies_more_than_risk(scn, model) -> None:
    """The mechanism behind F3: a risk threshold cannot see the variable that dominates."""
    econ = MerchantEconomics(margin_rate=0.10)
    spread = threshold_spread(scn.live, econ, model.score(scn.live))
    assert spread["breakeven_spread"] > spread["score_spread"] * 1.5


def test_ev_policy_blocks_exactly_when_shipping_loses_money(scn, model) -> None:
    econ = MerchantEconomics(margin_rate=0.20)
    policy = EVPolicy(model.score, econ)
    e = policy.evaluate(scn.live)
    assert (e.loc[e["block"], "ev_ship"] < 0).all()
    assert (e.loc[~e["block"], "ev_ship"] >= 0).all()
    assert np.allclose(e["block"], e["p_rto"] > e["breakeven"])


def test_justification_is_denominated_in_rupees(scn, model) -> None:
    """A risk bucket cannot produce this sentence. That is the product."""
    policy = EVPolicy(model.score, MerchantEconomics())
    lines = policy.justify(scn.live.head(20))
    assert len(lines) == 20
    for line in lines:
        assert "Rs " in line
        assert "break-even" in line
        assert line.startswith(("Block:", "Ship:"))


# --- F3 -----------------------------------------------------------------------------------


def test_f3_ev_beats_a_tuned_bucket_threshold(f3_low) -> None:
    """Falsification F3, at a margin where blocking genuinely earns money.

    **This fixture has n=2 worlds, so it deliberately does NOT assert the gate.** A paired t-test
    at df=1 has a critical value of 12.71; significance is unreachable by construction, and
    demanding it here would be asserting something the sample cannot deliver. The real gate runs
    at n=5 in `test_f3_gate_passes_at_full_strength`.

    That gap is worth naming: the old assertion was `sigma > 2.0`, which passed comfortably at
    t(1)=3.92 -- because at n=2 that expression *equals* t, and 2.0 there corresponds to p=0.295.
    Replacing it with a statistic that means something immediately exposed a fixture too small to
    support the claim it was making (ADR-0009).

    What this fast test guards is direction and magnitude: a regression that broke the EV policy
    would flip the sign or collapse the gap in both worlds.
    """
    assert f3_low.ev_minus_bucket > 0, f"EV no longer ahead: {f3_low.difference.summary()}"
    assert all(d > 0 for d in f3_low.difference.differences), (
        f"EV lost in at least one world: {f3_low.difference.differences}"
    )
    assert f3_low.table.set_index("arm").loc["netlift_ev", "mean"] > 0


@pytest.mark.slow
def test_f3_gate_passes_at_full_strength() -> None:
    """The actual F3 gate, at the n it was pre-registered and measured at.

    SLOW because a significance claim needs enough worlds to make one. At the five seeds every
    other gate uses, EV beats the tuned bucket by ~Rs 193k with the interval clear of zero.
    """
    r = compare_policies(margin_rate=0.10)
    assert r.gate_passed, f"F3 no longer passes: {r.difference.summary()}"
    assert r.difference.ci_low > 0, "the interval must exclude zero, not merely straddle it"
    assert r.difference.n >= 5, "a gate verdict needs the full set of worlds"


@pytest.mark.slow
def test_f3_advantage_shrinks_as_margins_rise() -> None:
    """Honest nuance: at high margin almost nothing should be blocked and both converge.

    SLOW because it needs full-scale populations. At n=15,000 the bucket tuner overfits badly --
    it blocks 30% of orders where the optimum is ~1% -- and the pattern reverses. The claim is
    real, and it is a claim about adequately-sampled tuning, so the test must be run at the scale
    it was measured at (see failures.md 2026-08-29).
    """
    low = compare_policies(margin_rate=0.10, seeds=(11, 22, 33), n_live=60_000)
    high = compare_policies(margin_rate=0.30, seeds=(11, 22, 33), n_live=60_000)
    assert low.ev_minus_bucket > high.ev_minus_bucket
    assert low.ev_block_rate > high.ev_block_rate


def test_oracle_bounds_netlift(f3_low) -> None:
    """NetLift cannot beat a policy that knows the truth. If it does, something leaked."""
    r = f3_low
    m = r.table.set_index("arm")["mean"]
    assert m["netlift_ev"] < m["oracle_ev"]
    assert 0.0 < r.oracle_share < 1.0


def test_exploration_costs_real_money(f3_low) -> None:
    """Charged to NetLift in every comparison, never netted out (ADR-0006)."""
    r = f3_low
    assert r.exploration_cost > 0
    m = r.table.set_index("arm")["mean"]
    assert m["netlift_ev_explore"] < m["netlift_ev"]


# --- the bar must be a fair one -----------------------------------------------------------


def test_tuner_can_switch_blocking_off(scn, model) -> None:
    """A merchant who could measure honestly would turn off a threshold that loses money."""
    econ = MerchantEconomics(margin_rate=0.90)  # margins so fat that blocking is never right
    def value(policy, pop):
        p = model.score(pop)
        block = policy.action_probabilities(pop)["block"].to_numpy() > 0.5
        return float(np.where(block, 0.0, econ.value_of_shipping(pop, p)).sum())
    tuned = tune_bucket_threshold(model.score, scn.live, value, seed=1)
    assert tuned.blocks_nothing
    assert tuned.threshold == NEVER_BLOCK


def test_tuner_selects_on_a_held_out_split(scn, model) -> None:
    """Regression test for 2026-08-29.

    The optimal single threshold blocks well under 1% of orders at realistic margins. Selecting it
    on the same data it is scored on overfits to a handful of orders and generalises negatively,
    which made the bucket bar look spuriously bad and flattered NetLift.
    """
    calls: list[int] = []

    def value(policy, pop):
        calls.append(len(pop))
        return 0.0

    tune_bucket_threshold(model.score, scn.live, value, quantiles=(0.9,), seed=1)
    # every evaluation must happen on the validation half, never the full training population
    assert all(n < len(scn.live) for n in calls)


def test_never_block_policy_equals_ship_all(scn) -> None:
    probs = BucketPolicy(lambda df: np.zeros(len(df)), NEVER_BLOCK).action_probabilities(scn.live)
    assert np.allclose(probs["ship_cod"], 1.0)
    assert np.allclose(probs["block"], 0.0)


# --- interoperability with the existing harness -------------------------------------------


def test_decide_policies_produce_standard_decision_logs(scn, model) -> None:
    """Decision policies must run through the same seam as the simulator's, so the evaluation
    harness cannot tell which code path produced a log."""
    econ = MerchantEconomics()
    for policy in (EVPolicy(model.score, econ), ShipAll(), OracleEVPolicy(econ)):
        log = log_decisions(policy, scn.live, scn.cfg, np.random.default_rng(0))
        assert set(log.columns) == set(LOG_COLUMNS)
        assert not (set(log.columns) & LATENT_COLUMNS)
        assert set(log["action"].unique()) <= set(ACTIONS)


def test_action_probabilities_are_distributions(scn, model) -> None:
    econ = MerchantEconomics()
    for policy in (EVPolicy(model.score, econ, epsilon=0.1), ShipAll(), OracleEVPolicy(econ)):
        probs = policy.action_probabilities(scn.live)
        assert np.allclose(probs.sum(axis=1), 1.0)


def test_oracle_policy_is_simulation_only(scn) -> None:
    """It reads a potential outcome, so it must never be reachable from a decision log."""
    policy = OracleEVPolicy(MerchantEconomics())
    assert policy._column in LATENT_COLUMNS
    log = log_decisions(policy, scn.live, scn.cfg, np.random.default_rng(0))
    assert policy._column not in log.columns
