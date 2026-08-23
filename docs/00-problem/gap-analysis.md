# Gap analysis

**Status:** stable · **Last updated:** 2026-08-23

Six gaps identified across the RTO category (see [market research](market-research.md) for evidence
and confidence levels). Ranked by *defensibility × judge impact × buildability in 13 days*.

## The six gaps

### Gap 1 — The headline metric is structurally invalid ⭐ **THE THESIS**

Razorpay's RTO Insights reports "Cost Saved by COD Intelligence", computed from **blocked** orders.
Blocked orders never ship, so their outcome is never observed. Every genuine customer suppressed is
counted as an averted return. The metric can only overstate.

- **Evidence:** High. The metric is named in Razorpay's own docs
  ([source](https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/)).
  The invalidity is a logical consequence, not an inference about their intentions.
- **Why it is the thesis:** Track 02 explicitly asks for *"honest metrics including false-positive
  cost"* — precisely the number this architecture cannot produce.
- **Attacking it:** **Yes — P0.** Counterfactual evaluation harness with randomised exploration and
  off-policy estimators.

### Gap 2 — Score → action is a dropdown, not an economic decision ⭐

Risk buckets discard order value. A ₹399 order and a ₹4,999 order at identical risk are opposite
decisions. Nobody ships a per-order threshold. And expected-value arithmetic needs a *calibrated*
probability, which buckets are not.

- **Evidence:** Medium-High. Bucket-and-action is documented across every vendor; the absence of
  value-dependent thresholds is an argument from absence.
- **Attacking it:** **Yes — P1.** Per-order EV threshold on isotonic-calibrated probabilities.

### Gap 3 — Interventions are fired, never selected

Confirmation contacts cost real money and get aimed at *high-risk* customers. The value is in
**persuadables** — those who RTO if left alone but convert if nudged. Contacting a certain refuser
and a certain acceptor both waste the spend. This is uplift modelling, not propensity scoring.

- **Evidence:** Medium. Vendors document confirmation flows triggered by risk; no vendor documents
  uplift or budget-constrained assignment.
- **Attacking it:** **Yes — P2.** T-learner + budget-constrained assignment. First major cut if behind.

### Gap 4 — No root-cause attribution

An RTO caused by a courier that never attempted delivery and one caused by a flaky buyer produce the
same response: block the buyer. Merchants ask which it was; the documented analytics surface does not
answer.

- **Evidence:** Low-Medium — argument from absence. **Must be phrased as "the documented surface does
  not include this", never as "Razorpay admits".**
- **Attacking it:** **Partially — P3.** Demo candy. First thing cut.

### Gap 5 — Address quality is absent from Razorpay's stack ⭐

Address quality is a top-two RTO cause, and Razorpay's own risk reasons cite address defects
("many symbols, gibberish, does not contain commas"). Yet no address verification, correction, or
deliverability check appears anywhere in the Magic Checkout feature set — while Pragma and GoKwik
sell exactly that.

Indian addresses are semi-structured prose: *"nr Shiv Mandir, opp Gupta General Store, bldg 4,
3rd flr"*. Regex and postal lookups fail on this. It is the one place in this project where an LLM
is genuinely the right tool rather than decoration.

- **Evidence:** Medium (absence from the feature list) + High (Razorpay's own docs name address
  defects as a risk reason — so they detect the symptom without offering the remedy).
- **Attacking it:** **Yes — P1.5.**

### Gap 6 — Cold start

A new merchant has no history, so a 300-parameter model has nothing to work with. Unaddressed across
the category.

- **Evidence:** Low — inferred.
- **Attacking it:** **No.** Interesting, but it dilutes the thesis and cannot be demonstrated
  convincingly in 13 days. Recorded in [open questions](../05-future/open-questions.md).

## Priority decision

| Gap | Pillar | Rationale |
|---|---|---|
| 1 — invalid metric | **P0** | The thesis. Highest evidence, directly answers the track brief, nobody else will build it |
| 2 — no economics | **P1** | Converts a classifier into a product with a P&L. Cheap to build once P0 exists |
| 5 — address quality | **P1.5** | Real gap, real LLM use, demonstrable in one screen |
| 3 — no uplift | **P2** | Strong idea, expensive to build and hard to demo. Cut if behind |
| 4 — no root cause | **P3** | Demo candy |
| 6 — cold start | — | Out of scope; documented |

### Why P1.5 sits above P2

The original ordering placed both LLM components last. That meant the *first* cut would leave an
**AI buildathon** entry with no LLM in it. Gap 5 is also the strongest standalone gap after 1 and 2,
and it is the only component that is both genuinely LLM-shaped and visible in a single screen.
Recorded as [ADR-0002](../02-architecture/adr/0002-llm-scope-address-parsing-only.md).

## What we are deliberately not doing

- **Not building a better risk classifier.** Thirdwatch has 300+ parameters and years of real data.
  Competing on AUC is a losing game and misses the point — the argument is that a better score does
  not fix a broken measurement.
- **Not claiming Razorpay's product is bad.** It is a reasonable v1 with a measurement flaw the whole
  category shares. The pitch says exactly that. Judges work there.
- **Not implying integration we do not have.** No RTO-scoring API exists in test mode; the README
  says so plainly.
