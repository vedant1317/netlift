"""Properties the project's claims rest on, asserted where they can actually fail.

Four defects were found by hand in a repo whose entire claim is honest measurement. Each was
invisible to reading and each would have been caught by an assertion of the *property* rather
than of the implementation:

1. A mislabelled statistic (`mean / np.std(diff)`, thresholded at 2.0 as if it were a
   significance level) decided four gates. See `test_a_gate_does_not_pass_on_the_retired_sigma`.
2. ADR-0007 Decision 1 -- "address features are removed from the risk model's feature set" --
   was published and never implemented. The model kept training on six ground-truth
   `address_has_*` flags the ADR itself calls "unavailable in reality". See
   `test_adr_0007_no_address_feature_reaches_the_shipped_model_at_runtime`.
3. Published figures were string literals no code computed.
4. A disk cache was consulted before an `enabled` check, so results could be mislabelled by
   provenance.

The organising rule here is the ORACLE boundary: evaluation code may read the simulator's answer
key, product-path code may never. Defect 2 proves that reading imports is not enough to check it,
so the boundary tests inspect the design matrix a fitted estimator was **actually handed**, and
each carries a non-vacuity partner proving the check can fail.

Deliberately small worlds with pinned seeds. Nothing here asserts a headline figure, so no test
can be "fixed" by nudging a DGP parameter.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import fields, replace

import numpy as np
import pandas as pd
import pytest

import netlift.models.risk as risk_module
from netlift.adapters.razorpay import RazorpayAdapter
from netlift.decide.economics import MerchantEconomics
from netlift.decide.policy import EVPolicy
from netlift.eval.address_gate import ARMS as ADDRESS_ARMS
from netlift.eval.address_gate import AddressGateResult
from netlift.eval.compare import ARMS as COMPARE_ARMS
from netlift.eval.compare import ComparisonResult
from netlift.eval.stats import PairedDifference, paired_difference_of
from netlift.eval.uplift_compare import ARMS as UPLIFT_ARMS
from netlift.eval.uplift_compare import UpliftComparison
from netlift.models.risk import ADDRESS_ORACLE_COLUMNS, FEATURES, RiskModel
from netlift.pipeline import DecisionPath
from netlift.scenario import build_scenario
from netlift.sim.ground import calibrated_config, validate
from netlift.sim.policies import LOG_COLUMNS, OUTCOME_MODEL_FEATURES
from netlift.sim.world import (
    ACTIONS,
    LATENT_COLUMNS,
    OBSERVED_COLUMNS,
    WorldConfig,
    draw_population,
    generate,
)

#: Small enough for the default suite, large enough that a fitted model and a split mean
#: something. World *calibration* dominates the runtime of these tests, not `n_live`.
N_HISTORY = 3_000
N_LIVE = 3_000
SEED = 11

#: `max_iter` is a speed knob and nothing under test depends on it. `features` is left at its
#: default on purpose -- the default feature set is precisely what these tests are about.
MAX_ITER = 40

#: An exploration rate chosen so all three propensity regimes (explored / blocked / plain ship)
#: occur in a 60-order sample. The invariant being checked is independent of its value.
EPSILON_MIXED = 0.40
N_DECISIONS = 60

#: The project's default seed, pinned here so every tolerance below is deterministic rather
#: than a coin flip. 40k rows keeps the binomial standard error on an 8% rate at ~0.14pp.
DGP_SEED = 20_260_905
DGP_N = 40_000

# --- what counts as the answer key -------------------------------------------------------------

#: Columns whose *name* makes them oracle. `LATENT_COLUMNS` already carries the simulator's
#: latents and every potential outcome; the rest are named explicitly because the brief names
#: them, and because a frozenset that quietly shrank would otherwise weaken this file silently.
ORACLE_NAMES: frozenset[str] = frozenset(LATENT_COLUMNS) | {
    "address_quality",
    "converts_prepaid",
    "is_sleeping_dog",
    "persuadability",
    "u_convert",
    "u_outcome",
}

#: Prefix rules, so a *new* action or a new shared uniform cannot slip past the name list.
#: Note `y_rto` (singular, no action suffix) is the REVEALED outcome a production system records
#: and a legitimate training label -- it is not an oracle column, and `test_the_decision_log...`
#: asserts it stays present under exactly that name.
ORACLE_PREFIXES: tuple[str, ...] = ("p_rto__", "y_rto__", "u_")


def oracle_columns_in(columns: Iterable[str]) -> list[str]:
    """Every answer-key column in `columns`, sorted. The single definition of the boundary."""
    return sorted(
        c for c in columns if c in ORACLE_NAMES or c.startswith(ORACLE_PREFIXES)
    )


def _population_digest(pop: dict[str, np.ndarray]) -> str:
    """A content hash of one `draw_population` result: values, dtypes and key names."""
    h = hashlib.sha256()
    for key in sorted(pop):
        value = np.asarray(pop[key])
        h.update(key.encode())
        h.update(str(value.dtype).encode())
        if value.dtype == object:
            h.update("|".join(map(str, value.ravel())).encode())
        else:
            h.update(np.ascontiguousarray(value).tobytes())
    return h.hexdigest()[:32]


#: The shipped world, recorded. `WorldConfig()` defaults, `n=2000`, seed 4242 -- no priors file
#: and no calibration involved, so this digest is a pure function of `draw_population` and the
#: dataclass defaults. It moves if, and only if, the population a shipped run draws moves.
SHIPPED_POPULATION_DIGEST = "149f22dbd409c95bd03cc87e2922fa16"
DIGEST_N = 2_000
DIGEST_SEED = 4_242


# --- fixtures -----------------------------------------------------------------------------------


@pytest.fixture(scope="session")
def cfg() -> WorldConfig:
    """The calibrated world, solved once. Passed explicitly everywhere below so no test in this
    file triggers a re-solve against a non-default seed."""
    return calibrated_config()


@pytest.fixture(scope="session")
def scn(cfg: WorldConfig):
    return build_scenario(n_history=N_HISTORY, n_live=N_LIVE, cfg=cfg, seed=SEED)


@pytest.fixture(scope="session")
def dgp(cfg: WorldConfig) -> pd.DataFrame:
    """One large pinned population, for the marginal-rate assertions."""
    return generate(DGP_N, cfg, seed=DGP_SEED)


@pytest.fixture
def design_matrices(monkeypatch) -> list[pd.DataFrame]:
    """Capture every design matrix a `RiskModel` actually builds, at runtime.

    Deliberately not an assertion about `FEATURES` as imported: defect 2 was a constant that read
    correctly next to plumbing that did not use it. The question is what the estimator was handed.
    """
    seen: list[pd.DataFrame] = []
    real = risk_module.design_matrix

    def spy(df: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
        matrix = real(df, columns)
        seen.append(matrix)
        return matrix

    monkeypatch.setattr(risk_module, "design_matrix", spy)
    return seen


def _product_path(scn, model: RiskModel, epsilon: float) -> DecisionPath:
    """The product path, assembled exactly as `api.main._decision_path` assembles it.

    `RazorpayAdapter(config=None)` is the established idiom: the suite must never be able to
    create a real order, and must not behave differently on a machine that has test keys in .env.
    """
    return DecisionPath(
        risk=model,
        economics=MerchantEconomics(margin_rate=0.10),
        orders=scn.live,
        epsilon=epsilon,
        adapter=RazorpayAdapter(config=None),
    )


@pytest.fixture(scope="session")
def product_model(scn) -> RiskModel:
    """The shipped risk model, fitted on the shipped seam: an exploring policy's decision log."""
    return RiskModel(max_iter=MAX_ITER).fit(scn.log_exploring)


