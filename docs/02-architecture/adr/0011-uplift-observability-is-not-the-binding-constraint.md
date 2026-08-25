# ADR-0011 — ADR-0008's reversal condition, executed: observability is not the binding constraint

- **Date:** 2026-08-25
- **Status:** Accepted
- **Deciders:** Vedant (solo)
- **Amends:** [ADR-0008](0008-uplift-fails-its-gate.md) — its **verdict stands and is strengthened**;
  its *diagnosis* is corrected.
- **Depends on:** [ADR-0009](0009-paired-t-test-not-sigma.md)

## Context

[ADR-0008](0008-uplift-fails-its-gate.md) recorded that uplift targeting failed its pre-registered
gate, and named a cause:

> the dominant source of treatment heterogeneity is the sleeping-dog segment, and in the DGP
> `is_sleeping_dog` is drawn as `Bernoulli(0.08)` **independent of every observable feature**. It is
> therefore *unidentifiable by construction*.

and set a reversal condition it could not itself run:

> Fit the T-learner where sleeping dogs are partially observable — a real pilot, or a DGP in which
> the segment correlates with something visible. If uplift then beats propensity + best channel on
> held-out data, supersede this ADR. **Nothing in the current simulated world can trigger that.**

That last sentence was true and is the problem: a reversal condition nothing can trigger is not a
condition, it is a decoration. This ADR makes it executable — **without touching the shipped
world.**

`sim/world.py` gains an opt-in `sleeping_dog_observability` (λ). At λ=0 the world is **bit-identical
to before**: same fingerprint over a 20,000-order frame, same 8% marginal rate, no columns added.
Verified independently by hashing frames generated from `HEAD`'s module and the current one. At λ>0
the segment correlates with observable features while the marginal rate is held at 8%, so the sweep
varies *one* thing.

## What was measured

`eval/uplift_boundary.py`, 8 values of λ × 5 seeds, held out, ₹1/order budget, 10% margin. Metric
is the gate's own: RTOs prevented per ₹100, NetLift uplift minus propensity+best-channel.

| λ | uplift↔truth corr | gate difference | 95% CI | p | dogs contacted (uplift) | ₹/contact (uplift) | beats baseline |
|---:|---:|---:|---|---:|---:|---:|:--:|
| 0 | 0.074 | −1.221 | [−1.373, −1.070] | <0.0001 | 0.0798 | 1.436 | no |
| 1 | 0.057 | −1.260 | [−1.381, −1.139] | <0.0001 | 0.0806 | 1.435 | no |
| 2 | 0.070 | −1.256 | [−1.425, −1.086] | <0.0001 | 0.0796 | 1.440 | no |
| 4 | 0.127 | −1.150 | [−1.279, −1.021] | <0.0001 | 0.0730 | 1.433 | no |
| 6 | 0.168 | −1.064 | [−1.193, −0.934] | <0.0001 | 0.0687 | 1.425 | no |
| 8 | 0.189 | −1.030 | [−1.159, −0.900] | <0.0001 | 0.0660 | 1.425 | no |
| 12 | 0.215 | −0.977 | [−1.064, −0.889] | <0.0001 | 0.0631 | 1.422 | no |
| 16 | 0.227 | −0.958 | [−1.059, −0.858] | <0.0001 | 0.0624 | 1.428 | no |

Baseline dog-contact rate stays at ~0.080 throughout (it contacts everyone). The oracle's is 0.0023.

**The boundary is never reached.** Tripling identifiability — r from 0.074 to 0.227 — closes
**21.5%** of the gap and leaves the gate significantly negative at every λ, with p < 0.0001
throughout. ADR-0008's reversal condition, run as written, **does not trigger**.

The low-λ rows are non-monotonic (λ=1 and 2 sit slightly below λ=0). At n=5 that is noise, not
signal; the trend from λ=4 upward is clean and monotone.

### The mechanism, and why the stated diagnosis is wrong

The model *is* learning what ADR-0008 said it could not. Dog-contact rate falls monotonically from
0.0798 to 0.0624 as λ rises, so sleeping dogs do become identifiable, and the gate does improve.
Observability was a real constraint. **It was not the binding one.**

