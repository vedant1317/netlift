"""Tests for the causal simulator.

These are not incidental unit tests -- they are the grounding claim. The pitch asserts that the
simulator reproduces published Indian COD base rates and that models never see the answer key.
Both must be enforced by assertions, or they are just things we said.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from netlift.sim.ground import calibrate, calibrated_config, validate
from netlift.sim.world import (
    ACTIONS,
    CONTACT_ACTIONS,
    LATENT_COLUMNS,
    OBSERVED_COLUMNS,
    CalibrationError,
    WorldConfig,
    feature_frame,
    generate,
)

N = 50_000


@pytest.fixture(scope="session")
def cfg() -> WorldConfig:
    return calibrated_config()


@pytest.fixture(scope="session")
def df(cfg: WorldConfig) -> pd.DataFrame:
    return generate(N, cfg)


# --- grounding: the marginals must match published sources -------------------------------


def test_marginal_rto_matches_published_rate(df: pd.DataFrame, cfg: WorldConfig) -> None:
    """Realised COD RTO rate must match the ~26% national figure (Shipway ShipNotes)."""
    assert abs(df["y_rto__ship_cod"].mean() - cfg.target_cod_rto_rate) < 0.01


def test_city_spread_matches_published_range(df: pd.DataFrame, cfg: WorldConfig) -> None:
    """Geographic spread must reproduce the published ~18%-35% city range."""
    rates = df.groupby("city")["y_rto__ship_cod"].mean().to_numpy()
    assert abs(np.percentile(rates, 5) - cfg.target_city_rate_low) < 0.03
    assert abs(np.percentile(rates, 95) - cfg.target_city_rate_high) < 0.03


def test_prepaid_conversion_collapses_rto(df: pd.DataFrame, cfg: WorldConfig) -> None:
    """Converting to prepaid must drop RTO to the published prepaid rate."""
    converted = df.loc[df["converts_prepaid"]]
    assert len(converted) > 1000
    assert abs(converted["y_rto__prepaid_offer"].mean() - cfg.prepaid_rto_rate) < 0.01


# --- the counterfactual structure ---------------------------------------------------------


def test_potential_outcomes_are_coupled_not_independent(df: pd.DataFrame) -> None:
    """One shared uniform per order, so outcomes are monotone in p.

    Independent draws per action would imply that whether a customer refuses when nudged is
    unrelated to whether they refuse when left alone. That is false, and it would make treatment
    effects trivially estimable in a way real data never permits. See DGP section 3.
    """
    for a in ACTIONS:
        for b in ACTIONS:
            lower = df[f"p_rto__{a}"] <= df[f"p_rto__{b}"]
            # where p_a <= p_b, y_a must be <= y_b for every single row
            assert (df.loc[lower, f"y_rto__{a}"] <= df.loc[lower, f"y_rto__{b}"]).all(), (
                f"outcomes for {a}/{b} are not coupled"
            )


def test_block_records_the_ship_counterfactual(df: pd.DataFrame) -> None:
    """Blocking produces no RTO, but what the order WOULD have done stays recorded.

    That column is the entire thesis: it is the quantity the incumbent 'cost saved' metric
    assumes it knows and cannot possibly know.
    """
    assert (df["y_rto__block"] == 0).all()
    assert (df["p_rto__block"] == 0).all()
    assert df["y_rto__ship_cod"].mean() > 0.1


def test_sleeping_dogs_have_adverse_effect(df: pd.DataFrame) -> None:
    """A segment must exist for whom contact INCREASES refusal.

    This is why uplift beats propensity targeting, and it is invisible to a risk-ranking model.
    """
    dogs = df.loc[df["is_sleeping_dog"]]
    rest = df.loc[~df["is_sleeping_dog"]]
    assert len(dogs) > 1000
    for action in CONTACT_ACTIONS:
        assert (dogs[f"p_rto__{action}"] - dogs["p_rto__ship_cod"]).mean() > 0.02
        assert (rest[f"p_rto__{action}"] - rest["p_rto__ship_cod"]).mean() < -0.02


def test_treatment_effects_are_heterogeneous(df: pd.DataFrame) -> None:
    """Effect size must vary materially with persuadability, or P2 has nothing to model."""
    rest = df.loc[~df["is_sleeping_dog"]]
    q = rest["persuadability"].quantile([0.1, 0.9])
    low = rest.loc[rest["persuadability"] <= q.iloc[0]]
    high = rest.loc[rest["persuadability"] >= q.iloc[1]]
    effect_low = (low["p_rto__ivr"] - low["p_rto__ship_cod"]).mean()
    effect_high = (high["p_rto__ivr"] - high["p_rto__ship_cod"]).mean()
    assert effect_high < effect_low - 0.10


def test_contact_effectiveness_matches_cost_ordering(df: pd.DataFrame, cfg: WorldConfig) -> None:
    """More expensive contact must be more effective, or budget allocation is trivial."""
    rest = df.loc[~df["is_sleeping_dog"]]
    base = rest["p_rto__ship_cod"].mean()
    effects = {a: rest[f"p_rto__{a}"].mean() - base for a in CONTACT_ACTIONS}
    costs = cfg.contact_cost_map
    by_cost = sorted(CONTACT_ACTIONS, key=lambda a: costs[a])
    assert effects[by_cost[0]] > effects[by_cost[1]] > effects[by_cost[2]]


# --- leakage ------------------------------------------------------------------------------


def test_no_latent_leakage(df: pd.DataFrame) -> None:
    """The model-facing frame must contain nothing the simulator knows and reality would not."""
    features = feature_frame(df)
    assert set(features.columns) == set(OBSERVED_COLUMNS)
    assert not (set(features.columns) & LATENT_COLUMNS)


def test_latent_columns_cover_every_potential_outcome() -> None:
    """A new action must not be able to slip past the leakage guard."""
    for action in ACTIONS:
        assert f"p_rto__{action}" in LATENT_COLUMNS
        assert f"y_rto__{action}" in LATENT_COLUMNS


def test_observed_features_still_carry_signal(df: pd.DataFrame) -> None:
    """Guard against over-hiding: the legitimate features must predict something.

    Razorpay documents 'lower number of prepaid orders' as a risk reason, so prepaid history is
    a real observable proxy for the latent. If it carried no signal the simulator would be
    unlearnable and every downstream result vacuous.
    """
    returning = df.loc[~df["is_new_customer"]]
    has_history = returning.loc[returning["prior_prepaid_orders"] >= 3]
    no_history = returning.loc[returning["prior_prepaid_orders"] == 0]
    assert has_history["y_rto__ship_cod"].mean() < no_history["y_rto__ship_cod"].mean() - 0.05

    defective = df.loc[df["address_defect_count"] > 0]
    clean = df.loc[df["address_defect_count"] == 0]
    assert defective["y_rto__ship_cod"].mean() > clean["y_rto__ship_cod"].mean() + 0.02


# --- reproducibility ----------------------------------------------------------------------


def test_generation_is_deterministic(cfg: WorldConfig) -> None:
    """Every figure in the pitch depends on this."""
    pd.testing.assert_frame_equal(generate(5_000, cfg, seed=7), generate(5_000, cfg, seed=7))


def test_different_seeds_give_different_populations(cfg: WorldConfig) -> None:
    a = generate(5_000, cfg, seed=7)
    b = generate(5_000, cfg, seed=8)
    assert not a["order_value"].equals(b["order_value"])


def test_geography_is_stable_across_samples(cfg: WorldConfig) -> None:
    """Regression test for the 2026-08-24 calibration bug.

    City effects were drawn as 30 random normals per sample, so calibration solved against one
    30-sample realisation and did not transfer to the next. Geography must be a fixed property
    of the world.
    """
    a = generate(20_000, cfg, seed=11).groupby("city")["p_rto__ship_cod"].mean()
    b = generate(20_000, cfg, seed=99).groupby("city")["p_rto__ship_cod"].mean()
    assert (a - b).abs().max() < 0.02


def test_calibration_transfers_to_fresh_samples(cfg: WorldConfig) -> None:
    """The real thing the bug broke: calibration must hold on data it was not solved on."""
    for seed in (101, 202, 303):
        rate = generate(30_000, cfg, seed=seed)["y_rto__ship_cod"].mean()
        assert abs(rate - cfg.target_cod_rto_rate) < 0.015


# --- calibration --------------------------------------------------------------------------


def test_calibration_is_solved_not_hardcoded(cfg: WorldConfig) -> None:
    assert cfg.beta0 != 0.0
    assert cfg.city_sigma > 0.0


def test_calibration_raises_rather_than_fudging() -> None:
    """An unreachable target must fail loudly. A silent fudge invalidates the grounding claim."""
    impossible = WorldConfig.from_priors().__class__(
        target_cod_rto_rate=0.26, target_city_rate_low=0.01, target_city_rate_high=0.99
    )
    with pytest.raises(CalibrationError):
        calibrate(impossible, probe_n=20_000)


def test_validate_refuses_small_samples(cfg: WorldConfig) -> None:
    with pytest.raises(ValueError, match="at least"):
        validate(generate(100, cfg), cfg)