@pytest.fixture(scope="session")
def decisions(scn, product_model: RiskModel) -> list:
    """Real product-path decisions, computed once and read by several tests."""
    path = _product_path(scn, product_model, EPSILON_MIXED)
    return [path.decide(oid) for oid in scn.live["order_id"].head(N_DECISIONS)]


# --- 1. the oracle boundary ---------------------------------------------------------------------


def test_the_oracle_column_set_covers_every_action_the_simulator_knows() -> None:
    """The boundary definition itself must not rot when an action is added.

    Catches: a seventh action lands in `ACTIONS`, its `p_rto__`/`y_rto__` columns appear in every
    generated frame, and a name-list-only leakage check silently stops covering them.
    """
    for action in ACTIONS:
        for column in (f"p_rto__{action}", f"y_rto__{action}"):
            assert oracle_columns_in([column]) == [column], (
                f"{column} is a potential outcome and is not classed as oracle"
            )
    assert set(LATENT_COLUMNS) <= ORACLE_NAMES, "a latent column escaped the oracle set"
    assert not oracle_columns_in(OBSERVED_COLUMNS), (
        "an oracle column is being advertised as observable: "
        f"{oracle_columns_in(OBSERVED_COLUMNS)}"
    )
    leaked = oracle_columns_in(FEATURES)
    assert not leaked, f"oracle column in FEATURES: {leaked}"
    assert not oracle_columns_in(OUTCOME_MODEL_FEATURES)


