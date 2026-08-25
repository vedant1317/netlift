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

**Result: not falsified at any margin.** Net rupees against shipping everything, five worlds,
held-out orders, bucket threshold tuned on a validation split with "never block" in its search
space:

| Margin | Tuned bucket | NetLift EV | After exploration | Oracle EV | EV − bucket | 95% CI | Verdict |
|---:|---:|---:|---:|---:|---:|---|---|
| 10% | −₹6,255 | +₹186,307 | +₹167,665 | +₹333,694 | **+₹192,562** | [+175,615, +209,508] | **EV wins** (t(4)=31.55, p<0.0001) |
| 20% | −₹118 | +₹24,581 | +₹21,568 | +₹108,815 | **+₹24,698** | [+18,679, +30,718] | **EV wins** (t(4)=11.39, p=0.0003) |
| 30% | −₹196 | +₹4,999 | +₹4,687 | +₹43,135 | **+₹5,195** | [+1,717, +8,673] | **EV wins** (t(4)=4.15, p=0.014) |

NetLift captures **56% / 23% / 12%** of the lift an oracle with perfect knowledge could get. The
remainder is model quality, not the decision rule.

> **Recomputed 2026-08-25, and the 30% verdict changed.** It previously read *tie (1.2σ)* — the
> gate is now decided by a paired t-test ([ADR-0009](../02-architecture/adr/0009-paired-t-test-not-sigma.md))
> and, more importantly, [ADR-0010](../02-architecture/adr/0010-executable-address-gate.md) removed
> seven leaked oracle address columns that had been inflating between-world variance in both arms.
>
> The effect at 30% got **smaller** (₹7,011 → ₹5,195) while its interval got roughly **four times
> tighter**, so a real difference the old measurement could not resolve became detectable. Because
> a flipped verdict at n=5 is exactly the kind of claim that deserves scepticism, it was re-run at
> **n=10 worlds: +₹5,738, CI [+3,126, +8,350], t(9)=4.97, p=0.0008, with none of the ten worlds
> negative.**
>
> The honest reading is not "EV got better at fat margins". It is that ₹5k on a ₹43k oracle
> ceiling is a *small* edge which the earlier, noisier measurement was right to refuse to call —
> and which is now separable from zero. At a 30% margin almost nothing should be blocked, and that
> remains the substantive point.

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
| Propensity + IVR *(the market)* | 2,498 | 335 | 1.68 | ₹115,571 |
| **Propensity + best channel** | 19,989 | 1,116 | **5.58** | ₹355,108 |
| **NetLift uplift** | 13,940 | 872 | **4.36** | ₹278,492 |
| Oracle uplift | 18,380 | 1,253 | 6.27 | ₹399,424 |

**FAILED** by −1.221 per ₹100, 95% CI [−1.373, −1.070], t(4) = −22.36, **p < 0.0001** — consistently
from ₹0.25 to ₹4.00 per order. The oracle beats the baseline by ₹44,316, so the structure is real
and our model cannot reach it: the sleeping-dog segment is drawn independently of every observable
and is unidentifiable by construction
([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)).

> **Recomputed 2026-08-25.** The gate metric is unchanged to every digit after
> [ADR-0010](../02-architecture/adr/0010-executable-address-gate.md) removed seven leaked oracle
> features from `RiskModel` — at a ₹1/order budget the WhatsApp arms contact essentially everyone,
> so risk *ranking*, the only thing that model affects here, has nothing to do. Only the IVR
> baseline moved (₹128,425 → ₹115,571), which strengthens the channel-switching finding from 2.8×
> to **3.1×**. The statistic is now a paired t-test rather than the mislabelled "σ"
> ([ADR-0009](../02-architecture/adr/0009-paired-t-test-not-sigma.md)).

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
