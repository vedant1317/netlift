# ADR-0008 — P2 fails its gate: uplift targeting is not deployed

- **Date:** 2026-09-01
- **Status:** Accepted
- **Deciders:** Vedant (solo)
- **Gate:** [lld/uplift.md](../lld/uplift.md), written before the code

## Context

P2's premise: every product in this market fires confirmation contacts at *high-risk* orders, and
that is the wrong target. Value lives in **persuadables** — and contacting a **sleeping dog** makes
things worse. The simulator has carried that structure since Day 2, with an 8% segment for whom
IVR *raises* p(RTO) by 0.162 against −0.120 for everyone else.

The gate, set in advance:

> **Metric:** incremental RTOs prevented per ₹100 of contact spend, held out, five worlds.
> **Baseline:** propensity targeting — contact the highest-risk orders until the budget is spent.
> If uplift does not beat it, P2 is reported as a negative result.

## What was measured

Five worlds, held-out orders, ₹1/order contact budget, 10% margin:

| Arm | Contacted | Spend | RTOs prevented | **Per ₹100** | Net ₹ |
|---|---:|---:|---:|---:|---:|
| Propensity + IVR *(what the market does)* | 2,498 | ₹19,987 | 380 | 1.90 | ₹128,425 |
| **Propensity + best channel** | 19,989 | ₹19,989 | 1,115 | **5.58** | ₹355,139 |
| **NetLift uplift** | 14,023 | ₹19,989 | 875 | **4.38** | ₹282,459 |
| Oracle uplift *(true effects)* | 18,376 | ₹19,989 | 1,252 | **6.26** | ₹399,572 |

**Gate result: FAILED**, by −1.20 RTOs per ₹100 (−11.3σ) and −₹72,680 net. Consistent at every
budget from ₹0.25 to ₹4.00 per order.

**But the oracle beats the baseline** by ₹44,433. So the structure is real and worth money; our
model cannot reach it.

## Why our model cannot reach it

The largest source of treatment heterogeneity is the sleeping-dog segment, and in the DGP
`is_sleeping_dog` is drawn as `Bernoulli(0.08)` **independent of every observable feature**. It is
therefore *unidentifiable by construction* — the T-learner predicts +0.089 uplift for orders whose
true IVR effect is −0.162, because nothing it can see distinguishes them.

The persuadability signal that *is* partly observable gives per-order uplift correlations of only
0.19–0.29 with truth. Enough to beat naive targeting; not enough to beat "send everyone the cheap
channel".

**That independence is an `ASSUMPTION` I made, and it is probably wrong about reality.** Real
behavioural segments leave traces — impulse buyers, customers with prior cancellations, particular
categories. Nothing in the market research says sleeping dogs are unpredictable; I simply drew them
that way because it was the simplest thing to write on Day 2.

**And I am not changing it now.** Retuning a DGP parameter after seeing which way it decides a gate
is precisely the failure this project exists to criticise. Same call as
[ADR-0007](0007-drop-address-features-from-the-model.md), for the same reason.

## Decision

1. **Uplift targeting is not deployed.** The gate was set in advance and it failed.
2. **P2 goes into the pitch as a negative result**, with the oracle row, because "the structure is
   worth ₹44k and our model captures none of it" is a more useful statement than either "uplift
   works" or silence.
3. **The channel-selection finding is kept and reported**, because it is real and independent of
   uplift: switching from IVR to WhatsApp at the same budget takes propensity targeting from
   ₹128,425 to ₹355,139 — **a 2.8× improvement from choosing a cheaper channel, with no model at
   all.** A merchant should do that before buying anything.
4. `uplift/` stays in the repo, tested, behind the failed gate — it is the evidence for this ADR and
   the reversal path.

## Consequences

**Positive**
- Two pre-registered gates have now failed and both were honoured
  ([ADR-0007](0007-drop-address-features-from-the-model.md) and this one). That is stronger evidence
  the evaluation harness is real than any passing result could be.
- The plan's own priority ordering is vindicated: P0 and P1 were marked "never cut" and delivered;
  P1.5 and P2 were marked cuttable and both failed. The method identified which parts were
  speculative *before* they were built.
- The ₹128k → ₹355k channel result is the most immediately actionable finding in the project and
  needs no machine learning whatsoever.

**Negative**
- Two of the four pillars are negative results. The demo has less to show. Mitigated by leading
  with it rather than burying it.
- The result is conditional on a DGP choice, exactly like ADR-0007. Both nulls are "we cannot settle
  this", not "this does not work" — and the writeup must not let them read as the latter.

## Reversal condition

Fit the T-learner where sleeping dogs are partially observable — a real pilot, or a DGP in which the
segment correlates with something visible. If uplift then beats propensity + best channel on
held-out data, supersede this ADR. Nothing in the current simulated world can trigger that.