def test_the_frames_the_product_path_reads_really_do_carry_the_answer_key(scn) -> None:
    """Non-vacuity for every boundary test below: the source data genuinely holds the truth.

    Catches: a refactor that stops emitting potential outcomes onto `scenario.live`, after which
    every leakage assertion in this file would pass for the wrong reason.
    """
    present = oracle_columns_in(scn.live.columns)
    for action in ACTIONS:
        assert f"p_rto__{action}" in present
        assert f"y_rto__{action}" in present
    for column in ("u_outcome", "u_convert", "is_sleeping_dog", "address_quality"):
        assert column in present, f"{column} missing from the population the product path reads"
    assert len(present) >= 2 * len(ACTIONS) + 4, (
        f"only {len(present)} oracle columns on scenario.live; the boundary tests would be weak"
    )


def test_no_oracle_column_reaches_a_product_path_design_matrix(
    scn, product_model, design_matrices
) -> None:
    """The boundary, checked on the matrices the estimator was actually given.

    Catches defect 2's whole class: a feature list, a log allowlist or a join that hands the
    model something the simulator knows and reality does not. Reading imports cannot see this;
    ADR-0007 sat unimplemented for weeks in plain sight.

    Exercises fit, bulk scoring, the EV policy and the live per-order decision path, because a
    leak on any one of them invalidates every number downstream of it.
    """
    RiskModel(max_iter=MAX_ITER).fit(scn.log_exploring)
    product_model.score(scn.live.head(256))
    EVPolicy(product_model.score, MerchantEconomics(margin_rate=0.10)).action_probabilities(
        scn.live.head(256)
    )
    _product_path(scn, product_model, 0.10).decide(scn.live["order_id"].iloc[0])

    assert len(design_matrices) >= 4, (
        f"expected a matrix from each of fit/score/policy/decide, captured {len(design_matrices)}"
    )
    for matrix in design_matrices:
        leaked = oracle_columns_in(matrix.columns)
        assert not leaked, f"oracle columns reached a product design matrix: {leaked}"

    trained_on = tuple(product_model.model.feature_names_in_)
    assert not oracle_columns_in(trained_on), (
        f"the fitted estimator was trained on oracle columns: {oracle_columns_in(trained_on)}"
    )
    assert trained_on == FEATURES


