"""The paired across-world comparison, done once and correctly.

Every gate in this project is decided the same way: run the same orders through two arms in each of
`n` independent worlds, take the per-world difference, and ask whether it is distinguishable from
zero. That is a **paired** design -- world seed is the pairing -- so the statistic is a paired
t-test on the difference vector, not a ratio of the difference to its own spread.

Both `eval/compare.py` (F3, which PASSED) and `eval/uplift_compare.py` (ADR-0008, which FAILED)
previously computed::

    sd = float(np.std(diff))          # ddof=0: population sd, not sample sd
    sigma = float(np.mean(diff) / sd) # no division by sqrt(n): an effect size, not a test

and then thresholded it at ``> 2.0`` as though it were a normal-approximation significance level.
Three things are wrong with that and they do not cancel:

1. ``np.std`` defaults to ``ddof=0``, which underestimates the sample sd at n=5 by a factor of
   ``sqrt(4/5)`` and so *inflates* the statistic.
2. Not dividing by ``sqrt(n)`` measures "how large is the difference relative to how much it varies
   between worlds" (a Cohen's d), not "how sure are we the mean is non-zero". That *deflates* it.
3. Net, the printed number is exactly ``t / sqrt(n - 1)``, and at n=5 a threshold of 2.0 corresponds
   to **p = 0.116**, not the ~0.05 a reader hears in "2 sigma".

Neither gate's verdict flips when this is done properly -- see ADR-0009 -- but a project whose whole
claim is honest measurement does not get to report a statistic it has mislabelled.

`sigma` is deliberately **not** offered here. It was the ambiguous name that let an effect size be
read as a significance level for four gates.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats as _st

DEFAULT_ALPHA = 0.05


@dataclass(frozen=True)
class PairedDifference:
    """A paired comparison of two arms across independent worlds.

    All fields are on the scale of the difference (arm A minus arm B), so the units are whatever
    the caller measured -- rupees, RTOs per Rs 100, AUC.
    """

    n: int
    mean: float
    sd: float
    """Sample standard deviation of the per-world differences (ddof=1)."""
    se: float
    """Standard error of the mean: sd / sqrt(n)."""
    t: float
    df: int
    p_value: float
    ci_low: float
    ci_high: float
    alpha: float
    differences: tuple[float, ...]
    """The raw per-world differences, kept so a reader can see n and the spread,
    not just a verdict."""

    @property
    def significant(self) -> bool:
        """Two-sided, at `alpha`. Direction is a separate question -- see `favours_a`."""
        return bool(self.p_value < self.alpha)

    @property
    def favours_a(self) -> bool:
        return self.mean > 0

    @property
    def critical_t(self) -> float:
        """The value `t` must exceed. At n=5 this is 2.776, not 2.0."""
        return float(_st.t.ppf(1 - self.alpha / 2, self.df))

    @property
    def cohens_d(self) -> float:
        """The effect size, on the sample sd. Reported alongside `t`, never instead of it.

        Close to but not equal to the number four gates previously printed as "sigma": that used
        the *population* sd, making it `t / sqrt(n - 1)` exactly, and this `cohens_d * sqrt(n)`.
        The old formula was not a clean effect size either.
        """
        return float(self.mean / self.sd) if self.sd > 0 else float("inf")

    def verdict(self, a: str, b: str) -> str:
        if not self.significant:
            return f"tie (p={self.p_value:.3f}, n={self.n} worlds)"
        winner = a if self.favours_a else b
        return f"{winner} wins (p={self.p_value:.4f})"

    def summary(self) -> str:
        return (
            f"mean {self.mean:+,.4g} "
            f"[{self.ci_low:+,.4g}, {self.ci_high:+,.4g}] "
            f"t({self.df})={self.t:.2f}, p={self.p_value:.4f}, n={self.n}"
        )


def paired_difference(
    a: np.ndarray | list[float],
    b: np.ndarray | list[float],
    *,
    alpha: float = DEFAULT_ALPHA,
) -> PairedDifference:
    """Paired t-test of `a - b` across worlds.

    Raises rather than returning a sentinel when the input cannot support a test. A gate that
    silently returned ``inf`` -- which is what the old code did when every world agreed exactly --
    would have *passed* on degenerate input.
    """
    a_arr = np.asarray(a, dtype=float)
    b_arr = np.asarray(b, dtype=float)
    if a_arr.shape != b_arr.shape:
        raise ValueError(f"paired arms must align: {a_arr.shape} vs {b_arr.shape}")
    if a_arr.ndim != 1:
        raise ValueError("expected one value per world")
    return paired_difference_of(a_arr - b_arr, alpha=alpha)


def paired_difference_of(
    diff: np.ndarray | list[float], *, alpha: float = DEFAULT_ALPHA
) -> PairedDifference:
    """Same test, when the caller already holds the per-world differences."""
    d = np.asarray(diff, dtype=float)
    n = int(d.size)
    if n < 2:
        raise ValueError(f"a paired test needs at least 2 worlds, got {n}")
    if not np.all(np.isfinite(d)):
        raise ValueError("per-world differences contain non-finite values")

    mean = float(d.mean())
    sd = float(d.std(ddof=1))
    df = n - 1

    if sd == 0.0:
        # Every world agreed exactly. That is a simulator artifact (shared seed, collapsed arm),
        # not overwhelming evidence -- so it is not allowed to read as p=0.
        raise ValueError(
            "zero variance across worlds: every world produced an identical difference, which "
            "means the worlds are not independent. Check the seeds before reading this as a result."
        )

    se = sd / np.sqrt(n)
    t = mean / se
    p = float(2 * _st.t.sf(abs(t), df=df))
    half = float(_st.t.ppf(1 - alpha / 2, df) * se)
    return PairedDifference(
        n=n,
        mean=mean,
        sd=sd,
        se=float(se),
        t=float(t),
        df=df,
        p_value=p,
        ci_low=mean - half,
        ci_high=mean + half,
        alpha=alpha,
        differences=tuple(float(x) for x in d),
    )
