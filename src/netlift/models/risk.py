"""p(RTO | ship) from a decision log.

Trained on shipped orders only -- that is the selectively-labelled sample any real deployment
has. The point of this project is to show what that does and repair it, not to pretend the
problem away.

Output is UNCALIBRATED. It must not reach an expected-value decision; see calibration.py and
docs/02-architecture/adr/0004-calibrate-on-the-ips-weighted-union.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from netlift.features import design_matrix
from netlift.sim.world import OBSERVED_COLUMNS

#: The simulator's ground-truth address columns: a defect count plus one flag per defect kind.
#:
#: ORACLE. `address_has_*` are the generator's own flags, which no merchant can observe -- ADR-0007
#: calls them "unavailable in reality" in as many words. They exist in `OBSERVED_COLUMNS` because
#: the *incumbent* scorer replica is documented as using address signals
#: (`sim/policies.INCUMBENT_FEATURES`), not because NetLift's model may consume them.
ADDRESS_ORACLE_COLUMNS: tuple[str, ...] = tuple(
    c for c in OBSERVED_COLUMNS if c.startswith("address_")
)

#: What the shipped risk model may use. ADR-0007 Decision 1: "Address features are removed from
#: the risk model's feature set." That decision was published on 2026-08-30 but never reached the
#: code -- `FEATURES` stayed equal to `OBSERVED_COLUMNS`, so every model in this repo was trained
#: on the seven oracle address columns above. This constant is that decision, executed.
#:
#: Reversing it requires superseding ADR-0007, not editing a tuple. The measured cost of honouring
#: it is quantified by `netlift.eval.address_gate`.
FEATURES: tuple[str, ...] = tuple(c for c in OBSERVED_COLUMNS if c not in ADDRESS_ORACLE_COLUMNS)

#: The pre-ADR-0007 feature set, kept ONLY so the address gate can measure what removing the
#: oracle columns costs. Not for use on the product path.
FEATURES_WITH_ADDRESS_ORACLE: tuple[str, ...] = OBSERVED_COLUMNS


@dataclass
class RiskModel:
    """Gradient boosting on observed order features.

    HistGradientBoosting rather than LightGBM/XGBoost: no compiled libomp dependency, which is a
    classic clean-clone failure on Apple Silicon. The performance difference is irrelevant at this
    data scale and the clean-clone test matters more.

    `features` defaults to the module-level `FEATURES` so every existing caller -- all of which
    construct `RiskModel()` with no arguments -- keeps working and silently gains ADR-0007's
    exclusion. It is a constructor argument at all so the address gate can fit the comparison arms
    it needs; nothing on the product path should pass it.
    """

    max_iter: int = 200
    random_state: int = 0
    model: HistGradientBoostingClassifier | None = field(default=None, repr=False)
    #: Appended last on purpose: inserting it earlier would change the meaning of any positional
    #: construction of `RiskModel`.
    features: tuple[str, ...] = FEATURES

    def fit(self, log: pd.DataFrame, sample_weight: np.ndarray | None = None) -> RiskModel:
        shipped = log.loc[log["action"] == "ship_cod"]
        if shipped.empty:
            raise ValueError("no shipped orders in this log; nothing has an observed outcome")
        x = design_matrix(shipped, self.features)
        self.model = HistGradientBoostingClassifier(
            max_iter=self.max_iter, random_state=self.random_state
        )
        self.model.fit(x, shipped["y_rto"].to_numpy(), sample_weight=sample_weight)
        return self

    def score(self, df: pd.DataFrame) -> np.ndarray:
        """UNCALIBRATED p(RTO). Never use this for an expected-value decision."""
        if self.model is None:
            raise RuntimeError("RiskModel.score called before fit")
        return self.model.predict_proba(design_matrix(df, self.features))[:, 1]

    def auc(self, log: pd.DataFrame) -> float:
        shipped = log.loc[log["action"] == "ship_cod"]
        return float(roc_auc_score(shipped["y_rto"].to_numpy(), self.score(shipped)))