def test_the_oracle_detector_fires_when_an_answer_key_column_is_present(
    scn, design_matrices
) -> None:
    """Non-vacuity partner for the test above: a real leak must be caught, not silently pass.

    Catches: a design matrix that comes back empty, a spy that stops recording, or a
    `oracle_columns_in` that stops matching -- each of which turns the boundary test green.
    """
    leaky = scn.log_exploring.merge(
        scn.live[["order_id", "p_rto__ship_cod", "is_sleeping_dog", "u_outcome"]],
        on="order_id",
        how="left",
    )
    RiskModel(
        max_iter=MAX_ITER,
        features=FEATURES + ("p_rto__ship_cod", "is_sleeping_dog", "u_outcome"),
    ).fit(leaky)

    assert design_matrices, "the design-matrix spy recorded nothing"
    caught = oracle_columns_in(design_matrices[-1].columns)
    assert caught == ["is_sleeping_dog", "p_rto__ship_cod", "u_outcome"], (
        f"the detector missed a deliberately planted leak; it saw {caught}"
    )


def test_the_decision_log_the_product_trains_on_is_an_allowlist(scn) -> None:
    """A production log records what production could record, and nothing else.

    Catches: a new simulator column reaching the estimators or the risk model by riding along on
    the log. `LOG_COLUMNS` is an allowlist precisely so that requires a deliberate edit.
    """
    for name in ("log_incumbent", "log_exploring", "log_ship_all", "log_pilot"):
        log = getattr(scn, name)
        leaked = oracle_columns_in(log.columns)
        assert not leaked, f"scenario.{name} carries oracle columns: {leaked}"
        assert tuple(log.columns) == LOG_COLUMNS, f"scenario.{name} is not the allowlisted shape"
        assert "y_rto" in log.columns, (
            "the revealed outcome must stay logged under `y_rto`; renaming it to an action-"
            "suffixed name would make it indistinguishable from a potential outcome"
        )


def test_adr_0007_no_address_feature_reaches_the_shipped_model_at_runtime(
    scn, product_model
) -> None:
    """ADR-0007 Decision 1, asserted as the ADR states it rather than as the code behaves.

    Catches defect 2 exactly: "Address features are removed from the risk model's feature set"
    was accepted on 2026-08-30 and never implemented, so every model in the repo trained on six
    ground-truth `address_has_*` flags the ADR calls "unavailable in reality".

    Written against the *fitted estimator* and against the constructor default, because those are
    the two places a decision can be reverted without anyone noticing.
    """
    assert ADDRESS_ORACLE_COLUMNS, "no address oracle columns are known; this test is vacuous"
    assert set(ADDRESS_ORACLE_COLUMNS) <= set(OBSERVED_COLUMNS), (
        "the columns ADR-0007 removes must still be available to the incumbent replica, or the "
        "exclusion below is not an exclusion of anything"
    )
    assert set(ADDRESS_ORACLE_COLUMNS) <= set(scn.log_exploring.columns), (
        "the training log must carry the address flags for their absence to mean anything"
    )

    trained_on = tuple(product_model.model.feature_names_in_)
    banned = [c for c in trained_on if c.startswith(("address_", "addr_"))]
    assert not banned, f"ADR-0007 Decision 1 is not implemented: model trained on {banned}"
    assert len(trained_on) == 7, f"expected 7 shipped features, got {len(trained_on)}: {trained_on}"
    assert RiskModel().features == FEATURES, (
        "the no-argument constructor is what the product path uses; it must be the shipped set"
    )
    assert set(FEATURES) == set(OBSERVED_COLUMNS) - set(ADDRESS_ORACLE_COLUMNS)


# --- 2. DGP invariants --------------------------------------------------------------------------


