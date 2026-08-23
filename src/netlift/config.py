"""Global configuration and the single source of randomness for reproducible runs.

Every figure in the pitch must be regenerable from a clean clone. That requires one seed,
read from one place, threaded explicitly rather than relying on global RNG state.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
PRIORS_PATH = DATA_DIR / "priors.yaml"

DEFAULT_SEED = 20260905


def get_seed() -> int:
    """Global seed. Override with NETLIFT_SEED for sensitivity runs."""
    return int(os.environ.get("NETLIFT_SEED", DEFAULT_SEED))


def rng(offset: int = 0) -> np.random.Generator:
    """A seeded generator.

    `offset` gives independent-but-reproducible streams to different components, so adding a
    new component does not shift every previously generated number.
    """
    return np.random.default_rng(get_seed() + offset)


@lru_cache(maxsize=1)
def load_priors(path: Path | None = None) -> dict[str, Any]:
    """Load data/priors.yaml — the sourced empirical priors the simulator is calibrated to."""
    p = path or PRIORS_PATH
    with open(p) as fh:
        return yaml.safe_load(fh)
