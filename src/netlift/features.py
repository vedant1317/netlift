"""Turning logged order columns into a numeric design matrix.

Lives at the top level rather than under `models/` because both the evaluation harness and the
product path need it, and `eval/` must not depend on `models/` -- the estimators are meant to be
independent of whatever risk model happens to be deployed.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from netlift.sim.world import CATEGORIES

#: Fixed encoding so a design matrix means the same thing across runs, models and versions.
CATEGORY_CODE: dict[str, int] = {c: i for i, c in enumerate(CATEGORIES)}


def design_matrix(df: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    """Numeric matrix for `columns`, encoding categoricals with a fixed mapping.

    Unknown categories map to -1 rather than raising: a new product category appearing in
    production should degrade the prediction, not take down the decision path.
    """
    out = pd.DataFrame(index=df.index)
    for col in columns:
        series = df[col]
        if col == "category" or series.dtype == object or isinstance(series.dtype, pd.StringDtype):
            out[col] = series.map(CATEGORY_CODE).fillna(-1).astype(float)
        elif series.dtype == bool:
            out[col] = series.astype(float)
        else:
            out[col] = series.astype(float)
    return out.replace([np.inf, -np.inf], np.nan)
