"""The ADR-0007 address gate: its contract, its split, and the exclusion it prices.

ADR-0007 published an AUC table and a "+Rs 508" decision-value figure that **no code computed** --
`cli.py address` printed both as string literals. `eval/address_gate.py` is the missing leaf. These
tests exist so the leaf cannot rot back into a literal: they pin the gate's decision rule, prove the
held-out split is a genuine partition, prove the run is a pure function of its seeds, and prove --
by inspecting the design matrix a fitted model actually received -- that no `address_*` column can
reach the shipped feature set (ADR-0007 Decision 1).

Deliberately small worlds. The gate's *numbers* are a reporting job for
`uv run python -c "from netlift.eval.address_gate import run_address_gate; ..."` at full scale; what
is testable in CI is the machinery that produces them. Nothing here asserts a headline figure, so no
test can be "fixed" by nudging a DGP parameter.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import netlift.eval.address_gate as gate_module
import netlift.models.risk as risk_module
from netlift.eval.address_gate import (
    ARMS,
    BASELINE_ARM,
    FEATURE_SETS,
    HUMAN_LABELS,
    ORACLE_ARM,
    SCORER_ARM,
    _attach_scorer_features,
    _one_world,
    _scorer_source,
    run_address_gate,
)
from netlift.eval.stats import paired_difference_of
from netlift.llm.address import (
    ADDRESS_FEATURES,
    LLMAddressScorer,
    _cache_key,
    score_addresses,
)
from netlift.models.risk import (
    ADDRESS_ORACLE_COLUMNS,
    FEATURES,
    FEATURES_WITH_ADDRESS_ORACLE,
    RiskModel,
)

#: Small enough to run in CI, large enough that a split and an AUC mean something. Calibration of
#: the world dominates the runtime here, not `n_live`, so shrinking these further buys almost
#: nothing.
N_LIVE = 6_000
N_HISTORY = 4_000
SEEDS = (11, 22)
SEED = SEEDS[0]
MARGIN = 0.10
EPSILON = 0.10

#: `use_llm=False` throughout: a test must not depend on an API key being present, and ADR-0007
#: records that the LLM path has never been executed anyway.
NO_LLM = False


# --- fixtures ---------------------------------------------------------------------------------


@pytest.fixture(scope="session")
def gate():
    """One real gate run, two worlds. Every contract assertion below reads this."""
    return run_address_gate(
        margin_rate=MARGIN,
        seeds=SEEDS,
        n_live=N_LIVE,
        n_history=N_HISTORY,
        epsilon=EPSILON,
        use_llm=NO_LLM,
    )


@dataclass
class Trace:
    """What one world actually did, recorded from inside `_one_world`."""

    metrics: dict[str, dict[str, float]]
    source: str
    live_ids: set[int]
    fitted_on: list[set[int]]
    auc_scored_on: list[set[int]]
    value_scored_on: list[set[int]]
    train_log: pd.DataFrame
    test_log: pd.DataFrame


@pytest.fixture(scope="session")
def traced() -> Trace:
    """Run one world with recording stand-ins so the split can be inspected, not assumed.

    The stand-ins only observe: each delegates to the real implementation and returns its result
    unchanged. That is what lets `test_one_world_is_a_pure_function_of_its_seed` compare this run
    against an untraced one.
    """
    live_ids: set[int] = set()
    fitted_on: list[set[int]] = []
    auc_scored_on: list[set[int]] = []
    value_scored_on: list[set[int]] = []
    frames: dict[str, pd.DataFrame] = {}

    real_build_scenario = gate_module.build_scenario
    real_log_decisions = gate_module.log_decisions

    class RecordingRiskModel(gate_module.RiskModel):
        def fit(self, log, sample_weight=None):
            fitted_on.append(set(log["order_id"]))
            frames.setdefault("train_log", log)
            return super().fit(log, sample_weight)

        def auc(self, log):
            auc_scored_on.append(set(log["order_id"]))
            frames.setdefault("test_log", log)
            return super().auc(log)

    def spy_build_scenario(*args, **kwargs):
        scenario = real_build_scenario(*args, **kwargs)
        live_ids.update(int(i) for i in scenario.live["order_id"])
        return scenario

    def spy_log_decisions(policy, df, cfg, rng):
        value_scored_on.append(set(df["order_id"]))
        return real_log_decisions(policy, df, cfg, rng)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(gate_module, "build_scenario", spy_build_scenario)
        mp.setattr(gate_module, "log_decisions", spy_log_decisions)
        mp.setattr(gate_module, "RiskModel", RecordingRiskModel)
        metrics, source, _, _ = _one_world(SEED, MARGIN, N_LIVE, N_HISTORY, EPSILON, NO_LLM)

    return Trace(
        metrics=metrics,
        source=source,
        live_ids=live_ids,
        fitted_on=fitted_on,
        auc_scored_on=auc_scored_on,
        value_scored_on=value_scored_on,
        train_log=frames["train_log"],
        test_log=frames["test_log"],
    )


@pytest.fixture(scope="session")
def untraced_world():
    """The same world, same seed, with nothing patched."""
    return _one_world(SEED, MARGIN, N_LIVE, N_HISTORY, EPSILON, NO_LLM)


@pytest.fixture
def design_matrices(monkeypatch):
    """Capture every design matrix a `RiskModel` actually builds, at runtime.

    Deliberately not an assertion about `FEATURES` as imported: the question is what the fitted
    estimator was handed, and a constant can be right while the plumbing around it is wrong.
    """
    seen: list[pd.DataFrame] = []
    real = risk_module.design_matrix

    def spy(df, columns):
        matrix = real(df, columns)
        seen.append(matrix)
        return matrix

    monkeypatch.setattr(risk_module, "design_matrix", spy)
    return seen


def _diff(values: list[float]):
    return paired_difference_of(np.array(values, dtype=float))


#: A difference no reasonable reader calls noise, and its mirror image.
WIN = [1000.0, 1100.0, 900.0, 1050.0, 950.0]
LOSS = [-v for v in WIN]
#: Same rough magnitude per world, no consistent sign. This is what "noise" looks like.
TIE = [1000.0, -900.0, 200.0, -300.0, 50.0]


def _with_value_difference(gate, values: list[float]):
    return dataclasses.replace(
        gate, value_vs_baseline={**gate.value_vs_baseline, SCORER_ARM: _diff(values)}
    )


# --- ADR-0007 Decision 1: no address column may reach the shipped model ------------------------


def test_no_address_column_reaches_the_default_models_design_matrix(traced, design_matrices):
    """The exclusion, checked on the matrix the estimator was actually given.

    Both halves matter. The frame going in must *carry* address columns, or the test passes for
    the wrong reason; the matrix coming out must not.
    """
    log = traced.train_log
    present = [c for c in log.columns if c.startswith("address_")]
    assert present, "vacuous test: the source log must carry address columns to exclude"

    model = RiskModel().fit(log)
    model.score(log.loc[log["action"] == "ship_cod"].head(64))

    assert len(design_matrices) >= 2, "expected a matrix from fit and one from score"
    for matrix in design_matrices:
        leaked = [c for c in matrix.columns if c.startswith(("address_", "addr_"))]
        assert not leaked, f"address columns reached the design matrix: {leaked}"
        assert tuple(matrix.columns) == FEATURES

    # ...and the fitted estimator agrees about what it was trained on.
    assert tuple(model.model.feature_names_in_) == FEATURES


def test_the_exclusion_check_can_actually_fail(traced, design_matrices):
    """Non-vacuity guard for the test above: the oracle arm *does* put them in the matrix.

    Without this, a bug that silently emptied the design matrix would look like a clean pass.
    """
    RiskModel(features=FEATURE_SETS[ORACLE_ARM]).fit(traced.train_log)
    assert design_matrices
    columns = set(design_matrices[-1].columns)
    assert set(ADDRESS_ORACLE_COLUMNS) <= columns
    assert set(FEATURES) <= columns


def test_shipped_feature_set_names_no_address_column() -> None:
    assert not [c for c in FEATURES if c.startswith(("address_", "addr_"))]
    assert len(FEATURES) == 7
    assert RiskModel().features == FEATURES, "the default model must be the shipped feature set"


# --- the arms ----------------------------------------------------------------------------------


def test_baseline_arm_is_literally_the_shipped_feature_set() -> None:
    """The honest baseline is not a construction built for this gate."""
    assert ARMS[0] == BASELINE_ARM
    assert FEATURE_SETS[BASELINE_ARM] == FEATURES


def test_every_arm_is_the_baseline_plus_address_information_only() -> None:
    for arm in ARMS:
        columns = FEATURE_SETS[arm]
        assert columns[: len(FEATURES)] == FEATURES, f"{arm} must extend, never replace, FEATURES"
        extra = columns[len(FEATURES) :]
        assert all(c.startswith(("address_", "addr_")) for c in extra), extra
        assert len(set(columns)) == len(columns), f"{arm} repeats a column"
    assert FEATURE_SETS[SCORER_ARM][len(FEATURES) :] == ADDRESS_FEATURES
    assert set(FEATURE_SETS[ORACLE_ARM]) == set(FEATURES_WITH_ADDRESS_ORACLE)
    assert set(ARMS) == set(FEATURE_SETS) == set(HUMAN_LABELS)


def test_the_oracle_arm_is_exactly_the_pre_adr_0007_feature_set() -> None:
    """`oracle_flags` minus `none` is the blast radius of Decision 1, so it has to be that set."""
    assert set(FEATURE_SETS[ORACLE_ARM]) - set(FEATURES) == set(ADDRESS_ORACLE_COLUMNS)


# --- the held-out split -------------------------------------------------------------------------


def test_train_and_test_are_a_genuine_partition_of_the_population(traced) -> None:
    """Disjoint, and between them everything. Neither half may be empty."""
    train = traced.fitted_on[0]
    test = traced.auc_scored_on[0]
    assert train and test
    assert train.isdisjoint(test), f"{len(train & test)} orders are in both halves"
    assert train | test == traced.live_ids
    assert 0.4 < len(train) / len(traced.live_ids) < 0.6


def test_every_arm_is_fitted_and_scored_on_the_same_split(traced) -> None:
    """The comparison is paired within a world. A per-arm split would make it meaningless."""
    assert len(traced.fitted_on) == len(ARMS)
    assert len(traced.auc_scored_on) == len(ARMS)
    assert all(s == traced.fitted_on[0] for s in traced.fitted_on)
    assert all(s == traced.auc_scored_on[0] for s in traced.auc_scored_on)


def test_decision_value_is_earned_only_on_held_out_orders(traced) -> None:
    """The rupee half is scored on the same held-out orders the AUC half is."""
    assert len(traced.value_scored_on) == len(ARMS)
    train = traced.fitted_on[0]
    for scored in traced.value_scored_on:
        assert scored.isdisjoint(train)
        assert scored == traced.auc_scored_on[0]


def test_held_out_auc_is_computed_on_orders_that_shipped(traced) -> None:
    """Blocked orders have no observed outcome; an AUC over them would be invented data."""
    shipped = traced.test_log.loc[traced.test_log["action"] == "ship_cod"]
    assert len(shipped) > 500
    assert set(shipped["y_rto"]) == {0, 1}, "both classes needed for an AUC to mean anything"


# --- determinism --------------------------------------------------------------------------------


def test_one_world_is_a_pure_function_of_its_seed(traced, untraced_world) -> None:
    """Two independent invocations at the same seed, one of them through recording stand-ins."""
    metrics, source, _, _ = untraced_world
    assert metrics == traced.metrics
    assert source == traced.source


def test_refitting_an_arm_reproduces_its_held_out_auc(traced) -> None:
    """`RiskModel` pins `random_state`, so the boosting itself must not wander."""
    first = RiskModel(features=FEATURE_SETS[SCORER_ARM]).fit(traced.train_log)
    second = RiskModel(features=FEATURE_SETS[SCORER_ARM]).fit(traced.train_log)
    assert first.auc(traced.test_log) == second.auc(traced.test_log)


def test_worlds_are_independent_of_each_other(gate) -> None:
    """A paired test over worlds that agreed exactly would be a seeding bug, not a result.

    `paired_difference_of` raises on zero variance, so reaching this assertion already proves it;
    the explicit check is here so the reason is on the record.
    """
    for arm in ARMS[1:]:
        differences = gate.value_vs_baseline[arm].differences
        assert len(set(differences)) == len(differences)


# --- the gate's decision rule -------------------------------------------------------------------


def test_gate_passes_only_on_a_significant_win_in_rupees(gate) -> None:
    """"Measurably improve" means significant *and* in the scorer's favour."""
    assert _with_value_difference(gate, WIN).gate_passed
    assert not _with_value_difference(gate, TIE).gate_passed, "a tie is not a pass"
    assert not _with_value_difference(gate, LOSS).gate_passed, "a loss is not a pass"


