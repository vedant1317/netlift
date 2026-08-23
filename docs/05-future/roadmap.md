# Roadmap

**Status:** written Day 12 · What a real deployment would need beyond this build.

## The honest starting point

Two of four pillars are negative results, and both nulls are *conditional on parameters we chose*
rather than verdicts. The roadmap is therefore mostly about **replacing assumptions with
measurements**, not about adding features.

## 1. A real merchant pilot — the only thing that settles anything

Everything here is measured in a simulator whose marginals are grounded in published base rates but
whose *causal* parameters are ours. Three of them decide the project's headline results:

| Parameter | Ours | Decides |
|---|---|---|
| `margin_rate` | 0.30 (ASSUMPTION) | Whether blocking is ever correct at all |
| Address defect penalty | `0.85^defects` | Whether an address scorer pays for itself ([ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md)) |
| Sleeping dogs drawn independently of observables | `Bernoulli(0.08)` | Whether uplift is learnable ([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)) |

A pilot needs: real orders, a **logged randomised exploration arm** (block→ship at ε≈10%), a
**randomised intervention pilot** across contact channels, and the merchant's true unit economics.
Three of those four are a config change; the exploration arm is a commercial conversation, and
[ADR-0006](../02-architecture/adr/0006-exploration-rate.md) prices it at 10–19% of the policy's gain.

**First thing to measure, before anything is built:** the correlation between observable address
defects and RTO on the merchant's own returns. Above ~0.10, address tooling pays. Ours is 0.058.

## 2. Decaying exploration

ε is fixed at 10% and keeps paying for information already bought. Once the ledger's interval is
narrower than the decision it informs, exploration should decay — a bandit-style schedule, or simply
step down when the confidence interval crosses a threshold. Recorded as the reversal condition in
ADR-0006.

## 3. Online learning from the exploration arm

The arm produces unbiased labels on the blocked region continuously. Nothing currently retrains on
them. Doing so would close the compounding-bias loop the project criticises — and would need the
propensity-logging invariant enforced at the storage layer, not just in code.

## 4. Root-cause attribution (P3, never built)

Cut on Day 12 as planned; it was always first to go. An RTO caused by a courier that never attempted
delivery and one caused by a flaky buyer produce the same response today. NDR remarks and courier
scan events would separate them — and would need a logistics integration that does not exist here
([gap 4](../00-problem/gap-analysis.md)).

## 5. Cold start (gap 6)

A new merchant has no history. Pooled priors across merchants, shrinking toward the pool until a
merchant has enough of their own data. Out of scope throughout; it would dilute the thesis and
cannot be demonstrated in a fortnight.

## 6. Distilling the LLM address scorer

Currently one API call per address, which is uneconomic per order at scale. Batch it, cache by
address hash (already done), and distil to a small local model. Only worth doing if §1's
correlation check says address quality matters for that merchant.

## 7. Production hardening

- **Persistence.** No database today, deliberately ([data-model.md](../02-architecture/data-model.md)).
  A real deployment needs the decision log durable, with `propensity` written at decision time and
  never recomputed — enforced by a column constraint, not a convention.
- **Temporal validity.** Everything assumes stationarity, the weakest assumption in the project
  ([causal-framing §7](../01-methodology/causal-framing.md)). Real RTO has seasonality, courier
  drift and festival spikes.
- **Human review.** The demo auto-decides everywhere. A real system needs an escalation threshold
  and an audit trail; the threshold is currently an assumption
  ([Q8](open-questions.md)).
