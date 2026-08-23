"""Off-policy estimators: the honest ledger, computed from a decision log alone.

HARD CONSTRAINT: nothing in this module may read a potential outcome. These estimators must work
with exactly what production could record, or validating them against ground truth proves nothing.
Enforced by `test_estimators_never_touch_counterfactuals`.

Derivations, assumptions, and what each estimator cannot tell you:
docs/01-methodology/estimators.md
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from netlift.features import design_matrix
from netlift.sim.policies import OUTCOME_MODEL_FEATURES

BOOTSTRAP_RESAMPLES = 500
#: Below this many explored orders, an estimate is arithmetic rather than evidence.
MIN_EFFECTIVE_N = 30


@dataclass(frozen=True)
class Estimate:
    """A number with its uncertainty. Never report the point estimate alone.

    Presenting the honest figure without its interval would repeat the incumbent metric's central
    sin in a more sophisticated costume.
    """

    method: str
    value: float
    ci_low: float
    ci_high: float
    n_group: int
    n_explored: int
    effective_n: float

    @property
    def is_trustworthy(self) -> bool:
        return self.effective_n >= MIN_EFFECTIVE_N

    def covers(self, truth: float) -> bool:
        return self.ci_low <= truth <= self.ci_high


def _weights(treated: np.ndarray, propensity: np.ndarray) -> np.ndarray:
    """IPS weights, safe at zero propensity.

    A deterministic policy gives propensity 0 for the action it never takes. Such an order carries
    no information, so its weight is 0 -- not NaN, which would poison every downstream sum.
    """
    return np.divide(
        treated, propensity, out=np.zeros_like(treated, dtype=float), where=propensity > 0
    )


def _effective_n(weights: np.ndarray) -> float:
    """Kish effective sample size. A confident IPS estimate resting on 40 orders is not a
    measurement, and this is the number that says so."""
    s = weights.sum()
    return float(s * s / np.square(weights).sum()) if weights.size and s > 0 else 0.0


# --- the four estimators, all operating on an arbitrary per-order outcome -----------------


def dm(outcome: np.ndarray, treated: np.ndarray, propensity: np.ndarray, ghat: np.ndarray) -> float:
    """Direct method. Implemented so the demo can show it failing, not as a candidate.

    Fits on P(x | shipped) and predicts on P(x | would block) -- two different distributions.
    """
    return float(ghat.mean())


def ips(outcome: np.ndarray, treated: np.ndarray, propensity: np.ndarray, ghat=None) -> float:
    """Inverse propensity scoring. Unbiased whenever propensity > 0; variance scales like 1/eps."""
    w = _weights(treated, propensity)
    return float((w * outcome).sum() / len(outcome))


def snips(outcome: np.ndarray, treated: np.ndarray, propensity: np.ndarray, ghat=None) -> float:
    """Self-normalised IPS.

    Slightly biased, much lower variance, and cannot return a value outside the range of observed
    outcomes -- plain IPS can, which is how you get a negative estimate of an RTO rate.
    """
    w = _weights(treated, propensity)
    total = w.sum()
    return float((w * outcome).sum() / total) if total > 0 else float("nan")


def dr(outcome: np.ndarray, treated: np.ndarray, propensity: np.ndarray, ghat: np.ndarray) -> float:
    """Doubly robust. Unbiased if EITHER the outcome model or the propensities are right.

    Here the propensities are right by construction, so this is unbiased even when ghat is badly
    biased -- it takes the model the incumbent architecture would have used anyway and repairs it
    with a small amount of randomisation.
    """
    w = _weights(treated, propensity)
    return float((ghat + w * (outcome - ghat)).mean())


ESTIMATORS = {"dm": dm, "ips": ips, "snips": snips, "dr": dr}
#: DM is expected to fail. Its failure is part of the demonstration, not a bug.
UNBIASED_ESTIMATORS = ("ips", "snips", "dr")


def fit_outcome_model(log: pd.DataFrame, target: str) -> HistGradientBoostingRegressor:
    """Fit g(x) on orders whose outcome was observed.

    This training set is exactly the selectively-labelled sample the project criticises -- shipped
    orders only. That is deliberate: DR must be shown to work despite a biased outcome model, since
    a biased outcome model is what any real deployment would have.
    """
    observed = log.loc[log["action"] == "ship_cod"]
    x = design_matrix(observed, OUTCOME_MODEL_FEATURES)
    model = HistGradientBoostingRegressor(max_iter=200, random_state=0)
    model.fit(x, observed[target].to_numpy())
    return model


def ship_value(log: pd.DataFrame) -> np.ndarray:
    """V(ship) per order: what shipping was worth, given the outcome that was revealed."""
    y = log["y_rto"].to_numpy()
    return (1 - y) * log["contribution_margin"].to_numpy() - y * log["rto_cost"].to_numpy()


def estimate_on_blocked(
    log: pd.DataFrame,
    target: str = "y_rto",
    method: str = "dr",
    n_bootstrap: int = BOOTSTRAP_RESAMPLES,
    seed: int = 0,
) -> Estimate:
    """Estimate E[outcome under ship | the policy would have blocked], from the log alone.

    `target` is either a column name or "ship_value" for the rupee value of shipping.
    """
    if method not in ESTIMATORS:
        raise ValueError(f"unknown estimator {method!r}; expected one of {sorted(ESTIMATORS)}")

    group = log.loc[log["would_block"]].reset_index(drop=True)
    if group.empty:
        raise ValueError("no would-block orders in this log; nothing to estimate")

    outcome = ship_value(group) if target == "ship_value" else group[target].to_numpy(dtype=float)
    treated = (group["action"] == "ship_cod").to_numpy(dtype=float)
    # Propensity of the action we need to observe (ship), not of the action that was taken.
    propensity = np.where(
        treated == 1, group["propensity"].to_numpy(), 1.0 - group["propensity"].to_numpy()
    )

    ghat = np.zeros(len(group))
    if method in ("dm", "dr"):
        model = fit_outcome_model(log, "y_rto")
        x = design_matrix(group, OUTCOME_MODEL_FEATURES)
        pred = model.predict(x)
        if target == "ship_value":
            # Convert a predicted RTO probability into a predicted rupee value.
            margin = group["contribution_margin"].to_numpy()
            rto_cost = group["rto_cost"].to_numpy()
            ghat = (1 - pred) * margin - pred * rto_cost
        else:
            ghat = pred

    fn = ESTIMATORS[method]
    point = fn(outcome, treated, propensity, ghat)

    rng = np.random.default_rng(seed)
    n = len(group)
    draws = np.empty(n_bootstrap)
    for b in range(n_bootstrap):
        idx = rng.integers(0, n, n)
        draws[b] = fn(outcome[idx], treated[idx], propensity[idx], ghat[idx])

    return Estimate(
        method=method,
        value=point,
        ci_low=float(np.percentile(draws, 2.5)),
        ci_high=float(np.percentile(draws, 97.5)),
        n_group=n,
        n_explored=int(treated.sum()),
        effective_n=_effective_n(_weights(treated, propensity)[treated == 1]),
    )


@dataclass(frozen=True)
class EstimatedLedger:
    """The four-number ledger, computed without any counterfactual.

    Mirrors `eval.ledger.Ledger`, but every figure carries an interval because every figure is an
    estimate rather than a fact.

    ESTIMAND: this evaluates the **base policy** -- what the incumbent would do with no exploration
    arm at all -- not the exploring policy that generated the log. That is the question a merchant
    is actually asking ("is my blocking policy working?"), and it is why every figure scales by the
    number of orders the base policy *would* block rather than the number it actually blocked.
    Getting this wrong produces a bias proportional to epsilon; see failures.md 2026-08-26.
    """

    method: str
    n_orders: int
    n_would_block: int
    returns_averted: float
    orders_suppressed: float
    false_positive_rate: float
    fpr_ci: tuple[float, float]
    contact_spend: float
    net_rupees: float
    net_ci: tuple[float, float]
    effective_n: float
    trustworthy: bool


def estimated_ledger(
    log: pd.DataFrame, method: str = "dr", n_bootstrap: int = BOOTSTRAP_RESAMPLES, seed: int = 0
) -> EstimatedLedger:
    """The honest ledger, from a decision log. This is what a real merchant could compute."""
    rate = estimate_on_blocked(log, "y_rto", method, n_bootstrap, seed)
    value = estimate_on_blocked(log, "ship_value", method, n_bootstrap, seed)

    # Scale by orders the BASE policy would block, not by those it actually blocked. Under an
    # exploring policy those differ by exactly epsilon, and using the wrong one silently answers
    # a different question than the oracle does.
    n_would_block = int(log["would_block"].sum())
    # V(block) = 0, so the net effect of blocking is minus the value that shipping would have had.
    scale = n_would_block

    return EstimatedLedger(
        method=method,
        n_orders=len(log),
        n_would_block=n_would_block,
        returns_averted=rate.value * scale,
        orders_suppressed=(1.0 - rate.value) * scale,
        false_positive_rate=1.0 - rate.value,
        fpr_ci=(1.0 - rate.ci_high, 1.0 - rate.ci_low),
        contact_spend=float(log["contact_cost"].sum()),
        net_rupees=-value.value * scale,
        net_ci=(-value.ci_high * scale, -value.ci_low * scale),
        effective_n=rate.effective_n,
        trustworthy=rate.is_trustworthy,
    )
