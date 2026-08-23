"""The standard experimental setup, shared by the CLI, the tests and the dashboard.

Mirrors how COD intelligence actually arrives at a merchant:

1. A history period in which everything ships, so every outcome is observed.
2. A scorer fitted on that fully observed history -- the incumbent's initial model is NOT
   corrupted by selective labels; the bias enters later, on retraining.
3. Deployment on fresh orders, blocking above a threshold.
4. Optionally, a logged randomised exploration arm that restores overlap.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from netlift.config import get_seed
from netlift.sim.ground import calibrated_config
from netlift.sim.policies import (
    ExploringPolicy,
    IncumbentPolicy,
    IncumbentScorer,
    InterventionExplorer,
    ShipAllPolicy,
    add_city_history_features,
    log_decisions,
)
from netlift.sim.world import WorldConfig, generate

DEFAULT_BLOCK_RATE = 0.18
DEFAULT_EPSILON = 0.10


@dataclass
class Scenario:
    cfg: WorldConfig
    history: pd.DataFrame
    live: pd.DataFrame
    scorer: IncumbentScorer
    incumbent: IncumbentPolicy
    exploring: ExploringPolicy
    log_incumbent: pd.DataFrame
    log_exploring: pd.DataFrame
    log_ship_all: pd.DataFrame
    #: Randomised treatment pilot. The only log from which uplift can be learned.
    log_pilot: pd.DataFrame


def build_scenario(
    n_history: int = 40_000,
    n_live: int = 60_000,
    block_rate: float = DEFAULT_BLOCK_RATE,
    epsilon: float = DEFAULT_EPSILON,
    seed: int | None = None,
    cfg: WorldConfig | None = None,
) -> Scenario:
    seed = seed if seed is not None else get_seed()
    cfg = cfg or calibrated_config(seed=seed)

    history = generate(n_history, cfg, seed=seed)
    live = generate(n_live, cfg, seed=seed + 1)

    # Merchant's own observed per-city RTO rate -- Razorpay documents "high RTO% for that ZIP"
    # as a risk reason, so a faithful replica needs it. Derived from history only.
    history = add_city_history_features(history, history)
    live = add_city_history_features(live, history)

    scorer = IncumbentScorer().fit(history, history["y_rto__ship_cod"].to_numpy())
    incumbent = IncumbentPolicy.at_block_rate(scorer, live, block_rate)
    exploring = ExploringPolicy(base=incumbent, epsilon=epsilon)

    rng = np.random.default_rng(seed + 77)
    return Scenario(
        cfg=cfg,
        history=history,
        live=live,
        scorer=scorer,
        incumbent=incumbent,
        exploring=exploring,
        log_incumbent=log_decisions(incumbent, live, cfg, rng),
        log_exploring=log_decisions(exploring, live, cfg, rng),
        log_ship_all=log_decisions(ShipAllPolicy(), live, cfg, rng),
        log_pilot=log_decisions(
            InterventionExplorer(), live, cfg, np.random.default_rng(seed + 91)
        ),
    )