def test_a_significant_loss_names_the_baseline_as_the_winner(gate) -> None:
    lost = _with_value_difference(gate, LOSS)
    assert "no address features wins" in lost.verdict
    assert "tie" in _with_value_difference(gate, TIE).verdict


def test_the_rupee_gate_and_the_auc_gate_are_reported_separately(gate) -> None:
    """ADR-0002's unit of merit is rupees. The AUC reading is on the record, not in charge."""
    doctored = dataclasses.replace(
        _with_value_difference(gate, TIE),
        auc_vs_baseline={**gate.auc_vs_baseline, SCORER_ARM: _diff(WIN)},
    )
    assert doctored.auc_gate_passed
    assert not doctored.gate_passed


def test_the_gate_reads_the_scorer_arm_not_some_other_arm(gate) -> None:
    assert gate.auc_difference is gate.auc_vs_baseline[SCORER_ARM]
    assert gate.value_difference is gate.value_vs_baseline[SCORER_ARM]
    assert BASELINE_ARM not in gate.auc_vs_baseline, "the baseline is not compared with itself"


def test_summary_states_the_verdict_and_carries_the_test_behind_it(gate) -> None:
    text = gate.summary()
    assert ("PASSED" if gate.gate_passed else "FAILED") in text
    assert f"n={gate.n_worlds}" in text
    assert "p=" in text


