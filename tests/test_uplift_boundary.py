"""Guards on the sleeping-dog observability sweep.

The load-bearing test in this file is `test_lambda_zero_is_bit_identical`. Everything else in
`eval/uplift_boundary.py` is a sensitivity analysis over alternative worlds, and a sensitivity
analysis that quietly perturbed the world it is measured against would be worthless -- worse, it
would look like ADR-0008's failed gate had been retuned into a pass. The digests below were
captured from a clean checkout BEFORE `sleeping_dog_observability` existed and are pasted in
unchanged, so any drift in the shipped draw fails here rather than in a headline number.
"""

from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from netlift.eval.stats import paired_difference, paired_difference_of
from netlift.eval.uplift_boundary import (
    _CALIBRATION_CACHE,
    ARMS,
    BASELINE,
    CHALLENGER,
    Boundary,
    BoundaryScan,
    LambdaPoint,
    WorldPoint,
    config_at,
    crossing,
    interpolate_at,
    measure_lambda,
    scan,
    uplift_correlations,
)
from netlift.sim.world import (
    WorldConfig,
    generate,
    sleeping_dog_propensity,
    sleeping_dog_signal,
)

# --- the pre-change snapshot -------------------------------------------------------------------
# Captured on the shipped world before sim/world.py was touched:
#   generate(3000, cfg, seed=s) for s in (11, 12, 4242), uncalibrated and calibrated.
# The calibration constants are the solved (beta0, city_sigma) at the time of capture, hard-coded
# so this test never depends on data/processed/calibration.json.
SNAPSHOT_BETA0 = -2.623371513997024
SNAPSHOT_CITY_SIGMA = 0.3145464596958294
SNAPSHOT_N = 3000
SNAPSHOT_COLUMNS = 42

# (label, seed) -> (sleeping-dog digest, full-frame digest, realised dog share)
SNAPSHOT: dict[tuple[str, int], tuple[str, str, float]] = {
    ("uncalibrated", 11): ("33e29d46d9a5693aedb87b1173c94006",
                           "9c3f7576c3fb757f11758139c8efb348", 0.078333),
    ("uncalibrated", 12): ("2b1a7f1d00e91b35a1d7a7818d51f1be",
                           "16188520d41b6d353c3c687c931da64f", 0.082667),
    ("uncalibrated", 4242): ("33e6dca4cb02dda329675195aab5d7a5",
                             "1078d7f765443d11c1353219e488f8cb", 0.079000),
    ("calibrated", 11): ("33e29d46d9a5693aedb87b1173c94006",
                         "db592455b7c2a49e57fc1ff5c1978128", 0.078333),
    ("calibrated", 12): ("2b1a7f1d00e91b35a1d7a7818d51f1be",
                         "f1c60150c7b9dc79615b218840ba7bee", 0.082667),
    ("calibrated", 4242): ("33e6dca4cb02dda329675195aab5d7a5",
                           "1a868f8638b1c3c68870f62a14e54654", 0.079000),
}

LAMBDA_GRID = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0)


def _column_digest(s: pd.Series) -> str:
    """Hash a column's raw bytes -- bit equality, not `assert_frame_equal` tolerance."""
    h = hashlib.sha256()
    h.update(str(s.name).encode())
    h.update(str(s.dtype).encode())
    a = s.to_numpy()
    if a.dtype == object:
        h.update(b"|".join(repr(v).encode() for v in a))
    else:
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def _frame_digest(df: pd.DataFrame) -> str:
    h = hashlib.sha256()
    h.update(f"{df.shape}".encode())
    for c in df.columns:
        h.update(_column_digest(df[c]).encode())
    return h.hexdigest()[:32]


def _dog_digest(dogs: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(dogs).tobytes()).hexdigest()[:32]


def _configs() -> dict[str, WorldConfig]:
    base = WorldConfig.from_priors()
    return {
        "uncalibrated": base,
        "calibrated": base.with_calibration(SNAPSHOT_BETA0, SNAPSHOT_CITY_SIGMA),
    }


# --- 1. the shipped world is untouched ----------------------------------------------------------


def test_default_config_ships_with_the_knob_off():
    assert WorldConfig.from_priors().sleeping_dog_observability == 0.0
    assert WorldConfig().sleeping_dog_observability == 0.0


