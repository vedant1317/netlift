# Problem statement

**Status:** stable · **Last updated:** 2026-08-23

## 1. The track brief

Razorpay AI Buildathon, **Track 02 — Risk Manager**. The track invites risk- and ML-minded builders,
and sets an explicit bar: *"honest metrics including false-positive cost."*

That phrase is the whole reason this project exists. As set out below, **it is a number the
incumbent architecture cannot produce** — not because nobody has bothered, but because the way the
system collects data destroys the information needed to compute it.

## 2. The domain problem: RTO in Indian COD

In Indian e-commerce, **Return To Origin (RTO)** is an order that ships and comes back undelivered —
the customer refuses it, is unreachable, or the address fails. The merchant pays freight in both
directions and earns nothing.

The scale, from sourced industry data (see [market research](market-research.md) for citations and
confidence levels):

| Quantity | Value | Source confidence |
|---|---|---|
| RTO rate on COD orders | ~26% national average; 28–35% commonly cited | High — multiple independent sources |
| RTO rate on prepaid orders | <2% to 4–8% | High |
| Geographic spread | 18% (Vadodara) to 35% (Patna) | Medium — single report |
| Cost of one RTO'd COD order | ₹180–250 all-in | Medium — trade sources, not audited |

COD is not optional in this market — it is a large share of order volume — so a merchant cannot
simply refuse it. The RTO loss is a direct subtraction from contribution margin.

## 3. What the market currently does

Every serious product in this space converges on **the same architecture**: score the order for
risk, bucket the score, and attach an action to each bucket — usually *block COD*.

- **Razorpay Thirdwatch / Magic Checkout** — 300+ parameters, a risky/safe determination, COD
  disabled for risky orders, plus manual review.
- **GoKwik, Delhivery, Pragma** — the same shape with different signal counts and score ranges.

This is a reasonable v1. The failure is not in the scoring. **It is in the measurement.**

## 4. The core defect: the incumbent metric is structurally invalid

Razorpay's RTO Insights dashboard reports a headline metric named
**"Cost Saved by COD Intelligence"**, derived from the orders the system **blocked**
([source](https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/), checked
2026-08-23).

Here is the problem, stated as plainly as it can be:

> **A blocked order never ships. So nobody ever observes what it would have done.**

The metric assigns every blocked order the value of an averted RTO. But the blocked set contains
two kinds of order:

1. Orders that genuinely would have RTO'd — blocking these saved real money.
2. Orders from genuine customers that would have been delivered and paid for — blocking these
   **destroyed** margin.

The dashboard cannot distinguish them, because the act of blocking is what erased the evidence. The
metric therefore has a one-directional error: it **can only overstate**. There is no input to it
that would ever make it too low.

### 4.1 Three consequences

**(a) The reported saving is inflated by exactly the number of genuine customers suppressed.**
The bigger the false-positive rate, the *better* the dashboard looks. The metric moves the wrong way
against the thing you most want to control.

**(b) The feedback loop drives the policy somewhere bad.** Retraining happens on shipped orders,
because only shipped orders have outcomes — and shipped orders are precisely the ones the current
policy *chose not to block*.

> **Corrected 2026-09-05.** This originally read "the model grows steadily more confident in
> blocking them, and the bias compounds with each retraining cycle." **We simulated it, and that is
> not what happens** — the model barely moves (±0.01 AUC over eight generations), because selection
> only truncates the feature space to the extent the model can separate it, and a weak model cannot
> select sharply.
>
> The real damage is done by the **operator**. Because the reported metric is monotone in the
> blocked set, a merchant who raises the block rate whenever the number improves will raise it
> every time. Simulated over 12 generations: the block rate ratchets **18% → 78%**, reported savings
> rise **4.3×**, and true value falls to **−₹377,723** — against −₹26,450 for the same operator
> watching an honest ledger. **₹351,273 destroyed by which number was on the screen.**
>
> Full result: [feedback-loop.md](../01-methodology/feedback-loop.md). The original claim was about
> the model; the truth is about the dial, and it is worse.

**(c) False-positive cost is not merely unmeasured — it is unmeasurable.** No amount of better
dashboarding fixes this. The information does not exist in the data the system collects.

### 4.2 This is a named, studied problem