def test_potential_outcomes_are_coupled_through_one_uniform_per_order(dgp: pd.DataFrame) -> None:
    """`y(a) = u < p_a` exactly, for every action, from a single shared uniform per order.

    Catches: an independent draw per action. That would mean whether a customer refuses when
    nudged is unrelated to whether they refuse when left alone -- false, and it makes treatment
    effects trivially estimable in a way real data never permits. Asserted as an identity rather
    than as monotonicity, so a per-action re-draw that happens to preserve the ordering is caught.
    """
    u = dgp["u_outcome"].to_numpy()
    for action in ACTIONS:
        expected = (u < dgp[f"p_rto__{action}"].to_numpy()).astype(int)
        actual = dgp[f"y_rto__{action}"].to_numpy()
        mismatched = int((expected != actual).sum())
        assert mismatched == 0, (
            f"y_rto__{action} is not u_outcome < p_rto__{action} on {mismatched} of "
            f"{len(dgp)} orders; the potential outcomes are no longer coupled"
        )


def test_the_shipped_sleeping_dog_rate_is_eight_percent(cfg: WorldConfig, dgp) -> None:
    """The 8% marginal rate, as a parameter and as a realised share.

    Catches: an opt-in observability knob (or any other change) that moves the *size* of the
    sleeping-dog segment while claiming to move only its predictability. ADR-0008's failed gate
    is reported against this population; a segment that quietly grew would rewrite that result.
    """
    assert WorldConfig().sleeping_dog_rate == 0.08
    assert cfg.sleeping_dog_rate == 0.08, (
        f"the calibrated world's sleeping-dog rate is {cfg.sleeping_dog_rate}, not 0.08"
    )
    share = float(dgp["is_sleeping_dog"].mean())
    assert abs(share - 0.08) < 0.006, (
        f"realised sleeping-dog share is {share:.4f} at n={len(dgp)}, seed {DGP_SEED}; "
        "0.08 +/- 0.006 is ~4 binomial standard errors, so this is a real shift, not noise"
    )


def test_the_shipped_world_is_the_default_world() -> None:
    """The population a default run draws, recorded as a digest.

    Catches: any change to `draw_population` -- a new unconditional RNG draw, a reordered draw, a
    changed default parameter -- that shifts every downstream column of the shipped world. An
    opt-in knob whose default is advertised as neutral either keeps this digest or it was not
    neutral. Independent of priors.yaml and of calibration, so a sourced-value edit does not
    fire it.
    """
    base = WorldConfig()
    pop = draw_population(DIGEST_N, base, np.random.default_rng(DIGEST_SEED))
    assert _population_digest(pop) == SHIPPED_POPULATION_DIGEST, (
        "the default population draw changed. If this was an intentional DGP change, every "
        "figure in the pitch moves with it and the digest must be re-recorded deliberately; if "
        "it was meant to be a neutral opt-in default, it is not neutral."
    )
    assert _population_digest(
        draw_population(DIGEST_N, base, np.random.default_rng(DIGEST_SEED))
    ) == SHIPPED_POPULATION_DIGEST, "the draw is not reproducible within a single process"


def test_the_sleeping_dog_knob_is_off_and_neutral_by_default() -> None:
    """`sleeping_dog_observability` must default to 0.0 and change nothing at 0.0.

    Catches: a counterfactual sweep knob that silently re-parameterises the shipped world. Also
    pins the stronger promise the knob makes -- that it consumes the same RNG stream at every
    value -- by checking that draws taken *after* the segment are untouched when it is raised.
    """
    base = WorldConfig()
    assert base.sleeping_dog_observability == 0.0, (
        "the shipped world must be the lambda=0 world; anything else changes ADR-0008's premise"
    )

    default = draw_population(DIGEST_N, base, np.random.default_rng(DIGEST_SEED))
    explicit_zero = draw_population(
        DIGEST_N, replace(base, sleeping_dog_observability=0.0), np.random.default_rng(DIGEST_SEED)
    )
    assert _population_digest(default) == _population_digest(explicit_zero)

    swept = draw_population(
        DIGEST_N, replace(base, sleeping_dog_observability=1.5), np.random.default_rng(DIGEST_SEED)
    )
    for column in ("u_outcome", "u_convert", "rto_cost"):
        assert np.array_equal(default[column], swept[column]), (
            f"raising sleeping_dog_observability shifted the RNG stream: {column} changed, so "
            "the sweep is confounded with a different population"
        )
    assert not np.array_equal(default["is_sleeping_dog"], swept["is_sleeping_dog"]), (
        "raising sleeping_dog_observability changed nothing; the sweep measures nothing"
    )
    assert abs(float(swept["is_sleeping_dog"].mean()) - 0.08) < 0.02, (
        "the sweep must hold the marginal sleeping-dog rate and move only its predictability"
    )


