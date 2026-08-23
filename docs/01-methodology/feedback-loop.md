# The feedback loop

**Status:** stable · **Added:** 2026-09-05 · **Reproduce with:** `uv run netlift feedback-loop`
**Module:** `src/netlift/sim/generations.py`

What happens over repeated retraining cycles to a merchant using the incumbent architecture. This
earns a claim the [problem statement](../00-problem/problem-statement.md) has made since Day 1 and
never demonstrated — and corrects it, because the original claim was wrong about the mechanism.

## 1. The claim we made, and what we found

> **(b) The model degrades itself over time.** Retraining happens on shipped orders… The model
> never sees the good orders it wrongly blocked, receives no correction, and grows steadily more
> confident in blocking them. The bias compounds with each retraining cycle.
> — problem-statement.md §4.1, written Day 1

**That is not what happens.** Simulated over 8 retraining generations at an 18% block rate, with
labels observed only on shipped orders:

| | Generation 1 | Generation 8 |
|---|---:|---:|
| False-positive rate | 0.6455 | 0.6280 |
| AUC, all orders | 0.5863 | 0.6059 |
| AUC, blocked region | 0.5258 | 0.5436 |

The model gets **slightly better**, because each generation adds ~16,000 rows and the
data-volume effect outweighs the selection effect. Retraining on a rolling window instead of
accumulating history reverses the sign, but the magnitudes stay around ±0.01 — noise-adjacent.

**Why it barely happens here:** selection only truncates the feature space to the extent the model
can separate it. At AUC ≈ 0.59, "the top 18% by predicted risk" is a noisy slice scattered across
feature space, not a clean region. **A weak model cannot hurt itself much, because it cannot select
sharply.** The compounding-bias risk scales with model quality — which is a more interesting claim
than the one we made, and the opposite of reassuring for anyone whose model is good.

## 2. What actually destroys value: the operator

The dangerous loop is not the model quietly decaying. It is a human turning a dial against a metric
that **cannot tell them to stop**.

From [evaluation-protocol §2](evaluation-protocol.md): `naive_saving` is monotone in the blocked
set, so it has no interior optimum. An operator who raises the block rate whenever the reported
number improves will raise it **every single time**.

Simulated over 12 generations of 20,000 orders, ε=10%, 10% margin — one operator watching the
dashboard metric, another watching the honest ledger. Same model, same data, same merchant. **Only
the number on the screen differs.**

| | Dashboard-guided | Ledger-guided |
|---|---:|---:|
| Block-rate trajectory | 18% → **78%**, never reverses once | 18% → 24% → 20% → 15% → 10% → 6% → **2%** |
| Reported savings | ₹681,568 → ₹2,948,519 (**4.3×**) | ₹681,568 → ₹75,734 (**0.1×**) |
| True net, final generations | **−₹377,723** | **−₹26,450** |
| False-positive rate, final | 70.5% | 53.9% |

**₹351,273 destroyed**, purely from which number was on the screen.

### The detail that matters most

Look at the reported-savings row. The honest operator's number **falls by 90%** while it is getting
**14× better off**. A merchant judging the two approaches by the metric the industry ships would
conclude the honest one was a catastrophe and the ratcheting one was their best year.

This is not a subtle bias to correct for. Following the reported number and following the truth are
*anti-correlated* here.

### Where the optimum actually is

Measured directly, by holding the block rate fixed across generations:

| Fixed block rate | 2% | 5% | 8% | 11% | 15% | 20% | 30% |
|---|---:|---:|---:|---:|---:|---:|---:|
| True net | **−14,152** | −32,496 | −48,770 | −62,775 | −82,101 | −100,994 | −139,699 |

**Net is negative at every block rate** in this configuration, so the optimum is the floor. The
ledger-guided operator drives to 2–3% and finds it, using only a logged 10% exploration arm and no
access to ground truth.

*(This differs from [evaluation-protocol §2](evaluation-protocol.md), where the optimum is 11% and
positive. That sweep uses the incumbent replica scorer on a single population; this loop retrains a
different model on accumulated shipped-only data across generations. The demonstration does not
depend on where the optimum sits — only on one operator finding it and the other running away.)*

## 3. Why the honest operator settles rather than oscillating

`Operator` is a hill-climber with a step that shrinks on each direction reversal — standard, and
what any competent operator does with a dial. Without decay it oscillates in a 2-cycle around the
optimum, which would make the honest approach look worse than it is purely as an artefact of a
coarse dial.

The dashboard-guided operator never reverses in twelve generations, so its step never shrinks.
**It has nothing to converge to.**

The climb is relative to the *last move*, not to the sign of the improvement — getting that wrong
makes an operator run away in whichever direction it happens to start, regardless of the metric
([failures.md, 2026-09-05](../03-build/failures.md#2026-09-05--after-the-mvp)).

## 4. Limitations

- **The operator model is a caricature.** Real merchants do not adjust one dial monotonically on
  one number. But they do respond to the number they are shown, and the direction of that response
  is the point.
- **No drift.** Populations are i.i.d. across generations; real RTO has seasonality and courier
  drift, which would add noise in both arms.
- **Step size and decay are chosen, not derived.** The trajectory's *shape* is robust to them; the
  exact generation at which the dashboard operator passes any given block rate is not.
- **The honest operator needs volume.** At 10,000 orders per generation it oscillates around 22%,
  because generation-to-generation sampling noise is larger than the effect it is chasing. From
  20,000 upward it settles at 3–4%. That is a practical threshold worth knowing: below it, an
  honest metric is still *right* but too noisy to steer by. The dashboard-guided operator is
  unaffected — it is not steering, it is ratcheting.
- **The ledger-guided operator gets the honest estimate free.** In production it costs the
  exploration arm — 10–19% of the policy's gain ([ADR-0006](../02-architecture/adr/0006-exploration-rate.md)).
  That is already charged in the true-net column.

## 5. What this adds to the argument

The metric's monotonicity was previously a **static** result: at any fixed block rate, the reported
number is wrong in a predictable direction. This makes it **dynamic**: a merchant acting on it is
driven somewhere specific and bad, and told they are succeeding the whole way.

It also explains the market structure. If every vendor's success metric is maximised by blocking
more, every vendor's product drifts toward blocking more. **Nobody has to decide that.**
