"""Policies, and the decision log that is the seam between simulation and evaluation.

A `DecisionLog` contains exactly what a production system could record: the action taken, the
propensity at decision time, and the single revealed outcome. Estimators consume only this.
They never see the potential outcomes -- that separation is what makes validating them mean
anything, and it is enforced by test.

Contract: docs/02-architecture/lld/sim.md
Framing: docs/01-methodology/causal-framing.md
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from netlift.sim.world import (
    ACTIONS,
    ADDRESS_DEFECTS,
    CONTACT_ACTIONS,
    OBSERVED_COLUMNS,
    WorldConfig,
)

#: Features the incumbent scorer is allowed to use, reconstructed from Razorpay's *documented*
#: risk reasons -- address defects, low prepaid history, high-RTO ZIP. This is their published
#: logic, not their model; we have no access to that and do not claim any.
#: https://razorpay.com/docs/payments/magic-checkout/rto-analytics/risk-report/
INCUMBENT_FEATURES: tuple[str, ...] = (
    "address_defect_count",
    *(f"address_has_{d}" for d in ADDRESS_DEFECTS),
    "prior_prepaid_orders",
    "prior_cod_orders",
    "is_new_customer",
    "city_history_rto_rate",
)

#: What a production system records about a decision it made.
LOG_CORE_COLUMNS: tuple[str, ...] = (
    "order_id",
    "city",
    "action",
    "propensity",
    "y_rto",
    "value_realised",
    "contact_cost",
    "risk_score",
    "would_block",
    "contribution_margin",
    "rto_cost",
    # Free text, not a model feature. Deliberately NOT in OBSERVED_COLUMNS -- the design matrix
    # cannot encode it. The LLM scorer consumes it and emits numeric features instead.
    "address_text",
)

#: Order features are logged too -- any real system stores what it decided *on*, and the
#: doubly-robust estimator needs them to fit its outcome model. This stays an ALLOWLIST: a new
#: simulator column cannot reach the estimators without being added here deliberately.
LOG_COLUMNS: tuple[str, ...] = LOG_CORE_COLUMNS + OBSERVED_COLUMNS

#: Features the outcome model inside DR/DM may use. Excludes `risk_score`, which is a *decision*
#: artefact rather than an order attribute, and would tie the estimator to one deployed policy.
OUTCOME_MODEL_FEATURES: tuple[str, ...] = OBSERVED_COLUMNS


def add_city_history_features(df: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """Attach the merchant's own observed RTO rate per city.

    Legitimate and observable: a merchant knows their own delivery history. Razorpay documents
    "high RTO percentage for that user or ZIP" as a risk reason, so any faithful replica needs it.
    Cities absent from history fall back to the global historical mean.
    """
    rates = history.groupby("city")["y_rto"].mean() if "y_rto" in history else None
    if rates is None:
        rates = history.groupby("city")["y_rto__ship_cod"].mean()
    fallback = float(rates.mean())
    out = df.copy()
    out["city_history_rto_rate"] = out["city"].map(rates).fillna(fallback)
    return out


class Policy(Protocol):
    """A policy maps observed features to a distribution over actions."""

    name: str

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame: ...


def _onehot(actions: np.ndarray, n: int) -> pd.DataFrame:
    probs = pd.DataFrame(0.0, index=np.arange(n), columns=list(ACTIONS))
    for a in ACTIONS:
        probs.loc[actions == a, a] = 1.0
    return probs


@dataclass
class ShipAllPolicy:
    """The pre-intelligence world: every COD order ships.

    Used to generate the history the incumbent scorer trains on. This matters: the incumbent's
    *initial* model is not itself corrupted by selective labels -- before COD Intelligence
    existed, every order shipped and every outcome was observed. The bias enters on retraining.
    """

    name: str = "ship_all"

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        return _onehot(np.full(len(df), "ship_cod"), len(df))


class IncumbentScorer:
    """A faithful-in-shape replica of a documented COD-intelligence scorer.

    Deliberately NOT an attempt to beat Thirdwatch. It uses only the risk reasons Razorpay
    publishes, fitted on fully observed history. The project's argument is that a better score
    does not fix a broken measurement, so the strawman must be a reasonable scorer, not a bad one.
    """

    def __init__(self) -> None:
        self.scaler = StandardScaler()
        self.model = LogisticRegression(max_iter=1000)
        self.fitted = False

    def fit(self, history: pd.DataFrame, y: np.ndarray) -> IncumbentScorer:
        x = history.loc[:, list(INCUMBENT_FEATURES)].astype(float)
        self.model.fit(self.scaler.fit_transform(x), y)
        self.fitted = True
        return self

    def score(self, df: pd.DataFrame) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("IncumbentScorer.score called before fit")
        x = df.loc[:, list(INCUMBENT_FEATURES)].astype(float)
        return self.model.predict_proba(self.scaler.transform(x))[:, 1]


@dataclass
class IncumbentPolicy:
    """Score, threshold, block. The architecture every vendor in this market ships.

    Deterministic by construction, which is precisely why it destroys the information needed to
    evaluate itself: P(ship | blocked order) = 0, so overlap fails and no estimator can recover
    what those orders would have done. See causal-framing.md section 4.
    """

    scorer: IncumbentScorer
    threshold: float
    name: str = "incumbent"

    def risk_score(self, df: pd.DataFrame) -> np.ndarray:
        return self.scorer.score(df)

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        blocked = self.risk_score(df) >= self.threshold
        return _onehot(np.where(blocked, "block", "ship_cod"), len(df))

    @classmethod
    def at_block_rate(
        cls, scorer: IncumbentScorer, df: pd.DataFrame, block_rate: float
    ) -> IncumbentPolicy:
        """Threshold chosen to block a target fraction -- how a merchant actually tunes this."""
        return cls(scorer=scorer, threshold=float(np.quantile(scorer.score(df), 1.0 - block_rate)))


@dataclass
class ExploringPolicy:
    """The incumbent, plus a logged randomised exploration arm.

    Ships a fraction `epsilon` of the orders the base policy would block. This is the minimum
    intervention that restores overlap and makes the honest number computable at all
    (causal-framing.md section 5).

    It only randomises block -> ship. Orders the base policy already ships need no exploration:
    their outcome is observed, and `V(block) = 0` is known analytically rather than estimated.
    """

    base: IncumbentPolicy
    epsilon: float
    name: str = "incumbent+explore"

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        blocked = self.base.risk_score(df) >= self.base.threshold
        probs = pd.DataFrame(0.0, index=np.arange(len(df)), columns=list(ACTIONS))
        probs.loc[blocked, "block"] = 1.0 - self.epsilon
        probs.loc[blocked, "ship_cod"] = self.epsilon
        probs.loc[~blocked, "ship_cod"] = 1.0
        return probs


@dataclass
class InterventionExplorer:
    """A randomised pilot across contact treatments.

    Uplift cannot be learned from a policy that chose its own treatments: if contacts went to
    high-risk orders, the contacted and uncontacted populations differ in every way that matters
    and the outcome difference is confounded beyond repair.

    Structurally the same requirement as the block/ship exploration arm, reached from a different
    direction -- see docs/02-architecture/lld/uplift.md.
    """

    arms: tuple[str, ...] = ("ship_cod", "whatsapp", "sms", "ivr", "prepaid_offer")
    name: str = "intervention_pilot"

    def action_probabilities(self, df: pd.DataFrame) -> pd.DataFrame:
        probs = pd.DataFrame(0.0, index=np.arange(len(df)), columns=list(ACTIONS))
        share = 1.0 / len(self.arms)
        for arm in self.arms:
            probs[arm] = share
        return probs


def revealed_outcome(df: pd.DataFrame, actions: np.ndarray) -> np.ndarray:
    """Reveal only the potential outcome matching the action taken. Everything else stays hidden."""
    y = np.zeros(len(df), dtype=int)
    for a in ACTIONS:
        mask = actions == a
        if mask.any():
            y[mask] = df.loc[mask, f"y_rto__{a}"].to_numpy()
    return y


def realised_value(
    df: pd.DataFrame, actions: np.ndarray, y: np.ndarray, cfg: WorldConfig
) -> tuple[np.ndarray, np.ndarray]:
    """Rupee value of each order given the action taken, and the contact cost incurred.

    V(block) = 0 exactly: nothing ships, so no revenue and no RTO cost. That asymmetry is what
    reduces the estimation problem to a single unknown (causal-framing.md section 2).
    """
    margin = df["contribution_margin"].to_numpy()
    rto_cost = df["rto_cost"].to_numpy()
    contact = np.zeros(len(df))
    for action in CONTACT_ACTIONS:
        contact[actions == action] = cfg.contact_cost_map[action]

    # A converted prepaid order earns margin less the discount that persuaded them.
    effective_margin = margin.copy()
    offered = actions == "prepaid_offer"
    converted = offered & df["converts_prepaid"].to_numpy()
    effective_margin[converted] -= cfg.discount * df.loc[converted, "order_value"].to_numpy()

    value = (1 - y) * effective_margin - y * rto_cost - contact
    value[actions == "block"] = 0.0
    return value, contact


def log_decisions(
    policy: Policy,
    df: pd.DataFrame,
    cfg: WorldConfig,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Run a policy over a population and record what production could record.

    The returned frame deliberately excludes every potential outcome. Propensity is stored as
    sampled -- never recomputed downstream, which would reflect a later model rather than the one
    that made the decision, and would silently invalidate every estimate built on it.
    """
    probs = policy.action_probabilities(df).to_numpy()
    n = len(df)
    draws = rng.random(n)
    idx = (draws[:, None] < probs.cumsum(axis=1)).argmax(axis=1)
    actions = np.array(ACTIONS)[idx]
    propensity = probs[np.arange(n), idx]

    y = revealed_outcome(df, actions)
    value, contact = realised_value(df, actions, y, cfg)

    log = pd.DataFrame(
        {
            "order_id": df["order_id"].to_numpy(),
            "city": df["city"].to_numpy(),
            "action": actions,
            "propensity": propensity,
            "y_rto": y,
            "value_realised": value,
            "contact_cost": contact,
            "contribution_margin": df["contribution_margin"].to_numpy(),
            "rto_cost": df["rto_cost"].to_numpy(),
            "address_text": df["address_text"].to_numpy(),
        }
    )
    for col in OBSERVED_COLUMNS:
        log[col] = df[col].to_numpy()
    if isinstance(policy, IncumbentPolicy | ExploringPolicy):
        base = policy if isinstance(policy, IncumbentPolicy) else policy.base
        log["risk_score"] = base.risk_score(df)
        log["would_block"] = log["risk_score"] >= base.threshold
    else:
        log["risk_score"] = np.nan
        log["would_block"] = False
    return log.loc[:, list(LOG_COLUMNS)]