def test_a_single_world_is_not_a_result() -> None:
    """Raises before any world is built, so this costs nothing."""
    with pytest.raises(ValueError, match="at least 2 worlds"):
        run_address_gate(seeds=(SEED,), n_live=200, n_history=200, use_llm=NO_LLM)


# --- the table, and the blast radius it prices --------------------------------------------------


def test_table_is_one_row_per_arm_in_evaluation_order(gate) -> None:
    assert tuple(gate.table["arm"]) == ARMS
    assert gate.n_worlds == len(SEEDS)
    assert gate.seeds == SEEDS
    row = gate.table.set_index("arm")
    assert row.loc[BASELINE_ARM, "auc_vs_baseline"] == 0.0
    assert row.loc[BASELINE_ARM, "net_rupees_vs_baseline"] == 0.0


def test_table_deltas_agree_with_the_paired_tests(gate) -> None:
    """The mean of the per-world differences is the difference of the per-world means."""
    row = gate.table.set_index("arm")
    for arm in ARMS[1:]:
        assert row.loc[arm, "auc_vs_baseline"] == pytest.approx(gate.auc_vs_baseline[arm].mean)
        assert row.loc[arm, "net_rupees_vs_baseline"] == pytest.approx(
            gate.value_vs_baseline[arm].mean
        )
        assert gate.auc_vs_baseline[arm].mean == pytest.approx(
            row.loc[arm, "auc_mean"] - row.loc[BASELINE_ARM, "auc_mean"]
        )
        assert gate.value_vs_baseline[arm].mean == pytest.approx(
            row.loc[arm, "net_rupees_mean"] - row.loc[BASELINE_ARM, "net_rupees_mean"]
        )
        assert gate.auc_vs_baseline[arm].n == len(SEEDS)


