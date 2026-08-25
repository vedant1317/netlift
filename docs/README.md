# NetLift — documentation index

> **Everyone in this market ships a risk score. NetLift ships the *decision* — and the only honest
> measurement of whether that decision made the merchant money.**

Built for the **Razorpay AI Buildathon, Track 02 (Risk Manager)**. Solo build, 23 Aug – 5 Sep 2026.

## Read in this order

**Cold start (15 minutes, no code required):**

| # | Document | What you get |
|---|---|---|
| 1 | [Problem statement](00-problem/problem-statement.md) | The thesis: why the incumbent metric is structurally invalid |
| 2 | [Build status](03-build/status.md) | **The resume point** — done / in flight / next |
| 3 | [Gap analysis](00-problem/gap-analysis.md) | The six market gaps and which two we attack |

**To understand the method:**

| Document | What you get |
|---|---|
| [Causal framing](01-methodology/causal-framing.md) | Potential outcomes; why selective labels breaks the incumbent |
| [Estimators](01-methodology/estimators.md) | IPS / SNIPS / DR / contraction — and what each *cannot* tell you |
| [Simulator DGP](01-methodology/simulator-dgp.md) | The causal graph, and where every distribution came from |
| [Economics](01-methodology/economics.md) | The expected-value inequality and its parameters |
| [Evaluation protocol](01-methodology/evaluation-protocol.md) | What we measure, and what would falsify the thesis |
| [The feedback loop](01-methodology/feedback-loop.md) | What the incumbent metric does to a merchant over time |

**To change the code:**

| Document | What you get |
|---|---|
| [HLD](02-architecture/hld.md) | Components, data flow, key sequences |
| [LLD index](02-architecture/lld/) | Per-module contracts, invariants, edge cases |
| [Data model](02-architecture/data-model.md) | Every table and column, and why it exists |
| [ADRs](02-architecture/adr/README.md) | Eleven decisions: one superseded the same day, two failed gates, and three from the audit that corrected the gates' own numbers |

**To run it:**

| Document | What you get |
|---|---|
| **`uv run netlift verify`** | **Every claim, re-derived. ~8 min, no credentials.** |
| [Setup](04-operations/setup.md) | Clean clone → running |
| [Runbook](04-operations/runbook.md) | Regenerate every figure and number in the pitch |
| [Razorpay integration](04-operations/razorpay-integration.md) | What test mode does and does not expose |

**Where it goes next:** [roadmap](05-future/roadmap.md) · [cut log](05-future/cut-log.md) ·
[open questions](05-future/open-questions.md)

**The build itself:** [what broke and how I got out](03-build/failures.md) — one entry per build
day, including two pre-registered gates that failed and were honoured ·
[decisions log](03-build/decisions-log.md) · [video script](03-build/video-script.md)

## The 60-second version

Indian COD e-commerce loses money to **RTO** (return-to-origin): the customer refuses or cannot take
delivery, and the merchant eats freight both ways. Every product in the market — Razorpay's
Thirdwatch / Magic Checkout, GoKwik, Delhivery, Pragma — responds the same way: score the order for
risk, then block the risky ones.

The problem is how that gets *measured*. Razorpay's RTO Insights dashboard reports **"Cost Saved by
COD Intelligence"**, computed from **blocked** orders. But a blocked order never ships, so nobody
ever learns what it would have done. The metric silently counts every genuine customer you turned
away as an averted return. It cannot be wrong in the merchant's favour — it can only be inflated.

This is the **selective labels** problem, well studied in bail and lending and essentially unapplied
in Indian COD.

NetLift does three things nobody in this market does:

1. **Measures honestly.** A counterfactual evaluation harness — built *before* any model — with a
   randomised exploration arm and off-policy estimators, reporting four numbers: returns genuinely
   averted, genuine orders suppressed, contact spend, and net rupees.
2. **Decides in rupees, not risk tiers.** A ₹399 order and a ₹4,999 order at the same risk are
   *opposite* decisions. Per-order expected value, on calibrated probabilities.
3. **Contacts persuadables, not high-risk customers.** Uplift modelling over the intervention set,
   assigned under a contact budget.

## Documentation conventions

- **ADRs are immutable.** Once accepted, an ADR is never edited — supersede it with a new one that
  links back. The record of what we believed *at the time* is the point.
- **Sourced claims only.** Anything about a competitor or the market carries a URL and the date it
  was checked, plus a confidence level.
- **`status.md` is rewritten, never appended to.** It describes the present, not the history.
  History lives in `decisions-log.md` and `failures.md`.
- **LLD before code.** Written afterwards, an LLD just describes whatever happened to get built.
- **A figure in an ADR names the function that computes it.** Adopted 25 Aug, after an audit found
  that the address gate's published table existed only as string literals in the CLI. Prose is not
  a measurement. If it cannot be regenerated from a clean clone, it does not go in an ADR.
- **Every assertion of an absence needs a non-vacuity companion.** The same audit found a test
  cited in two documents as the enforcement mechanism for a decision, which asserted the
  disjointness of two sets that were disjoint by construction and so could never fail. A green
  test is evidence of nothing until you have seen it go red.
- **A falsification condition must be runnable today.** ADR-0008 shipped one qualified with
  "nothing in the current simulated world can trigger that". Made runnable, it contradicted the ADR
  that set it. A condition nothing can satisfy is a decoration, not accountability.
