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

FEATURES: tuple[str, ...] = OBSERVED_COLUMNS


@dataclass
class RiskModel:
    """Gradient boosting on observed order features.

    HistGradientBoosting rather than LightGBM/XGBoost: no compiled libomp dependency, which is a
    classic clean-clone failure on Apple Silicon. The performance difference is irrelevant at this
    data scale and the clean-clone test matters more.
    """

    max_iter: int = 200
    random_state: int = 0
    model: HistGradientBoostingClassifier | None = field(default=None, repr=False)

    def fit(self, log: pd.DataFrame, sample_weight: np.ndarray | None = None) -> RiskModel:
        shipped = log.loc[log["action"] == "ship_cod"]
        if shipped.empty:
            raise ValueError("no shipped orders in this log; nothing has an observed outcome")
        x = design_matrix(shipped, FEATURES)
        self.model = HistGradientBoostingClassifier(
            max_iter=self.max_iter, random_state=self.random_state
        )
        self.model.fit(x, shipped["y_rto"].to_numpy(), sample_weight=sample_weight)
        return self

    def score(self, df: pd.DataFrame) -> np.ndarray:
        """UNCALIBRATED p(RTO). Never use this for an expected-value decision."""
        if self.model is None:
            raise RuntimeError("RiskModel.score called before fit")
        return self.model.predict_proba(design_matrix(df, FEATURES))[:, 1]

    def auc(self, log: pd.DataFrame) -> float:
        shipped = log.loc[log["action"] == "ship_cod"]
        return float(roc_auc_score(shipped["y_rto"].to_numpy(), self.score(shipped)))
