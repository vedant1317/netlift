"""Tests for the retraining feedback loop.

These pin two findings that point in opposite directions, and both matter:
the model does NOT meaningfully degrade (correcting our own Day-1 claim), while an operator
tuning against the reported metric destroys value without bound.
"""

from __future__ import annotations

import pytest

from netlift.sim.generations import FeedbackLoop, Operator


@pytest.fixture(scope="module")
def dashboard_run():
    return FeedbackLoop(
        epsilon=0.10,
        generations=8,
        n_per_generation=20_000,
        operator=Operator(guided_by="dashboard"),
    ).run()


@pytest.fixture(scope="module")
def ledger_run():
    return FeedbackLoop(
        epsilon=0.10,
        generations=8,
        n_per_generation=20_000,
        operator=Operator(guided_by="ledger"),
    ).run()


@pytest.fixture(scope="module")
def fixed_run():
    return FeedbackLoop(
        epsilon=0.0, generations=8, n_per_generation=20_000, operator=Operator()
    ).run()


# --- correcting our own claim ---------------------------------------------------------------


def test_the_model_does_not_meaningfully_degrade(fixed_run) -> None:
    """problem-statement.md §4.1(b) claimed the model compounds its own bias. It does not.

    Selection only truncates the feature space to the extent the model can separate it, and at
    AUC ~0.59 the blocked set is a noisy slice rather than a clean region. The claim has been
    corrected in the problem statement; this test stops it drifting back.
    """
    first, last = fixed_run.iloc[0], fixed_run.iloc[-1]
    assert abs(last["false_positive_rate"] - first["false_positive_rate"]) < 0.05
    assert abs(last["auc_all"] - first["auc_all"]) < 0.05


def test_a_fixed_operator_holds_the_block_rate(fixed_run) -> None:
    """The control condition: without an operator, nothing moves."""
    # measured as the realised fraction, so quantile ties move it by <1%
    assert fixed_run["block_rate"].std() < 0.005


# --- the loop that does destroy value -------------------------------------------------------


def test_the_dashboard_metric_ratchets_the_block_rate_up(dashboard_run) -> None:
    """It is monotone in the blocked set, so it approves of every increase. Forever."""
    rates = dashboard_run["block_rate"].to_numpy()
    assert rates[-1] > rates[0] + 0.20
    # the realised fraction wobbles by <1% on quantile ties; the dial itself never turns back
    assert all(b >= a - 0.01 for a, b in zip(rates[:-1], rates[1:], strict=True)), "never reverses"


def test_reported_savings_rise_while_true_value_falls(dashboard_run) -> None:
    """The whole point, in one assertion."""
    first, last = dashboard_run.iloc[0], dashboard_run.iloc[-1]
    assert last["dashboard_rupees"] > first["dashboard_rupees"] * 2
    assert last["true_net_rupees"] < first["true_net_rupees"]


def test_the_honest_operator_drives_the_block_rate_down(ledger_run) -> None:
    """Net is negative at every block rate in this configuration, so the optimum is the floor.

    The honest operator finds it from a logged exploration arm with no access to ground truth.
    Runs at 20,000 orders per generation deliberately: below that, generation-to-generation
    sampling noise is larger than the effect being chased and the operator oscillates around 22%
    instead of converging. That threshold is a documented finding, not a tuning knob --
    see feedback-loop.md section 4.
    """
    assert ledger_run["block_rate"].tail(4).mean() < ledger_run["block_rate"].iloc[0]


def test_the_honest_operator_ends_far_better_off(dashboard_run, ledger_run) -> None:
    dashboard_final = dashboard_run["true_net_rupees"].tail(3).mean()
    ledger_final = ledger_run["true_net_rupees"].tail(3).mean()
    assert ledger_final > dashboard_final
    assert ledger_final - dashboard_final > 50_000


def test_the_honest_operator_looks_like_failure_on_the_wrong_metric(
    dashboard_run, ledger_run
) -> None:
    """The detail that matters most.

    Following the reported number and following the truth are anti-correlated. The honest
    operator's reported savings fall while its true position improves, so a merchant judging by
    the industry-standard metric would read the honest approach as a catastrophe.
    """
    ledger_reported_change = (
        ledger_run["dashboard_rupees"].iloc[-1] / ledger_run["dashboard_rupees"].iloc[0]
    )
    dashboard_reported_change = (
        dashboard_run["dashboard_rupees"].iloc[-1] / dashboard_run["dashboard_rupees"].iloc[0]
    )
    assert ledger_reported_change < dashboard_reported_change
    # ...while actually ending up better off
    assert (
        ledger_run["true_net_rupees"].tail(3).mean()
        > dashboard_run["true_net_rupees"].tail(3).mean()
    )


# --- mechanics ------------------------------------------------------------------------------


def test_only_shipped_orders_become_training_data() -> None:
    """The entire mechanism. Blocked orders have no outcome, so they cannot be learned from."""
    loop = FeedbackLoop(epsilon=0.0, generations=3, n_per_generation=10_000, block_rate=0.30)
    frame = loop.run()
    growth = frame["n_training_rows"].diff().dropna()
    # each generation adds only the ~70% that shipped, never the full population
    assert (growth < 10_000).all()
    assert (growth > 5_000).all()


def test_exploration_adds_labels_from_the_blocked_region() -> None:
    without = FeedbackLoop(epsilon=0.0, generations=3, n_per_generation=10_000).run()
    with_arm = FeedbackLoop(epsilon=0.20, generations=3, n_per_generation=10_000).run()
    assert without["explored_rows_added"].sum() == 0
    assert with_arm["explored_rows_added"].sum() > 0
    assert with_arm["n_training_rows"].iloc[-1] > without["n_training_rows"].iloc[-1]


def test_operator_hill_climbs_relative_to_its_last_move() -> None:
    """Regression for 2026-09-05.

    Direction must be relative to the move just made. Setting it from the sign of the improvement
    alone makes the operator run away in whichever direction it starts, regardless of the metric.
    """
    operator = Operator(guided_by="ledger", step=0.10, decay=0.5)
    assert operator.adjust(0.20, last=2.0, previous=1.0) == pytest.approx(0.30)  # first: try up
    assert operator.adjust(0.30, last=3.0, previous=2.0) == pytest.approx(0.40)  # helped: continue
    # hurt: reverse AND halve the step
    assert operator.adjust(0.40, last=1.0, previous=3.0) == pytest.approx(0.35)


def test_run_is_deterministic() -> None:
    a = FeedbackLoop(epsilon=0.1, generations=3, n_per_generation=8_000, seed=42).run()
    b = FeedbackLoop(epsilon=0.1, generations=3, n_per_generation=8_000, seed=42).run()
    assert a["true_net_rupees"].tolist() == b["true_net_rupees"].tolist()