This is the **selective labels** problem — outcomes are observed only for the subset that a prior
decision let through. It is well studied in bail decisions and credit lending
(Lakkaraju, Kleinberg, Leskovec, Ludwig, Mullainathan, *The Selective Labels Problem*, KDD 2017) and
is, as far as the [market research](market-research.md) could establish, **essentially unapplied in
Indian COD risk**.

The literature also supplies the fix: you cannot recover the counterfactual from observational data
alone, but you *can* recover it if the deployed policy **randomises a small, logged fraction of its
decisions**. That single design change turns an unanswerable question into an estimable one.

## 5. The second defect: risk is not a decision

Even granting a perfect risk score, the incumbent design makes a category error. It maps a risk
bucket to an action. But blocking is only correct when the expected loss from shipping exceeds the
expected gain:

```
p(RTO) × (forward freight + reverse freight + handling + damage)  >  (1 − p(RTO)) × contribution_margin
```

Both sides are **rupee quantities**, and the right-hand side varies enormously across a catalogue. A
₹399 order at 25% risk and a ₹4,999 order at 25% risk are **opposite decisions** — and every product
on the market treats them identically, because bucketing discards the order value.

A corollary that the market also misses: this arithmetic requires a **calibrated probability**. A
red/amber/green bucket is uncalibrated by construction — "high risk" is not a number you can
multiply by rupees. Calibration is therefore not a refinement here; it is a precondition.

## 6. The third defect: interventions are fired, not chosen

Confirmation calls and messages cost roughly ₹5–10 per contact. Products in this market fire them at
*high-risk* orders. Two problems:

- On a ₹350 order, a few contact attempts can cost more than the RTO they prevent. Nobody applies a
  budget.
- High risk is the wrong target anyway. Contacting a customer who was always going to refuse wastes
  the money; so does contacting one who was always going to accept. The value is concentrated in
  **persuadables** — those who RTO if left alone but convert if nudged.

That is **uplift modelling**, not propensity scoring, and no product in this market appears to do it.

## 7. What NetLift is

An RTO decision engine that produces **rupee-denominated decisions** and can **prove its own lift**.

> Everyone ships a risk score. NetLift ships the *decision* — and the only honest measurement of
> whether that decision made the merchant money.

Four components, in priority order (see [gap analysis](gap-analysis.md) for why these four):

| | Component | Answers |
|---|---|---|
| **P0** | Counterfactual evaluation harness | "Did this policy actually make money?" — built *before* any model |
| **P1** | Margin-aware decisioning on calibrated probabilities | "Is blocking *this* order worth it in rupees?" |
| **P1.5** | LLM address deliverability scorer | "Is this address even deliverable?" |
| **P2** | Uplift-based intervention assignment | "Who is worth spending ₹8 to contact?" |

The headline output is a four-number ledger no competitor can produce:
**returns genuinely averted · genuine orders suppressed · contact spend · net rupees.**

## 8. What would prove this thesis wrong

Stated up front, because a thesis that cannot fail is not a thesis. See
[evaluation protocol](../01-methodology/evaluation-protocol.md) for the operational version.

- If the naive "cost saved" metric turns out to be close to the true value under realistic
  false-positive rates, the central claim is uninteresting. *(Testable in the simulator: it depends
  on the block rate and the base rate. If the gap is small across the plausible parameter range, we
  say so.)*
- If the doubly-robust estimator cannot recover known ground truth in a simulated world where truth
  is visible, the harness does not work and nothing built on it can be trusted.
- If per-order expected-value decisioning does not beat bucket thresholds on net rupees, the second
  defect is real but not worth fixing.

## 9. Scope boundaries

- **Merchant-side and defensive.** This reduces wrongful denial of genuine customers. There is no
  offence capability here.
- **Razorpay integration is honest about its limits.** Test mode gives real Orders, Payments and
  Webhooks; it exposes **no RTO-scoring API** — that surface is dashboard-only and read-only. The
  logistics/NDR feed is therefore simulated. See
  [razorpay-integration.md](../04-operations/razorpay-integration.md).
- **Not a shipped product.** A 13-day solo build. The
  [roadmap](../05-future/roadmap.md) states what a real deployment would additionally require.
