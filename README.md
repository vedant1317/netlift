# NetLift

> **Everyone in the RTO market ships a risk score. NetLift ships the *decision* — and the only
> honest measurement of whether that decision made the merchant money.**

Razorpay AI Buildathon · **Track 02 (Risk Manager)** · solo build, 23 Aug – 5 Sep 2026

---

## What it solves

Indian COD e-commerce loses ~26% of COD orders to **RTO** — the parcel ships, comes back
undelivered, and the merchant eats freight both ways at roughly ₹180–240 an order.

Every product in this market responds the same way: score the order, block the risky ones. The
failure isn't the scoring. **It's the measurement.**

Razorpay's RTO Insights dashboard reports a metric called **"Cost Saved by COD Intelligence"**,
computed from the orders it **blocked**. But a blocked order never ships — so nobody ever learns
what it would have done. The metric counts every genuine customer you turned away as an averted
return. It cannot be wrong in the merchant's favour. It can only be inflated.

And the damage compounds: retraining happens on shipped orders only, so the model never sees the
good orders it wrongly blocked, never gets corrected, and grows more confident in blocking them.

This is the **selective labels** problem (Lakkaraju et al., KDD 2017) — well studied in bail and
lending, essentially unapplied in Indian COD.

Track 02 asks for *"honest metrics including false-positive cost."* That is precisely the number the
incumbent architecture cannot produce.

## The finding, in one table

At a contribution margin where blocking genuinely earns money, as the policy blocks more
(`uv run netlift bias-demo`):

| Block rate | True net value | Dashboard reports |
|---:|---:|---:|
| 1% | +₹38,819 | ₹268,796 |
| **11%** | **+₹103,991** ← true optimum | ₹1,385,399 |
| 25% | −₹6,041 | ₹3,244,596 |
| 45% | **−₹270,226** | ₹5,719,020 |

The reported figure never stops rising. `naive_saving` sums non-negative costs over the blocked
set, so blocking one more order can only increase it — **its maximum is "block everything", and it
has no interior optimum at all.**

That is a property of the metric's definition, not of this data. It holds for any population, base
rate, margin, or risk model.

So a merchant tuning against it isn't getting a noisy signal. They're getting one that points away
from the optimum without bound: from **+₹103,991 to −₹270,226**, destroying ₹374,217 of real value,
while the dashboard congratulates them with a **4.1× improvement**.

It may also explain why every vendor in this market converged on the same architecture. If your
success metric is maximised by blocking more, the product drifts toward blocking more. Nobody has
to decide that.

## What NetLift does differently

**1. It measures honestly.** A counterfactual evaluation harness — built *before* any model — with a
randomised, logged exploration arm and off-policy estimators (IPS / SNIPS / doubly-robust). It
reports four numbers no competitor can:

| returns genuinely averted | genuine orders suppressed | contact spend | **net ₹** |
|---|---|---|---|

From a decision log alone — no counterfactuals, because nobody has those — it recovers a
false-positive rate of **63.8% [61.2%, 66.7%]** against a true 62.7%. The obvious approach (fit a
model on shipped orders, predict on the blocked ones) returns an interval **27× narrower** that does
not contain the truth. Confident, and wrong.

**2. It decides in rupees, not risk tiers.** A ₹399 order and a ₹4,999 order at the same risk are
*opposite* decisions. NetLift computes per-order expected value on calibrated probabilities:

```
block when:  p(RTO) × rto_cost  >  (1 − p(RTO)) × contribution_margin
```

Output is an action with a rupee justification — *"shipping loses ₹142 in expectation; an ₹8
verification recovers ₹96 of it."*

**3. It reads the address.** Indian addresses are prose — *"nr Shiv Mandir, opp Gupta General Store,
bldg 4, 3rd flr"*. Razorpay's own risk reasons cite address defects, but no address verification
exists in the Magic Checkout feature set. This is the one place in the project where an LLM is
genuinely the right tool.

> **And it failed its own gate.** On day one we committed to dropping the address feature if it
> didn't improve the model. It didn't — **+0.0016 AUC, +₹508 ± 1,931 (0.3σ)** — so it is out of the
> risk model and stays only as explainability
> ([ADR-0007](docs/02-architecture/adr/0007-drop-address-features-from-the-model.md)). A
> pre-registered gate that fails and is honoured says more about the evaluation harness than a
> feature that quietly helps.

**4. It contacts persuadables, not high-risk customers.** Uplift modelling over the intervention set,
assigned under a contact budget. Contacting a certain refuser wastes ₹8; so does contacting a
certain acceptor.

> **This failed its gate too.** Uplift lost to propensity targeting with a well-chosen channel
> (4.38 vs 5.58 RTOs prevented per ₹100). An oracle with the true effects wins, so the structure is
> real and our model cannot reach it
> ([ADR-0008](docs/02-architecture/adr/0008-uplift-fails-its-gate.md)).
>
> The by-product is the most actionable finding here, and it needs no machine learning:
> **switching confirmation calls to WhatsApp at the same budget took propensity targeting from
> ₹128,425 to ₹355,139 — 2.8×.** A merchant should do that before buying anything.

## Honest scope

This project makes claims about measurement validity, so it had better be straight about its own:

- **The Razorpay integration is real but bounded.** Test mode gives genuine Orders, Payments,
  Webhooks and Payment Links, and the demo path runs against them. Razorpay exposes **no
  RTO-scoring API** — that surface is dashboard-only and read-only — so the logistics and NDR feed
  is simulated. We are not consuming a Thirdwatch API, and don't imply we are.
- **The evaluation runs on a simulator, deliberately.** You can only prove an estimator unbiased in
  a world where the counterfactual is visible. The simulator's marginals are grounded in published
  Indian logistics data ([sources](docs/00-problem/market-research.md)); every un-grounded parameter
  is labelled `ASSUMPTION` in [`data/priors.yaml`](data/priors.yaml). The causal structure is
  published in full in [the DGP doc](docs/01-methodology/simulator-dgp.md).
- **Some competitive claims are arguments from absence** — a capability isn't in the docs, so we
  infer it isn't there. Those are labelled as such in the research, and phrased that way in the
  pitch.
- **Neither external API has been called for real.** There was no `ANTHROPIC_API_KEY` and no
  Razorpay test key available during the build, so the LLM scorer ran on its deterministic fallback
  and the Razorpay path ran on recorded fixtures. Both are implemented and unit-tested — webhook
  signature verification is real HMAC and fully exercised offline — but neither has touched a live
  endpoint.

## Documentation

Full design record in [`docs/`](docs/README.md) — problem analysis, methodology, HLD/LLD,
architecture decision records, runbook, and roadmap. Start with
[the problem statement](docs/00-problem/problem-statement.md), then
[build status](docs/03-build/status.md).

## Quickstart

```bash
uv sync
cp .env.example .env     # optional: Razorpay test keys + LLM key
uv run netlift --help
```

Setup detail: [`docs/04-operations/setup.md`](docs/04-operations/setup.md).

## Status

Under active construction. See [`docs/03-build/status.md`](docs/03-build/status.md) for what
currently works.
