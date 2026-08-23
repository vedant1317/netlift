# LLD — `eval/`

**Status:** `naive.py` + `ledger.py` implemented Day 3; `estimators.py` lands Day 4
**Depends on:** `sim/policies.py` (the decision log), `sim/world.py` (oracle only)

Turns a decision log into an answer to "did this policy make the merchant money?" — and, for the
oracle path, into the ground truth that off-policy estimators are scored against.

## Files

| File | Reads | Responsibility |
|---|---|---|
| `naive.py` | decision log | Reproduces the incumbent dashboard metric, in two readings |
| `ledger.py` | log **+ potential outcomes** | **ORACLE.** Exact four-number ledger; sensitivity analyses |
| `estimators.py` | decision log **only** | IPS / SNIPS / DR / contraction (Day 4) |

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
```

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
3. **`ledger.py` is the only module in `eval/` allowed to read potential outcomes.** When
   `estimators.py` lands on Day 4, a test must assert it consumes nothing but the log.
4. **Every blocked order is accounted for**: `returns_averted + orders_suppressed == n_blocked`.

## What this module must never do

- **Never let `estimators.py` import from `ledger.py`'s oracle path.** The estimator's whole claim
  is that it works without counterfactuals.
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