def test_the_world_still_reproduces_its_published_base_rates(dgp, cfg: WorldConfig) -> None:
    """Every sourced marginal the simulator claims, checked in one place.

    Catches: a DGP edit that improves one headline by drifting the world off the published rates
    it is grounded in. ADR-0003 makes that failure fatal rather than cosmetic, and the grounding
    claim is what lets any number here be defended.
    """
    failing = [row for row in validate(dgp, cfg).as_rows(cfg) if not row[3]]
    assert not failing, "the world no longer matches its published base rates: " + "; ".join(
        f"{metric} realised {realised} vs target {target}"
        for metric, realised, target, _ in failing
    )


def test_logged_propensity_is_the_one_used_at_decision_time(scn) -> None:
    """Propensity is recorded as sampled, never recomputed.

    Catches: a downstream recomputation, which would reflect whatever model is current rather
    than the one that made the decision, and would silently invalidate every IPS/DR estimate
    built on the log. Asserted as exact equality -- `allclose` would tolerate a recomputation
    from a re-fitted but similar model, which is precisely the bug.
    """
    log = scn.log_exploring
    probs = scn.exploring.action_probabilities(scn.live).to_numpy()
    taken = probs[np.arange(len(log)), [ACTIONS.index(a) for a in log["action"]]]
    assert np.array_equal(log["propensity"].to_numpy(), taken), (
        "logged propensity is not bit-identical to the probability the policy actually used"
    )

    epsilon = scn.exploring.epsilon
    assert set(np.unique(scn.log_incumbent["propensity"])) == {1.0}, (
        "a deterministic policy has no overlap: every propensity it logs must be exactly 1.0"
    )
    explored = log.loc[log["would_block"] & (log["action"] == "ship_cod"), "propensity"]
    blocked = log.loc[log["would_block"] & (log["action"] == "block"), "propensity"]
    assert len(explored) > 0 and len(blocked) > 0, "no exploration in the log; test is vacuous"
    assert (explored == epsilon).all(), "an explored order's propensity must be exactly epsilon"
    assert (blocked == 1.0 - epsilon).all(), "a blocked order's propensity must be exactly 1-eps"


def test_the_live_decision_path_records_the_propensity_of_the_action_it_took(decisions) -> None:
    """The same rule on the product path, where the number is written once and never revisited.

    Catches: an exploration arm whose recorded propensity describes a different action than the
    one taken -- the honest ledger is uncomputable the moment that is true.
    """
    counts = {"explored": 0, "blocked": 0, "shipped": 0}
    for d in decisions:
        if d.explored:
            counts["explored"] += 1
            assert d.action == "ship_cod", "exploration must only turn block into ship"
            assert d.propensity == EPSILON_MIXED, f"{d.order_id}: explored but p={d.propensity}"
        elif d.action == "block":
            counts["blocked"] += 1
            assert d.propensity == 1.0 - EPSILON_MIXED, f"{d.order_id}: blocked, p={d.propensity}"
        else:
            counts["shipped"] += 1
            assert d.ev_ship >= 0.0, "shipped without exploring, so shipping must be profitable"
            assert d.propensity == 1.0, f"{d.order_id}: shipped deterministically, p={d.propensity}"
    assert all(counts.values()), f"not every decision regime occurred, so this is weak: {counts}"


