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
| `stats.py` | per-world differences | **The paired test every gate is decided by.** No I/O, no domain knowledge |
| `compare.py` | scenarios | F3: per-order EV vs a tuned bucket threshold |
| `uplift_compare.py` | scenarios **+ true effects** | **ORACLE.** The ADR-0008 gate |
| `address_gate.py` | scenarios **+ true defect flags** | **ORACLE.** The ADR-0007/0010 gate |
| `uplift_boundary.py` | alternative worlds | Sensitivity sweep behind ADR-0008's reversal condition |

**The distinction between rows two and three is the whole design.** `ledger.py` may read
counterfactuals because it is the answer key. `estimators.py` may not, because it is the thing
being tested. Production has no counterfactuals at all — that is the problem the project exists to
address.

## `stats.py` — one statistic, used by every gate

Every gate here compares two arms across `n` independent worlds and asks whether the per-world
difference is distinguishable from zero. World seed is the pairing, so the statistic is a **paired
t-test**, and there is exactly one implementation of it.

```python
paired_difference(a, b, *, alpha=0.05) -> PairedDifference   # a - b, per world
paired_difference_of(diff, *, alpha=0.05) -> PairedDifference
# fields: n, mean, sd (ddof=1), se, t, df, p_value, ci_low, ci_high, alpha, differences
# derived: significant, favours_a, critical_t, cohens_d, verdict(a, b), summary()
```

**Invariants**

- A gate passes iff `significant and favours_a`. Significance alone is not a pass — a significant
  *loss* satisfied the old threshold by accident of sign.
- `sd` is the **sample** sd (`ddof=1`) and `se = sd / sqrt(n)`. Both matter; see ADR-0009.
- Degenerate input **raises**. `n < 2`, non-finite differences, and zero variance across worlds all
  raise `ValueError`. The predecessor returned `float("inf")` on zero variance, which passed any
  threshold — so identical worlds read as overwhelming evidence rather than as a seeding bug.
- The name `sigma` is not offered, deliberately. It was the ambiguous label that let an effect size
  be read as a significance level for four gates.
- `critical_t` is a property, not the constant 2.0. At n=5 it is **2.776**; the old threshold of
  2.0 corresponded to p = 0.116.

**What it must never do.** Know anything about rupees, RTOs, orders or arms. It takes a vector of
differences and returns a test. Every gate-specific meaning lives in the caller.

## `address_gate.py` — the ADR-0007 gate, made executable

Four arms over one held-out split: `none` (which is literally `models.risk.FEATURES`, so the
baseline is not a construction built for this gate), `defect_count`, `scorer`, `oracle_flags`.
Reports held-out AUC and decision value in net rupees, each with its paired test.

`blast_radius_auc` / `blast_radius_value` are signed `oracle_flags - none`, so a positive mean is
**what honouring ADR-0007 costs** — the price of not using the simulator's own labels.

**Why it exists.** Until 2026-08-25 this gate's published numbers were string literals in `cli.py`
that no code computed, while `artifacts.py` named that command as the thing reproducing them. See
[ADR-0010](../adr/0010-executable-address-gate.md).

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
