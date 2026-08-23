"""T-learner: one outcome model per treatment arm, differenced to give per-order uplift.

Requires a log with RANDOMISED treatment assignment. Learning a treatment effect from a policy
that chose its own treatments gives a confounded answer, and `fit` raises rather than producing
one quietly.

Contract: docs/02-architecture/lld/uplift.md
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from netlift.features import design_matrix
from netlift.sim.world import CONTACT_ACTIONS, OBSERVED_COLUMNS

CONTROL_ARM = "ship_cod"
TREATMENT_ARMS: tuple[str, ...] = (*CONTACT_ACTIONS, "prepaid_offer")

#: Below this many observations an arm's model is noise, and its uplift is not reported.
MIN_ARM_OBSERVATIONS = 500


class NotRandomised(RuntimeError):
    """Raised when a log has no randomised treatment variation to learn from."""


@dataclass
class TLearner:
    max_iter: int = 200
    random_state: int = 0
    models: dict[str, HistGradientBoostingClassifier] = field(default_factory=dict, repr=False)
    arm_counts: dict[str, int] = field(default_factory=dict)
    skipped_arms: tuple[str, ...] = ()

    @property
    def arms(self) -> tuple[str, ...]:
        return tuple(a for a in TREATMENT_ARMS if a in self.models)

    def fit(self, log: pd.DataFrame) -> TLearner:
        present = [a for a in (CONTROL_ARM, *TREATMENT_ARMS) if (log["action"] == a).any()]
        if len(present) < 2:
            raise NotRandomised(
                "uplift needs a log with randomised treatment assignment; this log has "
                f"{len(present)} arm(s). See sim.policies.InterventionExplorer."
            )
        if CONTROL_ARM not in present:
            raise NotRandomised(f"no {CONTROL_ARM!r} control arm in this log")

        skipped = []
        for arm in present:
            rows = log.loc[log["action"] == arm]
            self.arm_counts[arm] = len(rows)
            if len(rows) < MIN_ARM_OBSERVATIONS:
                skipped.append(arm)
                continue
            model = HistGradientBoostingClassifier(
                max_iter=self.max_iter, random_state=self.random_state
            )
            model.fit(design_matrix(rows, OBSERVED_COLUMNS), rows["y_rto"].to_numpy())
            self.models[arm] = model
        self.skipped_arms = tuple(skipped)
        if CONTROL_ARM not in self.models:
            raise NotRandomised(f"control arm {CONTROL_ARM!r} has too few observations to model")
        return self

    def predict_rto(self, df: pd.DataFrame) -> pd.DataFrame:
        """p(RTO) under each arm, for every order."""
        x = design_matrix(df, OBSERVED_COLUMNS)
        return pd.DataFrame(
            {arm: model.predict_proba(x)[:, 1] for arm, model in self.models.items()},
            index=df.index,
        )

    def predict_uplift(self, df: pd.DataFrame) -> pd.DataFrame:
        """Reduction in p(RTO) from each treatment. Positive means the contact helps.

        Negative values are real and important: sleeping dogs are made worse by being contacted,
        and they are invisible to any model that ranks by risk.
        """
        rto = self.predict_rto(df)
        control = rto[CONTROL_ARM]
        return pd.DataFrame(
            {arm: control - rto[arm] for arm in self.arms},
            index=df.index,
        )


def oracle_uplift(df: pd.DataFrame) -> pd.DataFrame:
    """True per-order uplift from the simulator. ORACLE -- scoring only, never a candidate."""
    return pd.DataFrame(
        {arm: df["p_rto__ship_cod"] - df[f"p_rto__{arm}"] for arm in TREATMENT_ARMS},
        index=df.index,
    )