# --- 3. gate and interval integrity ---------------------------------------------------------

#: A difference no reasonable reader calls noise, and its mirror image.
WIN = [1000.0, 1100.0, 900.0, 1050.0, 950.0]
LOSS = [-v for v in WIN]
#: Same rough magnitude per world, no consistent sign. This is what noise looks like.
TIE = [1000.0, -900.0, 200.0, -300.0, 50.0]

#: `mean/np.std(diff)` = 3.0 on this vector, so the retired statistic reads it as "3 sigma".
#: The paired t-test says t(1)=3.0, p=0.205 -- a tie. Any gate that still passes on it is
#: thresholding an effect size as though it were a significance level.
RETIRED_SIGMA_PASSES = [1.5, 3.0]


def _diff(values: list[float]) -> PairedDifference:
    return paired_difference_of(np.array(values, dtype=float))


def _comparison_gate(diff: PairedDifference) -> ComparisonResult:
    table = pd.DataFrame([{"arm": arm, "mean": 1.0, "sd": 0.1} for arm in COMPARE_ARMS])
    return ComparisonResult(
        margin_rate=0.10,
        table=table,
        ev_minus_bucket=diff.mean,
        ev_minus_bucket_sd=diff.sd,
        difference=diff,
        ev_block_rate=0.1,
        bucket_block_rate=0.1,
        bucket_switched_off=0,
        n_worlds=diff.n,
    )


def _uplift_gate(diff: PairedDifference) -> UpliftComparison:
    table = pd.DataFrame(
        [
            {
                "arm": arm,
                "contacted": 1.0,
                "spend": 1.0,
                "rtos_prevented": 1.0,
                "per_100": 1.0,
                "net_rupees": 1.0,
            }
            for arm in UPLIFT_ARMS
        ]
    )
    return UpliftComparison(
        budget_per_order=1.0,
        table=table,
        uplift_minus_propensity_per100=diff.mean,
        uplift_minus_propensity_net=diff.mean,
        difference=diff,
        net_difference=diff,
        n_worlds=diff.n,
    )


def _address_gate(diff: PairedDifference) -> AddressGateResult:
    table = pd.DataFrame([{"arm": arm, "auc_mean": 0.58} for arm in ADDRESS_ARMS])
    return AddressGateResult(
        margin_rate=0.10,
        n_worlds=diff.n,
        seeds=tuple(range(diff.n)),
        table=table,
        auc_vs_baseline={arm: diff for arm in ADDRESS_ARMS},
        value_vs_baseline={arm: diff for arm in ADDRESS_ARMS},
        scorer_source="heuristic",
        n_test_orders=100,
        n_train_orders=100,
    )


#: (name, constructor, the difference field `gate_passed` reads, the arm names of its verdict).
#: These are the real gate dataclasses with every required field supplied -- `gate_passed` runs
#: the shipped property, not a stand-in for it.
GATES = [
    ("F3 policy comparison", _comparison_gate, "difference", ("EV", "bucket")),
    ("P2 uplift comparison", _uplift_gate, "difference", None),
    ("ADR-0007 address gate", _address_gate, None, ("scorer", "no address features")),
]


