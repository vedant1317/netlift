"""Tests for uplift modelling and budget-constrained assignment.

The gate these enforce FAILED (ADR-0008). `test_uplift_gate_result_is_recorded_honestly` asserts
the failure, so a future change that makes uplift win must supersede the ADR rather than quietly
flip a claim in the pitch.
"""

from __future__ import annotations

import numpy as np
import pytest

from netlift.decide.economics import MerchantEconomics
from netlift.eval.uplift_compare import compare_uplift
from netlift.scenario import build_scenario
from netlift.uplift.assign import (
    assign_under_budget,
    contact_cost,
    propensity_baseline,
    treatment_value,
)
from netlift.uplift.tlearner import (
    CONTROL_ARM,
    TREATMENT_ARMS,
    NotRandomised,
    TLearner,
    oracle_uplift,
)


@pytest.fixture(scope="session")
def scn():
    return build_scenario(n_history=10_000, n_live=40_000)


@pytest.fixture(scope="session")
def learner(scn):
    return TLearner().fit(scn.log_pilot)


@pytest.fixture(scope="session")
def gate():
    return compare_uplift(budget_per_order=1.0, seeds=(11, 22, 33), n_live=25_000)


# --- randomisation is a precondition -------------------------------------------------------


def test_uplift_requires_randomised_assignment(scn) -> None:
    """A policy that chose its own treatments gives a confounded effect. Fail, do not guess."""
    with pytest.raises(NotRandomised):
        TLearner().fit(scn.log_ship_all)
    with pytest.raises(NotRandomised):
        TLearner().fit(scn.log_incumbent)


def test_pilot_assigns_every_arm_uniformly(scn) -> None:
    shares = scn.log_pilot["action"].value_counts(normalize=True)
    assert set(shares.index) == {CONTROL_ARM, *TREATMENT_ARMS}
    assert shares.min() > 0.18 and shares.max() < 0.22
    assert np.allclose(scn.log_pilot["propensity"], 0.2)


# --- the learner ---------------------------------------------------------------------------


def test_learner_recovers_average_treatment_effects(learner, scn) -> None:
    predicted = learner.predict_uplift(scn.live)
    truth = oracle_uplift(scn.live)
    for arm in learner.arms:
        assert abs(predicted[arm].mean() - truth[arm].mean()) < 0.02


def test_more_expensive_channels_are_more_effective(learner, scn) -> None:
    """If the cheapest channel were also the best, budget allocation would be trivial."""
    predicted = learner.predict_uplift(scn.live).mean()
    assert predicted["ivr"] > predicted["sms"] > predicted["whatsapp"]


def test_learner_cannot_see_sleeping_dogs(learner, scn) -> None:
    """The reason P2 failed its gate, asserted so the diagnosis cannot rot.

    `is_sleeping_dog` is drawn independently of every observable, so the segment is
    unidentifiable by construction -- the learner predicts positive uplift for orders whose true
    effect is strongly negative. See ADR-0008.
    """
    dogs = scn.live["is_sleeping_dog"].to_numpy()
    predicted = learner.predict_uplift(scn.live)["ivr"].to_numpy()
    truth = oracle_uplift(scn.live)["ivr"].to_numpy()
    assert truth[dogs].mean() < -0.10 < 0.0 < truth[~dogs].mean()
    assert abs(predicted[dogs].mean() - predicted[~dogs].mean()) < 0.02


# --- the value model -----------------------------------------------------------------------


def test_treatment_value_scales_with_what_is_at_stake(scn) -> None:
    """The same uplift is worth far more on an expensive order."""
    econ = MerchantEconomics(margin_rate=0.10)
    uplift = np.full(len(scn.live), 0.05)
    value = treatment_value(uplift, scn.live, econ, "whatsapp")
    cheap = scn.live["order_value"] < scn.live["order_value"].quantile(0.1)
    dear = scn.live["order_value"] > scn.live["order_value"].quantile(0.9)
    assert value[dear].mean() > value[cheap].mean() * 2


def test_negative_uplift_orders_are_never_contacted(scn) -> None:
    """A sleeping dog costs money twice: the contact, and the RTO it causes."""
    econ = MerchantEconomics(margin_rate=0.10)
    # Negating the oracle would flip the sleeping dogs POSITIVE and get them contacted -- the
    # frame must be uniformly harmful, not merely sign-flipped.
    harmful = oracle_uplift(scn.live).abs() * -1.0
    assignment = assign_under_budget(harmful, scn.live, econ, budget=1e9)
    assert assignment.contacted.sum() == 0
    assert assignment.total_spend == 0.0


def test_assignment_respects_the_budget(scn) -> None:
    econ = MerchantEconomics(margin_rate=0.10)
    uplift = oracle_uplift(scn.live)
    for budget in (500.0, 5_000.0, 50_000.0):
        assignment = assign_under_budget(uplift, scn.live, econ, budget)
        assert assignment.total_spend <= budget + 1e-6


def test_assignment_ranks_order_channel_pairs_not_best_per_order(scn) -> None:
    """Regression for 2026-09-01.

    Choosing each order's single highest-value channel and ranking afterwards spends the budget on
    expensive channels: an IVR call can be an order's best action and still be the wrong purchase,
    because eight WhatsApp messages elsewhere beat it for the same money.
    """
    econ = MerchantEconomics(margin_rate=0.10)
    small = scn.live.head(3_000)
    assignment = assign_under_budget(oracle_uplift(small), small, econ, budget=1_000.0)
    chosen = {a for a in np.unique(assignment.action) if a}
    assert "whatsapp" in chosen, "a tight budget must favour the cheapest effective channel"


def test_propensity_baseline_contacts_the_riskiest(scn) -> None:
    econ = MerchantEconomics(margin_rate=0.10)
    scores = np.linspace(0, 1, len(scn.live))
    assignment = propensity_baseline(scores, scn.live, econ, budget=1_000.0, action="whatsapp")
    contacted = scores[assignment.contacted]
    assert contacted.min() > scores[~assignment.contacted].max() - 1e-9


def test_prepaid_offer_costs_the_discount_not_a_contact_fee(scn) -> None:
    econ = MerchantEconomics(margin_rate=0.10)
    cost = contact_cost(scn.live, econ, "prepaid_offer")
    assert np.allclose(cost, scn.live["order_value"].to_numpy() * 0.10)


# --- the gate ------------------------------------------------------------------------------


def test_uplift_gate_result_is_recorded_honestly(gate) -> None:
    """ADR-0008. Uplift lost to propensity targeting with a well-chosen channel.

    If this ever starts passing, the ADR must be superseded -- not the claim quietly flipped.
    """
    assert not gate.gate_passed
    assert gate.uplift_minus_propensity_per100 < 0


def test_the_structure_is_real_even_though_our_model_misses_it(gate) -> None:
    """The oracle beats the baseline, so uplift is worth money -- we just cannot reach it."""
    assert gate.oracle_beats_propensity
    m = gate.table.set_index("arm")["net_rupees"]
    assert m["oracle_uplift"] > m["netlift_uplift"]


def test_channel_choice_beats_targeting(gate) -> None:
    """The most actionable finding here, and it needs no model at all.

    Switching IVR -> WhatsApp at the same budget roughly triples what propensity targeting
    achieves.
    """
    m = gate.table.set_index("arm")["net_rupees"]
    assert m["propensity_best_channel"] > m["propensity_ivr"] * 2
