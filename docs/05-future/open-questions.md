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

**Q5. Does calibration survive the selection?**
Isotonic calibration fit on shipped-only data is calibrated *for shipped orders*, which is not the
population the policy decides over. *Resolves by:* comparing calibration on the exploration arm
(unbiased sample) against the shipped-only fit. If they diverge materially, calibration must be fit
on the exploration arm alone, at a cost in sample size. **This is the most likely place the project
is quietly wrong** — check it early on Day 6.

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
