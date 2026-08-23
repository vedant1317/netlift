# LLD — `eval/`

**Status:** implemented Days 3–4
**Depends on:** `sim/policies.py` (the decision log), `sim/world.py` (oracle only)

Turns a decision log into an answer to "did this policy make the merchant money?" — and, for the
oracle path, into the ground truth that off-policy estimators are scored against.

## Files

| File | Reads | Responsibility |
|---|---|---|
| `naive.py` | decision log | Reproduces the incumbent dashboard metric, in two readings |
| `ledger.py` | log **+ potential outcomes** | **ORACLE.** Exact four-number ledger; sensitivity analyses |
| `estimators.py` | decision log **only** | DM / IPS / SNIPS / DR + bootstrap intervals |

**The distinction between rows two and three is the whole design.** `ledger.py` may read
counterfactuals because it is the answer key. `estimators.py` may not, because it is the thing
being tested. Production has no counterfactuals at all — that is the problem the project exists to
address.

## Public contract

```python
# naive.py -- what the dashboard would report
@dataclass(frozen=True)
class NaiveSaving:
    variant: str; rupees: float; blocked_orders: int; description: str

def naive_blocked_count(log) -> NaiveSaving   # every blocked order = one averted RTO
def naive_risk_weighted(log) -> NaiveSaving   # charitable: weighted by predicted risk
def all_naive_variants(log) -> list[NaiveSaving]

# ledger.py -- ORACLE, simulation only
@dataclass(frozen=True)
class Ledger:
    returns_averted: int; orders_suppressed: int
    averted_cost_benefit: float; suppressed_margin_loss: float
    contact_spend: float; net_rupees: float
    @property false_positive_rate -> float
    @property net_per_order -> float

def oracle_ledger(log, population, cfg, policy_name) -> Ledger
def margin_sensitivity(scenario, margin_rates=...) -> pd.DataFrame
def false_positive_floor(population, block_rates=...) -> pd.DataFrame

# estimators.py -- decision log ONLY, no counterfactuals
@dataclass(frozen=True)
class Estimate:
    method: str; value: float; ci_low: float; ci_high: float
    n_group: int; n_explored: int; effective_n: float
    @property is_trustworthy -> bool     # effective_n >= 30
    def covers(truth) -> bool

ESTIMATORS = {"dm", "ips", "snips", "dr"}
UNBIASED_ESTIMATORS = ("ips", "snips", "dr")     # dm is expected to fail

def estimate_on_blocked(log, target="y_rto", method="dr", ...) -> Estimate
def estimated_ledger(log, method="dr", ...) -> EstimatedLedger
def fit_outcome_model(log, target)   # fitted on SHIPPED orders only, deliberately biased
def ship_value(log) -> np.ndarray    # V(ship) per order
```

### The estimand, stated explicitly

`estimated_ledger` evaluates the **base policy** — what the incumbent would do with no exploration
arm — not the exploring policy that produced the log. Every figure therefore scales by
`would_block`, not by `action == "block"`. Those differ by exactly ε, and using the wrong one
produces a bias that looks like noise at small ε
([failures.md, Day 4](../../03-build/failures.md#2026-08-26--day-4)). Guarded by
`test_estimand_is_the_base_policy_not_the_exploring_one`.

## Definitions

`net_rupees` is measured **against shipping everything** — the honest counterfactual for "did COD
intelligence earn its keep?". A policy that ships everything nets exactly zero against itself, which
is asserted by `test_ship_all_baseline_has_zero_net`.

For pure block/ship policies the decomposition is exact:

```
net_rupees = averted_cost_benefit − suppressed_margin_loss
```

## Invariants

1. **`naive_blocked_count` ≥ truth, always.** Structural, not empirical: it sums `rto_cost` over
   blocked orders, while truth sums `y·rto_cost − (1−y)·margin`. Since `y ≤ 1` and `margin ≥ 0`,
   the dashboard figure can never understate. Asserted by `test_naive_metric_can_never_understate`.
2. **The naive metric is invariant to margin.** True net value changes sign across a plausible
   margin range; the reported figure does not move at all. This is the honest form of the project's
   headline — see [failures.md, Day 3](../../03-build/failures.md#2026-08-25--day-3).
3. **`ledger.py` is the only module in `eval/` allowed to read potential outcomes.**
   `test_estimators_never_touch_counterfactuals` checks the *source text* of `estimators.py` for
   latent column names and for imports of `ledger`/`sim.world`. A behavioural test would pass a
   leak that only fires on some code path, and still invalidate every published number.
4. **Every blocked order is accounted for**: `returns_averted + orders_suppressed == n_blocked`.
5. **Zero propensity gives zero weight, never NaN.** A deterministic policy assigns propensity 0 to
   the action it never takes; such an order carries no information and must contribute nothing
   rather than poisoning every downstream sum.
6. **No point estimate is reported without its interval.** Publishing the honest number bare would
   repeat the incumbent metric's central sin in a more sophisticated costume.

## Measured behaviour (n=50k, ε=10%)

| Method | Estimate | 95% CI | Error | Covers truth |
|---|---|---|---|---|
| **truth (oracle)** | **0.3646** | — | — | — |
| dm | 0.2903 | [0.2891, 0.2913] | −0.0743 | **no** |
| ips | 0.3811 | [0.3389, 0.4206] | +0.0166 | yes |
| snips | 0.3637 | [0.3309, 0.3963] | −0.0008 | yes |
| dr | 0.3653 | [0.3321, 0.3978] | +0.0007 | yes |

The direct method's interval is **30× narrower** than doubly-robust's and does not contain the
truth. Precise and wrong is the failure mode the demo exists to show.

**Rates converge before rupees.** Order value is lognormal, so `V(ship)` is heavy-tailed and its
estimate is far noisier than the RTO rate's. At ε=10% the false-positive rate lands within 0.1
points of truth while the net rupee figure still carries a ±14% interval. Asserted by
`test_rates_are_easier_to_estimate_than_rupees`; a merchant should be told which number to trust
first.

## What this module must never do

- **Never let `estimators.py` import from `ledger.py`'s oracle path.** The estimator's whole claim
  is that it works without counterfactuals.
- **Never recompute a propensity.** Use the logged value. A recomputed propensity reflects a later
  model, not the one that made the decision.
- **Never report DM as a candidate estimator.** It exists to be shown failing.
- **Never report a naive variant without its `description`.** The metric is only interesting
  alongside what it assumes; a bare number invites the reader to treat it as a measurement.
- **Never present the sign of `net_rupees` as a finding without the margin sweep.** It depends on an
  `ASSUMPTION`. The invariance is the finding; the sign is an illustration.

## Edge cases

| Case | Behaviour |
|---|---|
| No blocked orders | `false_positive_rate` returns 0.0 rather than dividing by zero |
| Policy with interventions | Decomposition is no longer exact; `net_rupees` is still computed directly from realised value |
| Log and population out of order | `oracle_ledger` reindexes by `order_id`; never assumes row alignment |
