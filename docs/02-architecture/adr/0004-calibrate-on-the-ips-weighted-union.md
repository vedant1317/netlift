# ADR-0004 — Calibrate on the IPS-weighted union, not on either sample alone

- **Date:** 2026-08-28
- **Status:** **SUPERSEDED by [ADR-0005](0005-do-not-recalibrate-report-the-decision-band.md)** (same day). The measurement below is sound; the conclusion is not, because it never tested whether calibrating *at all* helps.
- **Deciders:** Vedant (solo)
- **Resolves:** [open question Q5](../../05-future/open-questions.md), flagged on Day 1 as the most
  likely place this project is quietly wrong

## Context

Per-order expected value requires a **calibrated** probability — `p(RTO) × rto_cost` is meaningless
if `p` is not a probability ([economics.md](../../01-methodology/economics.md)). Calibration is
therefore load-bearing here, not a refinement.

But the training data is selectively labelled. Only shipped orders have outcomes, and shipped orders
are the ones the incumbent policy chose not to block. A calibrator fitted on them is calibrated for
*that* population, which is not the population the policy decides over.

Q5 asked whether this is a real problem or a theoretical worry. It is real, and worse than expected.

## The measurement

Model: `HistGradientBoostingClassifier` on observed features, trained on naturally-shipped orders —
what an actual deployment would have. Exploration arm at ε=10%, n=80,000 live orders.

| | ECE |
|---|---|
| Held-out **naturally-shipped** orders (the model's own test set) | **0.0068** |
| **Exploration arm** — an unbiased sample of the blocked population | **0.1077** |

A model that looks essentially perfectly calibrated on its own held-out data is **16× worse** on the
population where it makes decisions. The error is systematic, not noisy: it **under-predicts risk by
~8 points in every decile** of the blocked population.

This is the same failure the project criticises, wearing a different hat. And note the trap:
population-weighted ECE for this model is **0.027**, because 90% of orders are in the easy region.
**A single headline calibration number hides the failure completely** — reporting it would repeat
the incumbent metric's sin in a more respectable costume.

## Options considered

Evaluated by *decision regret* against an oracle policy that knows the true `p(RTO)`, at a 10%
margin where blocking genuinely earns money (break-even p = 0.299, 31.2% of orders genuinely above
it):

| Option | Blocks | Value | Regret vs oracle |
|---|---:|---:|---:|
| Oracle (true p) | 31.0% | ₹991,786 | — |
| Ship everything | 0% | ₹735,122 | −₹256,664 |
| **A** — train and calibrate on naturally-shipped (what a deployment does) | 27.4% | ₹859,646 | −₹132,140 |
| **B** — calibrate on the exploration arm only | **51.7%** | ₹844,389 | −₹147,397 |
| **C** — IPS-weighted training *and* calibration | 28.0% | ₹845,021 | −₹146,765 |
| **D** — train on naturally-shipped, **calibrate on the IPS-weighted union** | **31.1%** | **₹881,042** | **−₹110,744** |

**Option B is the obvious fix and it is worse than doing nothing.** Calibrating only on the
exploration arm removes the bias on blocked orders exactly (+0.0002) but inflates predictions
everywhere else, because the arm contains only high-risk orders. It over-blocks by 20 points and
loses more value than the naive approach it was meant to repair.

**Option C** fails for a different reason: IPS weights of 1/ε = 10 on 1,472 orders give the model a
low effective sample size in exactly the region that matters, so it overfits there.

## Decision

**Option D.** Train the risk model on all shipped orders, and fit isotonic calibration on the
**IPS-weighted union** — naturally-shipped orders at weight 1, explored orders at weight 1/ε.

The weighting makes the calibration sample represent the *decision* population rather than the
*observed* population, without discarding the 45× larger natural sample. It recovers the oracle's
block rate to within 0.1 points and has the lowest regret of every option tested.

**Reporting requirement, and it is part of the decision:** ECE is reported **separately for the
naturally-shipped region, the blocked region, and the IPS-weighted population** — never as a single
number. A single figure is dominated by the easy region and conceals precisely the failure that
motivated this ADR.

## Consequences

**Positive**
- Calibration targets the population the policy acts on, using all available data.
- Gives the exploration arm a **second, independent justification**: it is not only how the ledger
  becomes measurable, it is the only way calibration can be checked at all. Without it there is no
  unbiased sample of the blocked region and this ADR could not have been written.
- Region-wise ECE reporting makes the failure mode visible rather than averaged away.

**Negative**
- Still leaves ~43% of the available lift on the table (regret −₹110,744 against −₹256,664
  available). The residual is model quality, not calibration — the replica's AUC ceiling is 0.677
  because RTO is genuinely stochastic. Stated in the pitch rather than hidden.
- IPS weights add variance to the calibration fit. Acceptable at ε=10%; at ε=2% the effective
  sample size in the blocked region drops below the point where isotonic is stable.
- Introduces a dependency on ε being logged correctly. Already an invariant
  ([causal-framing §5](../../01-methodology/causal-framing.md)), now load-bearing twice over.

## Reversal condition

If the exploration arm is too small for the IPS-weighted fit to be stable (effective sample size in
the blocked region below ~200), fall back to **option A** and state the resulting bias explicitly as
a known under-prediction, rather than using option B — which measures better on the blocked region
and decides worse.
