# Open questions

Unresolved, each with **what evidence would resolve it**. A question without a resolution criterion
is just an anxiety.

## Research

**Q1. What does a merchant confirmation contact actually cost?**
Earlier research cited ₹5–10 from a Razorpay blog; that source is unverified.
*Resolves by:* finding the primary source, or pricing WhatsApp Business API / SMS / IVR rates
directly. *Until then:* the uplift analysis reports a sensitivity curve over contact cost rather
than a single number.

**Q2. Can Razorpay merchants assign more than one action per RTO risk tier?**
Carried over as a competitive claim; not found on the Features, Risk Report, or RTO Insights pages.
*Resolves by:* the COD-review-workflow / automated-actions documentation. *Until then:* **barred
from the pitch.**

**Q3. Does any published Indian COD dataset contain high-risk orders that were shipped anyway?**
This would let the harness run on real data with partial counterfactual visibility.
*Resolves by:* a dataset search. *Expected outcome:* no — and that absence is itself evidence for
the thesis, since it means nobody is collecting the data needed to measure false-positive cost.

## Method

**Q4. How much exploration is enough — and is it ethical?**
Deliberately shipping known-risky orders costs real money and is a real decision a merchant would
have to consent to. *Resolves by:* a variance analysis in the simulator — the smallest ε at which
the DR estimator's confidence interval is tight enough to be actionable. Gets its own ADR on Day 7.

**Q5. Does calibration survive the selection?** — **RESOLVED 2026-08-28.**
No, and the fix is not what I expected. The model is 16× worse calibrated on the blocked population
than on its own test set (ECE 0.0068 → 0.1077), under-predicting risk by ~8 points. But every
recalibration method tested *reduces that bias and worsens decisions*, because the bias sits in the
high-risk tail while the EV decision fires near break-even in the bulk. Resolved in
[ADR-0005](../02-architecture/adr/0005-do-not-recalibrate-report-the-decision-band.md); the
first attempt, [ADR-0004](../02-architecture/adr/0004-calibrate-on-the-ips-weighted-union.md), got
it wrong by never testing the null hypothesis.

**Q9. Does the no-recalibration result reverse for thin-margin merchants?** *(opened 2026-08-28)*
ADR-0005 was measured with break-even around p=0.30, which sits in the bulk of the risk
distribution. A merchant with very thin margins has a break-even in the tail — exactly where
recalibration helps. *Resolves by:* re-running the five-world regret comparison at margin rates
where break-even exceeds ~0.5. If calibration wins there, ADR-0005 needs a companion rather than a
correction, and the deployed system needs to choose per merchant.

**Q6. Does the uplift model have enough signal at this sample size?**
T-learners are data-hungry and the treatment effects here are small.
*Resolves by:* a power analysis before building it. If underpowered, report the honest negative
rather than a noisy positive.

## Product

**Q7. Cold start** — a new merchant has no history ([gap 6](../00-problem/gap-analysis.md)).
Out of scope; see [roadmap](roadmap.md).

**Q8. Who owns the decision when the model is uncertain?**
The demo auto-decides below a confidence threshold and escalates above it, but the threshold is
currently an assumption rather than a derived quantity.
