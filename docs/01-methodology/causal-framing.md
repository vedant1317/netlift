# Causal framing

**Status:** stable · **Last updated:** 2026-08-25

Why the incumbent metric cannot be repaired by better dashboarding, and what the minimum
intervention is that makes the honest number computable.

## 1. Notation

For order *i* and action *a* ∈ {`block`, `ship_cod`, `whatsapp`, `sms`, `ivr`, `prepaid_offer`}:

- `Yᵢ(a)` — the **potential outcome**: whether order *i* RTOs under action *a*.
- `Aᵢ` — the action the deployed policy actually took.
- `Yᵢ = Yᵢ(Aᵢ)` — the only outcome ever observed.

Every other `Yᵢ(a)` for `a ≠ Aᵢ` is a counterfactual, and is **never observed in production**. The
simulator is the one place both are visible, which is why it exists
([ADR-0003](../02-architecture/adr/0003-simulator-with-visible-counterfactuals.md)).

## 2. The value of a policy, in rupees

Blocking and shipping have asymmetric information requirements, and this asymmetry is the single
most useful structural fact in the whole project.

**Blocking has a known payoff.** Nothing ships, so there is no RTO cost and no revenue:

```
V(block) = 0
```

**Shipping has an unknown payoff**, because it depends on an outcome that has not happened yet:

```
V(ship) = (1 − Y(ship)) · margin  −  Y(ship) · rto_cost
```

So the value of a policy that chooses between blocking and shipping reduces to **one unknown
quantity**: `E[Y(ship) | x]` for the orders in question.

This is worth stating plainly because it bounds the entire estimation problem. We do not need to
estimate six counterfactuals per order. We need one, on the subset where the deployed policy chose
not to ship.

## 3. Why the incumbent metric is not merely imprecise

The dashboard metric is, in this notation:

```
naive_saving  =  Σ_{i : Aᵢ = block}  rto_cost
```

It assigns `Y(ship) = 1` to every blocked order. The true saving is:

```
true_saving  =  Σ_{i : Aᵢ = block}  [ Yᵢ(ship) · rto_cost  −  (1 − Yᵢ(ship)) · margin ]
                                       ╰── averted cost ──╯    ╰─ forgone margin ─╯
```

Two differences, and the second is the one nobody talks about:

1. Orders with `Yᵢ(ship) = 0` contribute **nothing** to the saving — yet the naive metric counts
   them at full `rto_cost`.
2. Those same orders contribute a **negative** term: the margin the merchant would have earned.
   The naive metric has no negative term at all.

The error is therefore **one-directional**. There is no input to `naive_saving` that could make it
too low. A policy that blocks everything maximises the reported saving and destroys the business.

### The compounding failure

Retraining uses orders with observed outcomes, i.e. `{i : Aᵢ = ship}`. But that set is selected by
the very policy being evaluated. Formally, the training distribution is `P(x | A = ship)`, not
`P(x)`. Good orders that were wrongly blocked never re-enter the training set, so the model receives
no correction on exactly the cases where it was wrong, and its confidence in blocking them grows
with each cycle.

This is the **selective labels** problem (Lakkaraju, Kleinberg, Leskovec, Ludwig & Mullainathan,
KDD 2017), studied in bail and lending, and — per [market research](../00-problem/market-research.md)
— essentially unapplied in Indian COD.

## 4. What is and is not identifiable

Under a deterministic blocking policy, `P(A = ship | x) ∈ {0, 1}`. For any order the policy blocks,
the probability of ever observing `Y(ship)` is exactly zero.

**No estimator can fix this.** It is not a variance problem or a modelling problem. The data
contains no information about the outcome of blocked orders, and no amount of analysis creates
information that was never collected. Extrapolating a model fitted on shipped orders into the
blocked region is an assumption about unobservables wearing the costume of a prediction.

The formal requirement is **overlap** (positivity):

```
P(A = ship | x)  >  0   for every x the policy might encounter
```

A deterministic policy violates it by construction.

## 5. The minimum intervention: a logged exploration arm

Restoring identifiability requires exactly one change to the deployed policy: **ship a small,
randomised, logged fraction of the orders it would otherwise block.**

```
π(ship | x)  =  ε        where the incumbent would block
π(ship | x)  =  1        where the incumbent would ship
```

Three properties matter, and all three are design requirements rather than nice-to-haves:

1. **Randomised** — the choice must not depend on anything unobserved. If a human overrides
   "obviously fine" orders, the arm is confounded and worthless.
2. **Logged at decision time** — `π(Aᵢ | xᵢ)` must be *stored*, never recomputed later. A
   recomputed propensity reflects the current model, not the one that made the decision, and
   silently invalidates every estimate built on it. This is recorded as an invariant in
   [`lld/sim.md`](../02-architecture/lld/sim.md).
3. **Small but non-zero.** ε trades money against certainty: too small and the estimates are too
   noisy to act on, too large and exploration costs more than it informs. Sizing it is
   [open question Q4](../05-future/open-questions.md) and gets its own ADR on Day 7.

With overlap restored, `E[Y(ship)]` on the blocked population becomes estimable by inverse
propensity weighting and its variants — see [estimators.md](estimators.md).

## 6. The honest cost of exploration

Exploration means deliberately shipping orders believed to be high-risk. Some come back. That is a
real cost borne by a real merchant, and the pitch states it as a line item rather than hiding it in
a footnote: it appears in the four-number ledger as its own column.

The argument for paying it is not that it is free. It is that **the alternative is not "no cost"
— it is "unknown cost"**: a false-positive rate that is silently expensive and structurally
invisible. Exploration converts an unbounded unknown loss into a small, measured, controllable one.

There is also an ethical dimension worth naming: the orders being shipped belong to customers the
system suspects. Shipping them is the *less* adversarial action — the harm of exploration falls on
the merchant's freight bill, not on wrongly denied customers. The false-positive framing of Track 02
points the same way.

## 7. Assumptions, and where they are fragile

| Assumption | Meaning | Fragility |
|---|---|---|
| **SUTVA** | One order's action doesn't affect another's outcome | Reasonable per-order; breaks under merchant-wide reputation effects |
| **Overlap** | `π(a\|x) > 0` for evaluated actions | Guaranteed *only* by the exploration arm. Without it, nothing below holds |
| **Unconfoundedness given logged π** | Randomisation is genuine | Holds by construction in simulation. In production, breaks the moment a human overrides the arm |
| **Correct propensity logging** | Stored π equals the π actually used | An engineering property, not a statistical one — and the easiest thing to get quietly wrong |
| **Stationarity** | The world doesn't shift between logging and evaluation | Weakest assumption here. The simulator has no temporal dynamics ([DGP §6](simulator-dgp.md)) |

The last row is the honest limitation: everything demonstrated in this project holds for a
stationary world. Real RTO has seasonality, courier drift, and festival spikes.

## 8. What this buys

Once `E[Y(ship) | blocked]` is estimable, the four-number ledger becomes computable:

| Number | Meaning |
|---|---|
| **Returns genuinely averted** | blocked orders that truly would have RTO'd |
| **Genuine orders suppressed** | blocked orders that truly would have been delivered and paid |
| **Contact spend** | rupees spent on interventions |
| **Net ₹** | the merchant's actual profit or loss from the policy |

The second number is the one the incumbent architecture cannot produce, and the one Track 02 asks
for by name.
