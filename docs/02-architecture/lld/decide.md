# LLD — `decide/`

**Status:** implemented Day 7 · **Depends on:** `models/risk.py`, a decision log
**Method:** [economics.md](../../01-methodology/economics.md) ·
**Exploration rate:** [ADR-0006](../adr/0006-exploration-rate.md)

Turns a risk score into a rupee-denominated decision with its arithmetic attached.

## Files

| File | Responsibility |
|---|---|
| `economics.py` | `MerchantEconomics` — margin, RTO cost, **per-order break-even** |
| `policy.py` | `EVPolicy`, `BucketPolicy`, `ShipAll`, `OracleEVPolicy` |
| `tuning.py` | Tuning the bucket threshold — the bar F3 has to clear |

## Public contract

```python
# economics.py
@dataclass(frozen=True)
class MerchantEconomics:
    margin_rate: float = 0.30          # ASSUMPTION; a demo slider for exactly that reason
    rto_cost: float | None = None      # None -> per-order cost recorded on the order
    contact_cost: tuple[float, float, float]
    def margin(df) -> np.ndarray
    def breakeven(df) -> np.ndarray    # NOT a constant -- this is the whole argument
    def value_of_shipping(df, p_rto) -> np.ndarray

# policy.py -- all implement `action_probabilities(df) -> DataFrame` over ACTIONS
class EVPolicy:      score_fn, economics, epsilon
    def evaluate(df) -> pd.DataFrame   # p_rto, breakeven, ev_ship, block
    def justify(df) -> list[str]       # one rupee-denominated sentence per order
class BucketPolicy:  score_fn, threshold, epsilon
class ShipAll:                          # the null
class OracleEVPolicy: economics         # SIMULATION ONLY -- reads a potential outcome

# tuning.py
NEVER_BLOCK = inf
def tune_bucket_threshold(score_fn, train_pop, value_fn, quantiles=..., seed=0) -> TunedBucket
```

## Invariants

1. **Break-even is per-order.** `margin` scales with order value (lognormal, ₹199–14,999) while
   `rto_cost` is roughly flat (₹180–240). Two orders at identical risk can be opposite decisions;
   asserted by `test_identical_risk_gives_opposite_decisions`.
2. **`EVPolicy` blocks exactly when `ev_ship < 0`**, equivalently `p > breakeven`. No tuned
   threshold, no bucket, no override.
3. **Every policy implements the same `action_probabilities` contract** as the simulator's, so all
   of them run through the identical `log_decisions` seam and the evaluation harness cannot tell
   which produced a log.
4. **The score is consumed uncalibrated** ([ADR-0005](../adr/0005-do-not-recalibrate-report-the-decision-band.md)).
5. **Exploration only converts block → ship, never ship → block.** The harm falls on the merchant's
   freight bill, not on a wrongly denied customer ([ADR-0006](../adr/0006-exploration-rate.md)).
6. **The bucket bar is tuned honestly**: dense tail grid, `NEVER_BLOCK` in the search space, and
   selection on a held-out validation split. Weakening any of these makes F3 meaningless — all
   three were needed after the bar came out spuriously negative twice
   ([failures.md, Day 7](../../03-build/failures.md#2026-08-29--day-7)).

## What this module must never do

- **Never read a potential outcome** — except `OracleEVPolicy`, which is simulation-only and whose
  column is in `LATENT_COLUMNS` so it can never reach a decision log.
- **Never tune the bucket bar weakly.** A baseline scoring worse than doing nothing is a bug, not a
  finding.
- **Never net out exploration cost.** It is charged to NetLift in every comparison.

## Measured (5 worlds, held out)

| Margin | Tuned bucket | NetLift EV | After exploration | Oracle EV | Verdict |
|---:|---:|---:|---:|---:|---|
| 10% | −₹20,699 | +₹194,638 | +₹174,434 | +₹333,694 | EV wins, 4.2σ |
| 20% | −₹4,610 | +₹29,639 | +₹25,474 | +₹108,815 | EV wins, 4.3σ |
| 30% | −₹2,178 | +₹4,833 | +₹3,919 | +₹43,135 | tie, 1.2σ |

## Edge cases

| Case | Behaviour |
|---|---|
| Every order below break-even | `EVPolicy` blocks nothing; identical to `ShipAll` |
| Merchant margin so fat blocking is never right | Tuner returns `NEVER_BLOCK` |
| `rto_cost` overridden on the economics object | Used for every order, ignoring the logged value |
| Unknown category in the design matrix | Encoded as −1; degrades the prediction, never raises |