@pytest.mark.parametrize(("label", "seed"), sorted(SNAPSHOT))
def test_lambda_zero_is_bit_identical(label: str, seed: int):
    """THE regression test. Digests captured before the knob existed must still match exactly."""
    cfg = _configs()[label]
    assert cfg.sleeping_dog_observability == 0.0
    df = generate(SNAPSHOT_N, cfg, seed=seed)
    dog_digest, frame_digest, share = SNAPSHOT[(label, seed)]

    assert len(df.columns) == SNAPSHOT_COLUMNS, "a new column changes the frame digest"
    assert _dog_digest(df["is_sleeping_dog"].to_numpy()) == dog_digest
    assert _frame_digest(df) == frame_digest, (
        "the shipped world drifted. ADR-0008's gate was decided on this exact draw; if this "
        "digest changes, the sweep is measuring a different world than the ADR did."
    )
    assert df["is_sleeping_dog"].mean() == pytest.approx(share, abs=1e-6)


def test_lambda_zero_propensity_is_the_literal_rate():
    """Not `sigmoid(logit(rate))`, which is only approximately the rate."""
    cfg = WorldConfig.from_priors()
    df = generate(500, cfg, seed=3)
    p = sleeping_dog_propensity(
        cfg,
        df["is_new_customer"].to_numpy(),
        df["category"].to_numpy(),
        df["prior_cod_orders"].to_numpy(),
        df["order_value"].to_numpy(),
    )
    assert np.all(p == cfg.sleeping_dog_rate)


def test_downstream_columns_are_unchanged_at_lambda_zero():
    """The uniform is drawn unconditionally, so the RNG stream position cannot shift."""
    cfg = WorldConfig.from_priors()
    a = generate(2000, cfg, seed=99)
    b = generate(2000, replace(cfg, sleeping_dog_observability=0.0), seed=99)
    for col in ("u_outcome", "u_convert", "rto_cost", "p_rto__ivr", "address_text"):
        assert np.array_equal(a[col].to_numpy(), b[col].to_numpy()), col


# --- 2. the invariant that makes the sweep mean anything ----------------------------------------


@pytest.mark.parametrize("lam", LAMBDA_GRID)
def test_marginal_sleeping_dog_rate_is_held_fixed(lam: float):
    """lambda moves PREDICTABILITY only. If it also moved the 8% rate, the sweep would be
    confounded: uplift could win because there were fewer sleeping dogs, not because it saw them."""
    cfg = replace(WorldConfig.from_priors(), sleeping_dog_observability=lam)
    df = generate(20_000, cfg, seed=7)
    p = sleeping_dog_propensity(
        cfg,
        df["is_new_customer"].to_numpy(),
        df["category"].to_numpy(),
        df["prior_cod_orders"].to_numpy(),
        df["order_value"].to_numpy(),
    )
    assert float(p.mean()) == pytest.approx(cfg.sleeping_dog_rate, abs=1e-9)
    # The realised share is still a Bernoulli draw around that mean, exactly as it always was.
    assert float(df["is_sleeping_dog"].mean()) == pytest.approx(cfg.sleeping_dog_rate, abs=0.006)


def test_identifiability_increases_monotonically_in_lambda():
    """The whole point of the knob: membership goes from unpredictable to strongly predictable."""
    aucs, spreads = [], []
    for lam in LAMBDA_GRID:
        cfg = replace(WorldConfig.from_priors(), sleeping_dog_observability=lam)
        df = generate(20_000, cfg, seed=7)
        p = sleeping_dog_propensity(
            cfg,
            df["is_new_customer"].to_numpy(),
            df["category"].to_numpy(),
            df["prior_cod_orders"].to_numpy(),
            df["order_value"].to_numpy(),
        )
        dogs = df["is_sleeping_dog"].to_numpy()
        aucs.append(0.5 if p.std() == 0 else float(roc_auc_score(dogs, p)))
        spreads.append(float(p.std()))

    assert aucs[0] == pytest.approx(0.5), "lambda = 0 must be pure coin-flip membership"
    assert spreads[0] == 0.0
    assert all(b > a for a, b in zip(aucs[:-1], aucs[1:], strict=True)), aucs
    assert all(b > a for a, b in zip(spreads[:-1], spreads[1:], strict=True)), spreads
    assert aucs[-1] > 0.9, "the top of the grid must reach 'strongly predictable'"


def test_signal_is_standardised_within_the_draw():
    """So that lambda means logits-per-SD in every world, not just the one it was tuned on."""
    cfg = WorldConfig.from_priors()
    df = generate(5000, cfg, seed=5)
    s = sleeping_dog_signal(
        cfg,
        df["is_new_customer"].to_numpy(),
        df["category"].to_numpy(),
        df["prior_cod_orders"].to_numpy(),
        df["order_value"].to_numpy(),
    )
    assert float(s.mean()) == pytest.approx(0.0, abs=1e-12)
    assert float(s.std()) == pytest.approx(1.0, abs=1e-12)


