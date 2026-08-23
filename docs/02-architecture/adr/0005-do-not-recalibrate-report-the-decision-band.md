# ADR-0005 — Do not recalibrate. Report calibration in the decision band instead

- **Date:** 2026-08-28
- **Status:** Accepted
- **Supersedes:** [ADR-0004](0004-calibrate-on-the-ips-weighted-union.md)
- **Deciders:** Vedant (solo)

## Context

[ADR-0004](0004-calibrate-on-the-ips-weighted-union.md), written earlier the same day, compared four
ways of fitting a calibrator under selective labels and chose IPS-weighted isotonic. Its measurement
of the underlying problem was correct and stands: a model with **ECE 0.0068** on its own held-out
data has **ECE 0.1077** on the population it decides over, under-predicting risk by ~8 points.

Its conclusion was wrong, for an embarrassing reason. It compared calibration methods against each
other and **never tested the null hypothesis** — that recalibrating at all might not help.
[`causal-framing.md`](../../01-methodology/causal-framing.md) asserts calibration is "a precondition,
not a refinement", and I took that as settled rather than as something to measure.

## The measurement

Decision regret against an oracle policy that knows the true `p(RTO)`, at a 10% margin, averaged
over **five independent worlds** (mean ± sd):

| Method | Mean regret | Blocked-region bias |
|---|---:|---:|
| **Uncalibrated GBM score** | **−₹79,576** ± 14,596 | −0.0816 |
| Isotonic on natural sample | −₹106,469 ± 15,722 | −0.0453 |
| Isotonic on IPS-weighted union (ADR-0004's choice) | −₹112,051 ± 15,679 | −0.0289 |
| Platt on IPS-weighted union | −₹103,815 ± 12,909 | −0.0314 |

**Every calibration method reduces bias and increases regret.** Uncalibrated beats IPS-weighted
isotonic by ₹32,475 ± 11,246 — a stable 2.9σ difference, not split noise.

Two hypotheses were tested and rejected:

- **Resolution loss from isotonic's step function.** Rejected: Platt produces 16,784 distinct values
  against isotonic's 65 and still loses.
- **Variance in the correction from a small exploration arm.** Rejected: the penalty persists at
  ε=90% with 6,863 explored orders.

## The actual mechanism

Splitting by *true* `p(RTO)`, so the regions are method-independent:

| Region (by true p) | n | ECE uncalibrated | ECE calibrated | Change |
|---|---:|---:|---:|---:|
| Bulk (low risk) | 9,885 | 0.0588 | 0.0595 | +0.0007 |
| **Near the decision threshold** | 7,895 | **0.0449** | **0.0713** | **+0.0263** |
| Tail (high risk) | 2,202 | 0.1753 | 0.1524 | −0.0229 |

| | Uncalibrated | Calibrated |
|---|---:|---:|
| Decisions matching the oracle | 81.4% | 79.1% |
| …among near-threshold orders | **84.8%** | **79.6%** |

**Calibration fixes the region where the bias is, and damages the region where the decision is.**

The selection bias lives in the tail, because that is what the incumbent blocked. But an
expected-value rule fires where `p` crosses break-even — at a 10% margin, around **p = 0.30**, which
is in the bulk. IPS weighting pulls the fit toward the tail, and the fitted monotone function
repays that by distorting the bulk. The trade is real, measurable, and a net loss.

The `HistGradientBoostingClassifier` score is already a proper-scoring-rule estimate — it optimises
log loss — and is well calibrated where most orders are (ECE 0.0078 on the natural region). There is
little to gain there and a lot to disturb.

## Decision

1. **The EV policy consumes the model score directly.** No post-hoc recalibration is applied.
2. **Calibration is computed and reported as a diagnostic**, never as a transform. The
   under-prediction on blocked orders is a real property of the system and must be visible.
3. **Report `ece_decision_band`** — calibration error restricted to orders near break-even —
   alongside the regional figures. This is the number that predicts decision quality, and nobody
   reports it.
4. `Calibrator` is retained, exercised by tests, and **off by default**, with this ADR cited at the
   call site.

## Consequences

**Positive**
- Decisions are measurably better, by ₹32,475 per 60k orders against the previous choice.
- Produces the project's second transferable finding: **ECE is the wrong target for a decision
  system.** An aggregate calibration score, like the incumbent's "cost saved", averages over the
  region that matters. That is the same failure mode the whole project is about, met again in a
  respectable statistical costume.
- The exploration arm keeps both justifications — it is still the only way to *detect* the
  under-prediction, even though correcting it is not worthwhile.

**Negative**
- The deployed score is knowingly biased low on high-risk orders. It must be stated in the pitch,
  not buried: NetLift under-predicts risk on the orders it is most likely to block, and that bias is
  reported rather than silently corrected.
- The result is measured in one simulated world with one break-even region. If break-even sat in the
  tail (very thin margins), the trade would likely reverse. Recorded as
  [open question Q9](../../05-future/open-questions.md).

## Reversal condition

If the decision band moves into the tail — merchant margins thin enough that break-even exceeds
~0.5 — re-run the five-world regret comparison. Calibration is expected to win there, and this ADR
should be superseded rather than quietly ignored.