@pytest.mark.parametrize(("gate_name", "make", "_field", "_arms"), GATES)
@pytest.mark.parametrize(("shape", "values"), [("win", WIN), ("loss", LOSS), ("tie", TIE)])
def test_a_gate_passes_exactly_when_its_interval_excludes_zero_on_the_favouring_side(
    gate_name, make, _field, _arms, shape, values
) -> None:
    """The integration property behind every verdict this project publishes.

    Catches defect 1's class: a gate reading a statistic that is not the one its threshold
    assumes. Whatever the arithmetic inside, "wins" must mean the confidence interval lies
    entirely on the favouring side of zero -- a significant *loss* is not a pass and a tie is
    not a pass. `eval/stats.py` is tested on its own in tests/test_stats.py; this asserts that
    the gate objects read it correctly.
    """
    diff = _diff(values)
    gate = make(diff)
    excludes_zero_favouring_a = diff.ci_low > 0.0
    assert gate.gate_passed is excludes_zero_favouring_a, (
        f"{gate_name} on a {shape}: gate_passed={gate.gate_passed} but the 95% CI is "
        f"[{diff.ci_low:+,.4g}, {diff.ci_high:+,.4g}] (p={diff.p_value:.4f})"
    )
    if shape == "win":
        assert gate.gate_passed, f"{gate_name} failed to pass an unambiguous win"
    else:
        assert not gate.gate_passed, f"{gate_name} passed on a {shape}"


@pytest.mark.parametrize(("gate_name", "make", "_field", "arms"), [g for g in GATES if g[3]])
@pytest.mark.parametrize(("shape", "values"), [("win", WIN), ("loss", LOSS), ("tie", TIE)])
def test_a_gate_verdict_names_a_winner_only_when_the_interval_excludes_zero(
    gate_name, make, _field, arms, shape, values
) -> None:
    """The prose a reader actually sees must agree with the interval behind it.

    Catches: a verdict string that keeps saying "wins" after the statistic under it was
    corrected -- which is how a mislabelled number survives a fix to the arithmetic.
    """
    diff = _diff(values)
    verdict = make(diff).verdict
    winner_a, winner_b = arms
    if shape == "tie":
        assert "wins" not in verdict, f"{gate_name}: a CI spanning zero read as {verdict!r}"
        assert "tie" in verdict
    else:
        expected = winner_a if shape == "win" else winner_b
        assert verdict.startswith(f"{expected} wins"), (
            f"{gate_name}: CI [{diff.ci_low:+,.4g}, {diff.ci_high:+,.4g}] should name "
            f"{expected!r}, verdict reads {verdict!r}"
        )


@pytest.mark.parametrize(("gate_name", "make", "_field", "_arms"), GATES)
def test_a_gate_does_not_pass_on_the_retired_sigma_statistic(
    gate_name, make, _field, _arms
) -> None:
    """The exact regression for defect 1, in numbers.

    On [1.5, 3.0] the retired gate statistic `mean/np.std(diff)` is 3.0 and every gate thresholded
    it at 2.0, so all four read "3 sigma -- wins". The paired t-test says t(1)=3.0, p=0.205: a
    tie. This is the case that separates the two readings, and no gate may pass it.
    """
    diff = _diff(RETIRED_SIGMA_PASSES)
    retired = float(np.mean(RETIRED_SIGMA_PASSES) / np.std(RETIRED_SIGMA_PASSES))
    assert retired > 2.0, "the fixture no longer reproduces the old passing statistic"
    assert diff.p_value > 0.05, "the fixture no longer reproduces a genuine tie"
    assert not make(diff).gate_passed, (
        f"{gate_name} passed on p={diff.p_value:.3f}; it is still reading an effect size "
        f"({retired:.2f}) as a significance level"
    )


@pytest.mark.parametrize(("gate_name", "make", "_field", "_arms"), GATES)
def test_no_gate_result_still_exposes_a_statistic_called_sigma(
    gate_name, make, _field, _arms
) -> None:
    """`sigma` was the ambiguous name that let an effect size be read as a significance level.

    Catches: the name coming back on a gate result or on `PairedDifference`, where a reader would
    again hear "2 sigma" and understand p=0.05 when it means p=0.116 at n=5.
    """
    gate = make(_diff(WIN))
    assert not hasattr(gate, "sigma"), f"{gate_name} exposes a `sigma` attribute again"
    assert "sigma" not in {f.name for f in fields(gate)}
    assert not hasattr(PairedDifference, "sigma"), "PairedDifference re-exposes `sigma`"
