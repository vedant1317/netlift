# Evaluation protocol

**Status:** stable · **Last updated:** 2026-08-27 · **Reproduce with:** `uv run netlift bias-demo`

What this project measures, how, and — stated before the results — what would have proved it wrong.

## 1. The four numbers

| Number | Definition | Estimated by |
|---|---|---|
| **Returns genuinely averted** | blocked orders that truly would have RTO'd | `\|W\| · μ̂_Y` |
| **Genuine orders suppressed** | blocked orders that truly would have been delivered and paid | `\|W\| · (1 − μ̂_Y)` |
| **Contact spend** | rupees spent on interventions | observed directly |
| **Net ₹** | merchant profit vs shipping everything | `− \|W\| · μ̂_V` |

`W` is the set of orders the **base policy would block** — not the set the exploring policy actually
blocked. Those differ by exactly ε and answer different questions
([failures.md, Day 4](../03-build/failures.md#2026-08-26--day-4)).

Every figure is reported with a bootstrap 95% interval. Reporting the honest number bare would
repeat the incumbent metric's central sin in better clothes.

**Read rates before rupees.** Order value is lognormal, so `V(ship)` is heavy-tailed and its
estimate converges far more slowly than the RTO rate's. At ε=10% the false-positive rate lands
within 0.1 points of truth while the rupee figure still carries ±14%.

## 2. The central proposition

> **The dashboard metric has no interior maximum.**
>
> `naive_saving(π) = Σ_{i : π blocks i} rto_cost_i` is a sum of non-negative terms over the blocked
> set. Blocking a further order can only add a non-negative term, so the metric is monotone
> non-decreasing under any expansion of that set. Its argmax over all policies is therefore
> **block everything.**

This is a theorem about the metric's form, not an empirical claim about anyone's data. It does not
depend on the base rate, the margin, the risk model, or the simulator being realistic. It holds for
any population whatsoever.

The consequence is sharper than "the metric overstates." A metric that overstates by a constant is
still usable for ranking policies. This one **points the wrong way past the optimum**, without
bound.

### Measured (margin 10%, a regime where blocking genuinely earns money)

Canonical output of `uv run netlift bias-demo` at seed 20260905, n=60,000:

| Block rate | True net | Dashboard reports | Overstatement | False positives |
|---:|---:|---:|---:|---:|
| 1% | +₹38,819 | ₹268,796 | 6.9× | 55.3% |
| 5% | +₹79,193 | ₹741,408 | 9.4× | 58.1% |
| **11%** | **+₹103,991** ← true optimum | ₹1,385,399 | 13.3× | 60.0% |
| 18% | +₹71,680 | ₹2,269,847 | 31.7× | 62.7% |
| 25% | −₹6,041 | ₹3,244,596 | — | 64.6% |
| 35% | −₹113,639 | ₹4,508,715 | — | 66.3% |
| 45% | **−₹270,226** | ₹5,719,020 | — | 67.5% |

A merchant optimising the reported number is led from +₹103,991 to −₹270,226 — destroying
**₹374,217** of real value — while the dashboard congratulates them with a **4.1× improvement**.

Note the two columns disagree about *direction*, not merely magnitude. Between 11% and 45% the true
column falls by ₹374k while the reported column rises by ₹4.3M.

## 3. Falsification conditions, and what happened

These were committed to in the [problem statement §8](../00-problem/problem-statement.md) before
the results were known.

### F1 — "The naive metric is roughly right in realistic regimes"

If the gap were small across plausible block rates, the criticism would be uninteresting.

**Tested:** block rates from 2% to 45%, at both a loss-making margin (30%) and a profitable one
(10%).

**Result: not falsified.** No regime was found where the metric is close. The smallest overstatement
observed was **6.9×**, at a 1% block rate where the policy blocks only the very highest-risk orders —
and even there the false-positive rate is **55.3%**. By an 18% block rate the overstatement reaches
**31.7×**.

Asserted by `test_f1_no_regime_where_the_naive_metric_is_close`, which fails if any tested regime
drops below 4×. If that test ever passes a near-accurate regime, this claim comes out of the pitch.

### F2 — "The estimators cannot recover ground truth"

If doubly-robust estimation could not recover the oracle value in a world where truth is visible,
the harness would not work and nothing built on it could be trusted.

**Tested:** ε ∈ {2%, 5%, 10%, 20%}, five independent worlds, against the oracle ledger.

**Result: not falsified.** IPS, SNIPS and DR cover the truth at every exploration rate; intervals
narrow monotonically with ε; IPS error averages to ~0 across worlds. The direct method fails, as
predicted, and is retained in the demo for that reason.

### F3 — "Per-order expected value does not beat bucket thresholds"

If EV decisioning does not beat a tuned bucket threshold on net rupees, the second defect is real
but not worth fixing.

**Result: not falsified at thin margins; falsified at fat ones.** Net rupees against shipping
everything, five worlds, held-out orders, bucket threshold tuned on a validation split with
"never block" in its search space:

| Margin | Tuned bucket | NetLift EV | After exploration | Oracle EV | EV − bucket | Verdict |
|---:|---:|---:|---:|---:|---:|---|
| 10% | −₹20,699 | +₹194,638 | +₹174,434 | +₹333,694 | +₹215,337 ± 50,831 | **EV wins (4.2σ)** |
| 20% | −₹4,610 | +₹29,639 | +₹25,474 | +₹108,815 | +₹34,249 ± 7,992 | **EV wins (4.3σ)** |
| 30% | −₹2,178 | +₹4,833 | +₹3,919 | +₹43,135 | +₹7,011 ± 5,966 | tie (1.2σ) |

NetLift captures **58% / 27% / 11%** of the lift an oracle with perfect knowledge could get. The
remainder is model quality, not the decision rule.

**The honest reading is narrower than the top row suggests.** EV's advantage shrinks as margins
rise, because at a fat margin almost nothing should be blocked and both policies converge on
shipping everything. NetLift is worth most to thin-margin merchants; a 30%-margin merchant should
probably not run it at all, since the whole policy is worth ₹4,833 before exploration costs ₹914 of
it.

Reproduce: `uv run netlift decide --margin-rate 0.10`. The margin-comparison assertion is marked
`slow` because it requires full-scale populations — at n=15,000 the bucket tuner overfits and the
pattern reverses ([failures.md, Day 7](../03-build/failures.md#2026-08-29--day-7)).

### Why the bucket bar is worth roughly nothing

Not because it is badly tuned. Because it measures along nearly the wrong axis:

| | 5th pct | 95th pct | Spread |
|---|---:|---:|---:|
| Break-even p(RTO) | 0.111 | 0.594 | **0.483** |
| Model risk score | 0.154 | 0.342 | 0.188 |

Break-even varies **2.6× more than risk does**, because it tracks order value while RTO cost stays
flat at ₹180–240. A threshold on risk cannot see the variable that dominates the decision.

### P2 gate — "uplift targeting beats propensity targeting"

Set in [lld/uplift.md](../02-architecture/lld/uplift.md) before the code. Metric: RTOs prevented per
₹100 of contact spend, five worlds, held out, ₹1/order budget.

| Arm | Contacted | RTOs prevented | Per ₹100 | Net ₹ |
|---|---:|---:|---:|---:|
| Propensity + IVR *(the market)* | 2,498 | 380 | 1.90 | ₹128,425 |
| **Propensity + best channel** | 19,989 | 1,115 | **5.58** | ₹355,139 |
| **NetLift uplift** | 14,023 | 875 | **4.38** | ₹282,459 |
| Oracle uplift | 18,376 | 1,252 | 6.26 | ₹399,572 |

**FAILED** by −1.20 per ₹100 (−11.3σ), consistently from ₹0.25 to ₹4.00 per order. The oracle beats
the baseline by ₹44,433, so the structure is real and our model cannot reach it — the sleeping-dog
segment is drawn independently of every observable and is unidentifiable by construction
([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)).

**The finding that needs no model:** switching IVR → WhatsApp at the same budget takes propensity
targeting from ₹128,425 to ₹355,139. A 2.8× improvement from choosing a cheaper channel.

## 4. What we do not claim

- **Not** that blocking never works. §2 shows an 11% block rate earning +₹100k. The claim is about
  the metric, not the practice.
- **Not** that Razorpay's product is bad. The measurement flaw is category-wide, and the same
  monotonicity argument applies to every vendor that reports "orders blocked" as a saving.
- **Not** that the rupee figures transfer to any real merchant. They depend on `ASSUMPTION`-tagged
  parameters in [`priors.yaml`](../../data/priors.yaml). What transfers is §2's proposition, which
  is parameter-free.

## 5. Reproducing

```bash
uv run netlift bias-demo          # the frozen headline, fixed seed
uv run netlift estimators         # estimator validation table
uv run netlift incumbent          # ledger, margin sensitivity, false-positive floor
uv run pytest                     # every claim above is asserted somewhere
```

All of it runs with **no API credentials**, from a clean clone, at seed `20260905`.