The column that never moves is **cost per contact**, pinned at ~₹1.43 across the entire sweep
against the baseline's ₹1.00. Under a fixed budget that is ~30% fewer contacts bought.

The oracle identifies the cause, because it is the same algorithm on the same budget with the same
worlds, differing only in prediction quality:

| Arm | uplift↔truth corr | ₹ per contact |
|---|---:|---:|
| Baseline (blanket WhatsApp) | — | 1.000 |
| **NetLift (noisy uplift)** | **0.074** | **1.436** |
| Oracle (true effects) | 1.000 | 1.088 |

With perfect predictions the assignment buys contacts at nearly the cheap-channel price. With noisy
ones it pays 32% more for the same ranking rule. That is **selection on noise**: the assignment ranks
(order, channel) pairs by predicted value-per-rupee, and expensive channels carry larger value
magnitudes, so estimation error inflates their predicted ratios more. The greedy then preferentially
buys exactly the pairs whose ratios were most overstated — a winner's curse over the channel grid.

The assignment itself is **not** defective. It ranks pairs, not orders-then-channels, which was the
2026-09-01 bug and is fixed; the oracle running it lands at ₹1.088. The defect is not in the
allocator but in feeding a greedy ratio-maximiser estimates too noisy to rank on.

So the honest diagnosis is structural, not informational: **at a budget where a ₹1 channel already
covers every order and the average treatment effect is positive, blanket coverage is a very strong
baseline.** Targeting can only win by avoiding the 8% who are harmed, and it must do so without
giving up positive-uplift contacts or paying more per contact. Our model does neither well enough,
and making the 8% *visible* does not fix the part it does badly.

## Decision

1. **ADR-0008's verdict stands: uplift targeting is not deployed.** It is now supported by a
   stronger result — not merely "it lost", but "it still loses when you hand it a world 3× more
   identifiable than the one it failed in."
2. **ADR-0008's diagnosis is corrected.** "Unidentifiable by construction" is a true statement about
   the DGP and an incomplete explanation of the failure. The binding constraint is cost efficiency
   under a cheap blanket baseline, which observability does not touch.
3. **The reversal condition is rewritten** to something a pilot can actually test — see below. The
   old one pointed at a variable that turns out not to decide the outcome.
4. **λ defaults to 0 and the shipped world is unchanged.** No DGP parameter was retuned; a new
   opt-in dimension was added and swept, which is the difference between a sensitivity analysis and
   moving the goalposts.

## Consequences

**Positive**
- A reversal condition that nothing could trigger is now a function call, and running it produced a
  result that contradicts the ADR that set it. That is the evaluation harness working on its own
  authors, which is the entire claim of this project.
- The finding is more useful to a merchant than the original null. "Uplift needs r ≥ X" would have
  been actionable but wrong. "Blanket contact on your cheapest effective channel is a very hard
  baseline to beat, and per-order targeting on noisy estimates will quietly buy your expensive
  channels" is actionable and true.
- It explains the project's most practical result — IVR → WhatsApp being worth **3.1×** with no
  model at all — as the same phenomenon rather than a coincidence. Channel price dominates.

**Negative**
- Three of the project's ADRs now carry corrections. The mitigation is that each correction was
  found by the method the project advocates, and none was found by a judge.
- The sweep tops out at λ=16 and r=0.227. It is possible the boundary exists further out; the
  honest claim is bounded — *not reached within the swept range* — and the table is published so a
  reader can see exactly how far it was pushed.
- λ has no natural units. It is a coupling strength in a logistic, so "λ=16" means nothing to a
  merchant; only the correlation column is interpretable, which is why the boundary is reported in
  correlation units too.

## Reversal condition

Superseding ADR-0008's, which pointed at the wrong variable:

Run the gate on a real pilot where **the cheapest effective channel does not already fit the
budget** — i.e. where blanket contact is infeasible and something must be chosen. That is the regime
in which targeting has a job to do, and it is a different question from identifiability. If uplift
beats propensity + best channel there, supersede ADR-0008 and this ADR.

Secondarily: if a T-learner ever reaches predicted-vs-true uplift correlation above ~0.5 on real
pilot data, re-run this sweep. Everything measured here lives below 0.23, and the extrapolation is
not safe.

Neither is testable in the current simulated world, which is stated rather than papered over.
