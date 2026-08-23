# ADR-0006 — Exploration rate: 10%, and what it costs

- **Date:** 2026-08-29
- **Status:** Accepted
- **Deciders:** Vedant (solo)
- **Resolves:** [open question Q4](../../05-future/open-questions.md)

## Context

The exploration arm ships a randomised, logged fraction ε of the orders the policy would block. It
is the minimum intervention that restores overlap and makes the honest ledger computable at all
([causal-framing §5](../../01-methodology/causal-framing.md)). Since Day 6 it has a second
justification: without it, calibration on the blocked region cannot be *checked* at any price
([ADR-0005](0005-do-not-recalibrate-report-the-decision-band.md)).

Both justifications are about information. Neither says what ε should be, and ε is not free — some
of those orders come back, and the merchant pays the freight.

There is also an ethical dimension that deserves naming rather than burying. Exploration means
deliberately shipping orders the system believes are high-risk. That is a real cost imposed on a
real merchant, and it should be their decision, made with the number in front of them.

## What it costs, measured

Net rupees against shipping everything, five worlds, held-out orders:

| Margin | EV policy, ε=0 | EV policy, ε=10% | Exploration cost | As a share of the gain |
|---:|---:|---:|---:|---:|
| 10% | ₹194,638 | ₹174,434 | **₹20,204** | 10.4% |
| 20% | ₹29,639 | ₹25,474 | **₹4,165** | 14.1% |
| 30% | ₹4,833 | ₹3,919 | **₹914** | 18.9% |

And what it buys, from Day 4's estimator work — width of the 95% interval on the honest net figure:

| ε | Effective n | CI width | Covers truth |
|---:|---:|---:|---|
| 2% | 246 | ₹1,073,610 | yes |
| 5% | 555 | ₹608,529 | yes |
| 10% | 1,107 | ₹403,716 | yes |
| 20% | 2,210 | ₹298,845 | yes |

## Decision

**ε = 10% of would-block orders**, as the default.

At 10% the exploration arm costs about a tenth of the value the policy generates and delivers an
interval tight enough to act on. Below 5% the interval exceeds the entire size of the effect being
measured, which makes the measurement decorative. Above 20% the cost climbs while the interval
narrows only as `1/√n`.

Three commitments that come with it:

1. **ε is a merchant-facing setting with its cost displayed**, not a hidden constant. The
   dashboard states the rupee cost of the current setting.
2. **Exploration cost is charged to NetLift in every comparison**, never netted out. The F3 table
   reports both the ε=0 and ε=10% rows.
3. **Exploration only ever converts a block into a ship.** It never blocks an order the policy
   would have shipped. The harm from exploration falls on the merchant's freight bill, not on a
   customer who gets wrongly denied.

## Consequences

**Positive**
- The cost is a known, bounded, budgeted line item. The alternative is not "no cost" — it is an
  *unknown* cost: a false-positive rate that is silently expensive and structurally invisible.
- Point 3 makes the ethics tractable. The less adversarial action is the one being randomised.

**Negative**
- 10.4% of the gain at a 10% margin is real money, and it recurs for as long as measurement is
  wanted. This is not a one-off calibration cost.
- The cost share **rises as margins rise** (10.4% → 18.9%), because the value of the policy shrinks
  faster than the exploration cost does. High-margin merchants pay proportionally more for the same
  certainty, and at a 30% margin the honest recommendation may be not to run this at all — the
  policy is only worth ₹4,833 before exploration.
- Fixed ε is wasteful. Once the ledger has converged, the arm keeps paying for information already
  bought. A decaying or bandit-style ε is the obvious improvement and is out of scope here
  ([roadmap](../../05-future/roadmap.md)).

## Reversal condition

If the estimated ledger's interval is already tight enough for the merchant's decision, ε should
decay rather than persist. The trigger is the interval width falling below the size of the decision
it informs — at which point more exploration is buying precision nobody will act on.
