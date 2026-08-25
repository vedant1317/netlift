"""The paired test that decides every gate. If this is wrong, every gate is wrong."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import stats as st

from netlift.eval.stats import paired_difference, paired_difference_of

WORLDS = np.array([220_000.0, 190_000.0, 240_000.0, 205_000.0, 222_000.0])


def test_matches_scipy_ttest_rel():
    a = np.array([10.0, 12.0, 9.5, 11.0, 13.0])
    b = np.array([8.0, 9.0, 9.0, 8.5, 10.0])
    got = paired_difference(a, b)
    want = st.ttest_rel(a, b)
    assert got.t == pytest.approx(float(want.statistic))
    assert got.p_value == pytest.approx(float(want.pvalue))
    assert got.df == 4


def test_confidence_interval_matches_scipy():
    got = paired_difference_of(WORLDS)
    lo, hi = st.t.interval(0.95, len(WORLDS) - 1, loc=WORLDS.mean(), scale=st.sem(WORLDS))
    assert got.ci_low == pytest.approx(float(lo))
    assert got.ci_high == pytest.approx(float(hi))


def test_interval_excludes_zero_exactly_when_significant():
    got = paired_difference_of(WORLDS)
    assert got.significant
    assert (got.ci_low > 0) == got.significant


def test_reproduces_the_old_sigma_as_t_over_sqrt_n_minus_1():
    """The defect ADR-0009 records: the number four gates printed was t / sqrt(n-1).

    Kept as a test so the relationship is checkable rather than asserted in prose.
    """
    n = len(WORLDS)
    got = paired_difference_of(WORLDS)
    old_sigma = float(WORLDS.mean() / np.std(WORLDS))  # ddof=0, no sqrt(n) -- the shipped formula
    assert got.t == pytest.approx(old_sigma * np.sqrt(n - 1), rel=1e-12)
    # cohens_d here uses the sample sd, so it is the old number scaled by sqrt((n-1)/n) -- close,
    # but not identical. The old formula was not a clean effect size either.
    assert got.cohens_d == pytest.approx(old_sigma * np.sqrt((n - 1) / n), rel=1e-12)
    assert got.t == pytest.approx(got.cohens_d * np.sqrt(n), rel=1e-12)


def test_old_threshold_of_two_was_not_five_percent():
    """At n=5, 'sigma > 2' bought p=0.116. The correct critical value is 2.776."""
    got = paired_difference_of(WORLDS)
    assert got.critical_t == pytest.approx(2.776, abs=1e-3)
    assert 2 * st.t.sf(2.0, got.df) == pytest.approx(0.116, abs=1e-3)


def test_zero_variance_raises_rather_than_passing_the_gate():
    """The old code returned inf here, which sails past any '> 2.0' threshold."""
    with pytest.raises(ValueError, match="zero variance"):
        paired_difference_of([3.0, 3.0, 3.0, 3.0])


def test_rejects_single_world():
    with pytest.raises(ValueError, match="at least 2 worlds"):
        paired_difference_of([1.0])


def test_rejects_misaligned_arms():
    with pytest.raises(ValueError, match="must align"):
        paired_difference([1.0, 2.0, 3.0], [1.0, 2.0])


def test_rejects_non_finite():
    with pytest.raises(ValueError, match="non-finite"):
        paired_difference_of([1.0, 2.0, np.nan])


def test_sign_and_verdict_follow_direction():
    worse = paired_difference_of(-WORLDS)
    assert not worse.favours_a
    assert "bucket wins" in worse.verdict("ev", "bucket")
    assert "ev wins" in paired_difference_of(WORLDS).verdict("ev", "bucket")


def test_noise_reads_as_a_tie():
    rng = np.random.default_rng(7)
    got = paired_difference_of(rng.normal(0.0, 1.0, size=5))
    assert not got.significant
    assert "tie" in got.verdict("a", "b")