def test_blast_radius_is_the_oracle_arm_signed_as_the_cost_of_the_fix(gate) -> None:
    """Positive mean = what honouring ADR-0007 Decision 1 gives up."""
    assert gate.blast_radius_auc is gate.auc_vs_baseline[ORACLE_ARM]
    assert gate.blast_radius_value is gate.value_vs_baseline[ORACLE_ARM]
    row = gate.table.set_index("arm")
    assert gate.blast_radius_auc.mean == pytest.approx(
        row.loc[ORACLE_ARM, "auc_mean"] - row.loc[BASELINE_ARM, "auc_mean"]
    )


def test_regex_beats_scorer_compares_the_two_arms_it_names(gate) -> None:
    table = gate.table.copy()
    is_regex = table["arm"] == "defect_count"
    table.loc[is_regex, "auc_mean"] = 1.0
    assert dataclasses.replace(gate, table=table).regex_beats_scorer
    table.loc[is_regex, "auc_mean"] = 0.0
    assert not dataclasses.replace(gate, table=table).regex_beats_scorer


def test_every_arm_produces_a_usable_held_out_auc(gate) -> None:
    """Wide band on purpose: these worlds are small so the suite stays fast.

    What it rules out is a broken arm (AUC at chance or below) and leakage (AUC near 1). The
    headline numbers come from a full-scale run, not from here.
    """
    assert (gate.table["auc_mean"] > 0.45).all()
    assert (gate.table["auc_mean"] < 0.75).all()
    assert gate.n_test_orders > 0
    assert gate.n_train_orders > 0


