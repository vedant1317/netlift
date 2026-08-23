"""Tuning the bucket threshold -- the bar that per-order EV has to beat.

This exists to make the incumbent architecture as strong as it can possibly be. Falsification
condition F3 is only meaningful against a well-tuned bucket policy, so the search is deliberately
generous: a fine grid concentrated in the tail, plus the option of not blocking at all.

That last option matters. A rational merchant who could measure honestly would notice their
threshold losing money and switch it off, so the bar is never worse than shipping everything.
Omitting it once produced a "negative" bucket arm that flattered NetLift by Rs 35,000 -- see
docs/03-build/failures.md, 2026-08-29.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from netlift.decide.policy import BucketPolicy, ScoreFn

#: Dense in the tail, because the optimal single threshold sits above the 99th percentile when
#: break-even varies more than risk does.
DEFAULT_QUANTILES: tuple[float, ...] = (
    *np.arange(0.50, 0.95, 0.05),
    *np.arange(0.95, 0.999, 0.005),
    *np.arange(0.999, 1.0, 0.0002),
)

#: Threshold above any possible score: blocks nothing. Always in the search space.
NEVER_BLOCK = np.inf


@dataclass(frozen=True)
class TunedBucket:
    threshold: float
    train_value: float
    block_rate: float
    blocks_nothing: bool

    def policy(self, score_fn: ScoreFn, epsilon: float = 0.0) -> BucketPolicy:
        return BucketPolicy(score_fn=score_fn, threshold=self.threshold, epsilon=epsilon)


def tune_bucket_threshold(
    score_fn: ScoreFn,
    train_pop: pd.DataFrame,
    value_fn,
    quantiles: tuple[float, ...] = DEFAULT_QUANTILES,
    seed: int = 0,
) -> TunedBucket:
    """Best single risk threshold, selected on a held-out validation split.

    `value_fn(policy, population) -> float` supplies net rupees. The caller decides whether that is
    the oracle value (the strongest possible bar, which is what F3 uses) or an estimate from the
    honest ledger (what a merchant could actually achieve).

    Selection is validated rather than fitted. The optimal single threshold is so marginal at
    realistic margins -- often blocking well under 1% of orders -- that picking it on the same data
    it was scored on overfits to a handful of orders and generalises NEGATIVELY. That produced a
    spuriously negative bucket arm twice before this split was added.
    """
    rng = np.random.default_rng(seed)
    fit_mask = rng.random(len(train_pop)) < 0.5
    fit_pop = train_pop.loc[fit_mask].reset_index(drop=True)
    val_pop = train_pop.loc[~fit_mask].reset_index(drop=True)

    # Never-block is the incumbent's own fallback: a merchant who could measure honestly would
    # switch off a threshold that loses money. The bar is therefore never worse than shipping all.
    best = TunedBucket(
        threshold=NEVER_BLOCK,
        train_value=value_fn(BucketPolicy(score_fn, NEVER_BLOCK, epsilon=0.0), val_pop),
        block_rate=0.0,
        blocks_nothing=True,
    )
    fit_scores = score_fn(fit_pop)
    for q in quantiles:
        threshold = float(np.quantile(fit_scores, q))
        value = value_fn(BucketPolicy(score_fn, threshold, epsilon=0.0), val_pop)
        if value > best.train_value:
            best = TunedBucket(
                threshold=threshold,
                train_value=value,
                block_rate=float((fit_scores >= threshold).mean()),
                blocks_nothing=False,
            )
    return best