def test_negative_observability_is_rejected():
    cfg = replace(WorldConfig.from_priors(), sleeping_dog_observability=-0.5)
    with pytest.raises(ValueError, match="must be >= 0"):
        sleeping_dog_propensity(
            cfg,
            np.zeros(4, dtype=bool),
            np.array(["apparel"] * 4),
            np.zeros(4),
            np.full(4, 899.0),
        )


# --- 3. the break-even search --------------------------------------------------------------------


def test_crossing_interpolates_linearly():
    assert crossing([0.0, 1.0], [-1.0, 1.0]) == pytest.approx(0.5)
    assert crossing([0.0, 2.0, 4.0], [-3.0, -1.0, 3.0]) == pytest.approx(2.5)


def test_crossing_reports_no_crossing_rather_than_extrapolating():
    assert crossing([0.0, 1.0, 2.0], [-3.0, -2.0, -1.0]) is None


def test_crossing_when_already_above_zero():
    assert crossing([0.0, 1.0], [0.5, 2.0]) == 0.0


def test_crossing_uses_the_first_upward_crossing_only():
    assert crossing([0.0, 1.0, 2.0, 3.0], [-1.0, 1.0, -1.0, 1.0]) == pytest.approx(0.5)


def test_crossing_rejects_mismatched_grids():
    with pytest.raises(ValueError):
        crossing([0.0, 1.0], [0.0])


def test_interpolate_at_reads_the_curve():
    assert interpolate_at([0.0, 1.0], [0.2, 0.6], 0.5) == pytest.approx(0.4)
    assert interpolate_at([0.0, 1.0], [0.2, 0.6], None) is None


def test_boundary_describe_is_honest_about_not_reaching_it():
    assert "not reached" in Boundary(None, None, None).describe("lambda")
    assert Boundary(1.5, 1.0, 2.0).describe("lambda") == "1.5 [1, 2]"


def _world(lam: float, seed: int, up: float, base: float, corr: float) -> WorldPoint:
    return WorldPoint(
        lam=lam,
        seed=seed,
        per_100={a: base for a in ARMS} | {CHALLENGER: up, BASELINE: base},
        net_rupees={a: base * 1000 for a in ARMS} | {CHALLENGER: up * 1000, BASELINE: base * 1000},
        contacted={a: 1_000 for a in ARMS},
        spend={a: 8_000.0 for a in ARMS},
        # Held flat across arms and lambdas: this fixture exercises the aggregation and the
        # boundary arithmetic, so the mechanism channel must not vary and confound them.
        dog_contact_rate={a: 0.08 for a in ARMS},
        corr_by_arm={"whatsapp": corr, "sms": corr, "ivr": corr},
        sleeping_dog_share=0.08,
    )


def _synthetic_point(lam: float, up: float, corr: float) -> LambdaPoint:
    worlds = tuple(
        _world(lam, s, up + 0.02 * i, 5.5, corr + 0.005 * i)
        for i, s in enumerate((11, 22, 33, 44, 55))
    )
    return LambdaPoint(
        lam=lam,
        worlds=worlds,
        gate=paired_difference(
            [w.per_100[CHALLENGER] for w in worlds], [w.per_100[BASELINE] for w in worlds]
        ),
        net_gate=paired_difference(
            [w.net_rupees[CHALLENGER] for w in worlds], [w.net_rupees[BASELINE] for w in worlds]
        ),
        correlation=paired_difference_of([w.mean_corr for w in worlds]),
    )


def test_scan_table_and_boundary_on_a_synthetic_curve():
    """Exercises the aggregation and the boundary arithmetic without paying for simulations."""
    points = (
        _synthetic_point(0.0, 4.3, 0.24),
        _synthetic_point(1.0, 5.3, 0.45),
        _synthetic_point(2.0, 6.3, 0.65),
    )
    xs = [p.lam for p in points]
    lam_point = crossing(xs, [p.gate.mean for p in points])
    scan_result = BoundaryScan(
        points=points,
        lambda_boundary=Boundary(
            point=lam_point,
            optimistic=crossing(xs, [p.gate.ci_high for p in points]),
            pessimistic=crossing(xs, [p.gate.ci_low for p in points]),
        ),
        correlation_boundary=Boundary(
            point=interpolate_at(xs, [p.correlation.mean for p in points], lam_point),
            optimistic=None,
            pessimistic=None,
        ),
        n_live=1000,
        n_history=1000,
        budget_per_order=1.0,
        seeds=(11, 22, 33, 44, 55),
    )

    assert scan_result.shipped.lam == 0.0
    assert not points[0].beats_baseline
    assert points[2].beats_baseline
    # per-world differences are -1.2, -1.18, ... so break-even sits just past lambda = 1.
    assert scan_result.lambda_boundary.point == pytest.approx(1.18, abs=0.05)
    assert scan_result.correlation_boundary.point == pytest.approx(0.49, abs=0.02)

    table = scan_result.table()
    assert list(table["lambda"]) == [0.0, 1.0, 2.0]
    assert table["gate_diff"].is_monotonic_increasing
    assert set(table["beats_baseline"]) == {False, True}
    # The summary must label itself, so a number lifted out of a terminal cannot read as a gate.
    assert "ALTERNATIVE-WORLD" in scan_result.summary()
    assert "ADR-0008 is not overturned" in scan_result.summary()