# --- the scorer join ----------------------------------------------------------------------------


def test_scorer_features_are_joined_by_order_id_not_row_order() -> None:
    """Row order differs between the log and the population; the join must not care."""
    features = pd.DataFrame(
        {column: [0.0, 1.0, 2.0] for column in ADDRESS_FEATURES}, index=[7, 8, 9]
    )
    frame = pd.DataFrame({"order_id": [9, 7, 8]})
    out = _attach_scorer_features(frame, features)
    assert list(out["addr_deliverability"]) == [2.0, 0.0, 1.0]
    assert not out[list(ADDRESS_FEATURES)].isna().to_numpy().any()
    assert "addr_deliverability" not in frame.columns, "must not mutate the caller's frame"


def test_the_same_order_gets_the_same_features_in_every_frame(traced) -> None:
    """A scorer that disagreed with itself between fit and score is a phantom AUC gain."""
    train, test = traced.train_log, traced.test_log
    assert set(ADDRESS_FEATURES) <= set(train.columns)
    assert set(ADDRESS_FEATURES) <= set(test.columns)
    for frame in (train, test):
        assert not frame[list(ADDRESS_FEATURES)].isna().to_numpy().any(), "unjoined orders"
    combined = pd.concat([train, test])[["order_id", *ADDRESS_FEATURES]]
    assert len(combined.drop_duplicates()) == combined["order_id"].nunique()


# --- provenance of the numbers ------------------------------------------------------------------


def test_scorer_source_reports_what_produced_the_features(gate) -> None:
    assert _scorer_source(SimpleNamespace(fallbacks=10), 10) == "heuristic"
    assert _scorer_source(SimpleNamespace(fallbacks=0), 10) == "llm"
    assert _scorer_source(SimpleNamespace(fallbacks=4), 10) == "mixed"
    assert gate.scorer_source in {"llm", "heuristic", "mixed"}


def test_without_a_key_or_a_cache_the_heuristic_is_the_measured_path(tmp_path) -> None:
    """ADR-0007's Consequences: every published number came from the deterministic fallback."""
    engine = LLMAddressScorer(cache_path=tmp_path / "absent.json", enabled=False)
    texts = ["Flat 3, Nehru Road, Pune 411001", "near the big temple"]
    score_addresses(texts, use_llm=False, scorer=engine)
    assert engine.fallbacks == len(texts)
    assert _scorer_source(engine, len(texts)) == "heuristic"


def test_a_cached_llm_assessment_is_never_labelled_heuristic(tmp_path) -> None:
    """`assess` consults its cache *before* it checks `enabled`.

    So a cache left by an earlier keyed run is served with no key present and with `use_llm=False`.
    Reporting that as `heuristic` would put Claude's numbers on the record under the fallback's
    name -- the exact provenance claim ADR-0007 makes in writing.
    """
    text = "Flat 3, Nehru Road, Pune 411001"
    engine = LLMAddressScorer(cache_path=tmp_path / "cache.json", enabled=False)
    engine.cache[_cache_key(text)] = {
        "deliverability": 0.91,
        "defects": [],
        "has_house_number": True,
        "has_street": True,
        "landmark_only": False,
    }
    scored = score_addresses([text], use_llm=False, scorer=engine)
    assert scored["addr_deliverability"].iloc[0] == pytest.approx(0.91)
    assert engine.fallbacks == 0
    assert _scorer_source(engine, 1) == "llm"
