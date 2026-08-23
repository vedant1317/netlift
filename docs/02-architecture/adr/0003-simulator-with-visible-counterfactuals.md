# ADR-0003 — Evaluate on a simulator with visible counterfactuals

- **Date:** 2026-08-24
- **Status:** Accepted
- **Deciders:** Vedant (solo)

## Context

The project claims that off-policy estimators can recover the true value of a blocking policy where
the incumbent "cost saved" metric cannot. That claim needs to be *demonstrated*, not asserted.

It cannot be demonstrated on real data. To show an estimator is unbiased you must compare its output
against the truth — and the truth here is *what a blocked order would have done*, which no
production system on earth records. That is the entire premise of the problem
([problem statement §4](../../00-problem/problem-statement.md)). Real data cannot validate the
instrument, because real data is missing exactly the quantity the instrument estimates.

There is also an obvious objection to pre-empt. "You made up your data" is the first thing a judge
will think when they see a synthetic dataset in a risk project, and they are usually right to think
it: a fraud detector trained and tested on data its author generated is measuring how well it
learned its own generator.

## Options considered

1. **Real data only** (Kaggle logistics sets, published base rates). Credible-sounding, but contains
   no counterfactuals and no logged propensities, so the estimators cannot be validated at all. We
   would be back to asserting honesty.
2. **Simulator only, un-grounded.** Fast, fully controllable, and indefensible — the parameters
   would be whatever makes the result look good.
3. **Simulator with marginals grounded in published data, ground truth visible, DGP published.**
   Then validate estimators against known truth, and separately report on real-derived data where
   truth is hidden.

## Decision

**Option 3**, with three commitments that convert the weakness into the argument:

1. **Marginals are grounded.** The realised COD RTO rate must match the published ~26% national
   figure and reproduce the 18–35% city spread, enforced by a test, not by inspection.
   Sources in [`data/priors.yaml`](../../../data/priors.yaml).
2. **Every un-grounded parameter is labelled `ASSUMPTION`** in the priors file. Roughly half of them
   are. Saying so is the point.
3. **The DGP is published in full** ([simulator-dgp.md](../../01-methodology/simulator-dgp.md)),
   including the structural equations. A reader can check that the generator does not encode the
   answer the model is supposed to find.

The framing in the pitch is: **the simulator is the instrument, not the evidence.** It is the
apparatus in which we prove the estimator works. Its role is exactly that of a calibration standard
— you do not measure the world with it, you check your instrument against it.

## The critical design constraint: coupled potential outcomes

Each order carries its outcome under *every* action. These must not be drawn independently. A single
uniform `u ~ U(0,1)` is drawn per order, and the outcome under action *a* is `u < p_a`.

This matters because independent draws would imply that a customer who refuses delivery when nudged
is unrelated to whether they refuse when not nudged — which is false, and would make treatment
effects trivially estimable in a way real data never is. The coupling encodes the realistic structure
where a determined refuser refuses under every action, and only the marginal cases move.

The coupling also lets the DGP express **sleeping dogs** — customers for whom being contacted
*increases* RTO probability (the call reminds them they no longer want it). That segment is real,
it is why uplift modelling beats propensity targeting, and a simpler generator could not represent
it.

## Consequences

**Positive**
- Estimator unbiasedness becomes a *test*, run in CI, not a claim in a slide.
- Known heterogeneous treatment effects mean the uplift model (P2) has a ground truth to be scored
  against — an honest negative result becomes possible.
- The "you made up your data" objection has a prepared, and stronger, answer.

**Negative**
- A simulator can only demonstrate that the estimator recovers truth *in worlds shaped like this
  one*. If real RTO dynamics violate the structural assumptions, the guarantee does not transfer.
  **Mitigated** by publishing the DGP so the assumptions are inspectable, and by a sensitivity run
  across parameter ranges rather than a single point estimate.
- Effort spent on realism has diminishing returns and is invisible in the demo. Time-boxed to Day 2.
- Risk of accidentally encoding the answer — e.g. making the latent that drives RTO trivially
  recoverable from the observed features. **Mitigated** by an explicit `LATENT_COLUMNS` set that
  models are forbidden to consume, enforced by a test.

## Reversal condition

If the realised marginals cannot be made to match the published base rates without contorting the
parameters, the grounding claim is false and must be dropped from the pitch — in which case the
simulator is presented purely as an estimator test-bed, with no claim to realism.
