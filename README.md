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

## What NetLift does differently

**1. It measures honestly.** A counterfactual evaluation harness — built *before* any model — with a
randomised, logged exploration arm and off-policy estimators (IPS / SNIPS / doubly-robust). It
reports four numbers no competitor can:

| returns genuinely averted | genuine orders suppressed | contact spend | **net ₹** |
|---|---|---|---|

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

**4. It contacts persuadables, not high-risk customers.** Uplift modelling over the intervention set,
assigned under a contact budget. Contacting a certain refuser wastes ₹8; so does contacting a
certain acceptor.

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
