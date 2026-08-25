"""Determinism, and the idempotency that depends on it.

CLAUDE.md states the rule these tests enforce:

> **Determinism:** every run seeds from `NETLIFT_SEED`. A figure that cannot be regenerated from a
> clean clone does not go in the pitch.

That rule was load-bearing and unasserted. Two of the four defects found on 2026-08-25 were
"the documentation says X, the code does Y", and a third was a test that could not fail. So every
determinism test here is paired with a **non-vacuity** check: something that proves the assertion
could have failed. A determinism suite is the easiest thing in the world to write vacuously --
everything is equal to itself if you compare it to itself.
"""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
import pytest

from netlift.adapters.razorpay import RazorpayAdapter
from netlift.decide.economics import MerchantEconomics
from netlift.models.risk import RiskModel
from netlift.pipeline import DecisionPath
from netlift.scenario import build_scenario
from netlift.sim.ground import calibrated_config
from netlift.sim.world import generate

SEED = 20260905
OTHER_SEED = 4242


def fingerprint(df: pd.DataFrame) -> str:
    """Order-insensitive over columns, order-sensitive over rows -- a row shuffle is a change."""
    ordered = df.reindex(sorted(df.columns), axis=1)
    digest = pd.util.hash_pandas_object(ordered, index=True).values.tobytes()
    return hashlib.sha256(digest).hexdigest()


@pytest.fixture(scope="module")
def path() -> DecisionPath:
    """A decision path that CANNOT reach the network.

    `RazorpayAdapter(config=None)` is the established idiom. `DecisionPath` defaults its adapter to
    `RazorpayAdapter.from_env()`, so a test that omits it could create real test-mode orders if a
    key were ever present in the environment.
    """
    scenario = build_scenario(n_history=4_000, n_live=6_000, seed=SEED)
    return DecisionPath(
        risk=RiskModel().fit(scenario.log_exploring),
        economics=MerchantEconomics(margin_rate=0.10),
        orders=scenario.live,
        adapter=RazorpayAdapter(config=None),
        score_addresses=False,
    )


# --- the world ------------------------------------------------------------------------------


def test_same_seed_regenerates_the_world_exactly() -> None:
    """The clean-clone reproducibility claim, at its root.

    If this fails, every figure in the pitch is unreproducible and the determinism rule in
    CLAUDE.md is fiction.
    """
    cfg = calibrated_config(seed=SEED)
    assert fingerprint(generate(5_000, cfg, seed=SEED)) == fingerprint(
        generate(5_000, cfg, seed=SEED)
    )


def test_a_different_seed_produces_a_different_world() -> None:
    """NON-VACUITY for the test above.

    Without this, a generator that ignored its seed entirely -- or returned a constant frame --
    would pass the determinism test perfectly.
    """
    cfg = calibrated_config(seed=SEED)
    assert fingerprint(generate(5_000, cfg, seed=SEED)) != fingerprint(
        generate(5_000, cfg, seed=OTHER_SEED)
    )


def test_calibration_is_a_pure_function_of_its_seed() -> None:
    """Calibration solves (beta0, city_sigma) numerically; drift there moves every downstream
    figure while every individual run still looks self-consistent."""
    a, b = calibrated_config(seed=SEED), calibrated_config(seed=SEED)
    assert (a.beta0, a.city_sigma) == (b.beta0, b.city_sigma)
    other = calibrated_config(seed=OTHER_SEED)
    assert (a.beta0, a.city_sigma) != (other.beta0, other.city_sigma), (
        "calibration ignoring its seed would make the non-vacuity check above meaningless"
    )


def test_scenario_logs_are_reproducible_end_to_end() -> None:
    """One rebuild of the whole scenario, not just the generator.

    Covers the policies and the logging seam as well as the DGP -- the layer where the Day-12
    unseeded-RNG bug actually lived.
    """
    one = build_scenario(n_history=3_000, n_live=4_000, seed=SEED)
    two = build_scenario(n_history=3_000, n_live=4_000, seed=SEED)
    for name in ("live", "log_incumbent", "log_exploring", "log_pilot"):
        assert fingerprint(getattr(one, name)) == fingerprint(getattr(two, name)), (
            f"scenario.{name} is not reproducible from its seed"
        )


# --- decision idempotency -------------------------------------------------------------------


def test_a_retried_order_gets_the_identical_decision(path: DecisionPath) -> None:
    """Regression for 2026-09-03: `decide()` used an unseeded RNG.

    Razorpay retries webhooks. A retry that re-rolled the exploration coin would produce two
    different actions for one order and log a propensity describing neither -- silently corrupting
    the one artifact every counterfactual estimate in this project is computed from.
    """
    order_ids = [str(x) for x in path.orders["order_id"].head(40)]
    first = [path.decide(oid) for oid in order_ids]
    second = [path.decide(oid) for oid in order_ids]
    for a, b in zip(first, second, strict=True):
        assert a.action == b.action, f"order {a.order_id} changed action on retry"
        assert a.propensity == b.propensity, f"order {a.order_id} changed propensity on retry"
        assert a.p_rto == b.p_rto
        assert a.explored == b.explored


def test_different_orders_do_not_all_get_the_same_draw(path: DecisionPath) -> None:
    """NON-VACUITY for idempotency.

    A `decide()` that always shipped, or always used one fixed RNG stream, would satisfy the retry
    test perfectly. The exploration arm must actually vary between orders -- it is what makes the
    decision log honest, and CLAUDE.md forbids weakening it.
    """
    decisions = [path.decide(str(o)) for o in path.orders["order_id"].head(400)]
    assert len({d.action for d in decisions}) > 1, "every order got the same action"
    assert any(d.explored for d in decisions), "the exploration arm never fired"
    assert not all(d.explored for d in decisions), "every order was explored"
    assert len({round(d.p_rto, 6) for d in decisions}) > 50, "risk scores are near-constant"


def test_an_explicit_rng_still_overrides_the_seeded_default(path: DecisionPath) -> None:
    """The seeding is a default, not a cage: the simulator needs to drive its own stream.

    Guards the opposite failure from idempotency -- a `decide()` that ignored a caller-supplied
    generator would make every simulated exploration draw identical across a run.
    """
    oid = str(path.orders["order_id"].iloc[0])
    draws = {path.decide(oid, rng=np.random.default_rng(s)).explored for s in range(60)}
    assert len(draws) == 2, "an explicitly-seeded rng had no effect on the exploration draw"


# --- reported figures -----------------------------------------------------------------------


def test_a_reported_figure_is_reproducible(path: DecisionPath) -> None:
    """The end of the chain: a number of the kind that reaches the dashboard.

    Each link above is deterministic in isolation; this asserts they compose, which is what
    "regenerated from a clean clone" actually means.
    """
    ids = [str(x) for x in path.orders["order_id"].head(300)]
    block_rate = np.mean([path.decide(i).action == "block" for i in ids])
    again = np.mean([path.decide(i).action == "block" for i in ids])
    assert block_rate == again
    assert 0.0 < block_rate < 1.0, (
        "a degenerate block rate would make this reproducible and meaningless"
    )