def test_scan_requires_the_shipped_world_as_anchor():
    with pytest.raises(ValueError, match="lambda = 0"):
        scan(lambdas=(1.0, 2.0))


def test_config_at_sets_lambda_without_disturbing_calibration():
    sentinel_seed = -12345
    _CALIBRATION_CACHE[sentinel_seed] = WorldConfig.from_priors().with_calibration(-2.5, 0.31)
    try:
        cfg = config_at(1.5, sentinel_seed)
        assert cfg.sleeping_dog_observability == 1.5
        assert (cfg.beta0, cfg.city_sigma) == (-2.5, 0.31)
        assert config_at(0.0, sentinel_seed).sleeping_dog_observability == 0.0
    finally:
        _CALIBRATION_CACHE.pop(sentinel_seed, None)


def test_uplift_correlations_are_per_contact_arm():
    n = 200
    rng = np.random.default_rng(0)
    truth = pd.DataFrame({a: rng.normal(size=n) for a in ("whatsapp", "sms", "ivr")})
    predicted = truth.copy()
    predicted["ivr"] = -truth["ivr"]
    corrs = uplift_correlations(predicted, truth)
    assert set(corrs) == {"whatsapp", "sms", "ivr"}
    assert corrs["whatsapp"] == pytest.approx(1.0)
    assert corrs["ivr"] == pytest.approx(-1.0)


def test_uplift_correlations_skip_arms_that_were_not_modelled():
    truth = pd.DataFrame({a: np.arange(10.0) for a in ("whatsapp", "sms", "ivr")})
    assert set(uplift_correlations(truth[["sms"]], truth)) == {"sms"}


# --- 4. the real thing, kept out of the default run for runtime ---------------------------------


@pytest.mark.slow
def test_measure_lambda_end_to_end():
    """One real boundary point. Small worlds -- this checks wiring, not the reported numbers.

    `n_live` cannot go below ~6,000 here and it is not a tuning knob. `measure_world` splits the
    live frame 50/50 for train/test, and the pilot's half is spread over five arms, so n_live=3,000
    leaves ~300 observations per arm against `TLearner.MIN_ARM_OBSERVATIONS = 500` -- and the
    T-learner correctly refuses to fit. 10,000 leaves headroom for the split being random rather
    than exact. See `test_the_tlearner_refuses_a_pilot_too_thin_to_learn_from`, which pins that
    guard so this test cannot be "fixed" by weakening it.
    """
    point = measure_lambda(0.0, seeds=(11, 22), n_live=10_000, n_history=3000)
    assert len(point.worlds) == 2
    assert set(point.worlds[0].per_100) == set(ARMS)
    assert point.gate.n == 2
    assert 0.0 <= point.correlation.mean <= 1.0


def test_the_tlearner_refuses_a_pilot_too_thin_to_learn_from():
    """The guard that caught the misconfigured test above, pinned so it stays loud.

    A T-learner fitted on a few hundred observations per arm would return uplift estimates that are
    noise, and every downstream number -- the gate, the boundary, the correlation -- would look
    entirely plausible. `NotRandomised` is the difference between a wrong answer and no answer,
    which is the distinction this whole project is about.

    n_live=2,000 is chosen against the measured threshold, not guessed: the pilot's control arm
    holds 381 rows there and 602 at n_live=3,000, against `MIN_ARM_OBSERVATIONS = 500`. The
    assertion below re-measures it, so this test fails loudly if the fixture ever stops being thin
    rather than passing for the wrong reason.
    """
    from netlift.scenario import build_scenario
    from netlift.uplift.tlearner import (
        CONTROL_ARM,
        MIN_ARM_OBSERVATIONS,
        NotRandomised,
        TLearner,
    )

    scenario = build_scenario(n_history=2_000, n_live=2_000, seed=11)
    thin = scenario.log_pilot
    control = int((thin["action"] == CONTROL_ARM).sum())
    assert control < MIN_ARM_OBSERVATIONS, (
        f"fixture is no longer thin ({control} control rows) -- this test would pass vacuously"
    )
    with pytest.raises(NotRandomised, match="too few observations"):
        TLearner().fit(thin)
