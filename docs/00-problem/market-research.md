# Market research

**Status:** living · **Last updated:** 2026-08-23 · **All claims checked:** 2026-08-23

## How to read this file

Every claim carries a source URL, the date it was checked, and a confidence level. Judges will
spot-check. An unsourced claim here is a liability, not an asset.

| Confidence | Meaning |
|---|---|
| **High** | Stated directly in vendor documentation or corroborated by 2+ independent sources |
| **Medium** | Single credible source, or trade press; plausible but not audited |
| **Low** | Inferred, or from a source with an incentive to overstate |
| **UNVERIFIED** | Carried over from earlier research and **not yet confirmed against a primary source — must not be used in the pitch until confirmed or dropped** |

## 1. Market size and base rates

| Claim | Value | Source | Confidence |
|---|---|---|---|
| RTO rate on COD orders, India | ~26% of non-prepaid orders returned | [Shipway "ShipNotes" report via MediaBrief](https://mediabrief.com/shipnotes-reveals-26-rto-rate-on-cod-orders-across-india/) | High — corroborated below |
| RTO rate, general range | 20–25% typical, 30–40% in some areas | [Shipway blog](https://blog.shipway.com/how-to-effectively-reduce-e-commerce-rto/) | Medium |
| RTO rate, COD vs prepaid | 28–35% COD vs 4–8% prepaid | [Pragma](https://www.bepragma.ai/blogs/rto-rates-kpi) | Medium — vendor with an incentive |
| Prepaid return rate | <2% | [MediaBrief / ShipNotes](https://mediabrief.com/shipnotes-reveals-26-rto-rate-on-cod-orders-across-india/) | Medium |
| Geographic spread | Vadodara 18% (lowest) → Patna 35% (highest) | [MediaBrief / ShipNotes](https://mediabrief.com/shipnotes-reveals-26-rto-rate-on-cod-orders-across-india/) | Medium — single report |
| Cost of one RTO'd COD order | ₹180–240 (forward + reverse + processing) | [Pragma](https://www.bepragma.ai/blogs/how-to-reduce-rto-in-indian-e-commerce-without-hurting-cod-orders) | Medium |
| Cost on a ₹1,000 COD order | ₹200–250 lost, zero revenue | [Pragma](https://www.bepragma.ai/blogs/rto-rates-kpi) | Medium |
| Fraud + RTO share of orders | 4–5% of all orders; >$5B global loss | [Razorpay blog](https://razorpay.com/blog/thirdwatch-acquisition-rto-fraud-ecommerce/) | Low — vendor framing, and conflates fraud with RTO |

**Note the tension:** the "4–5% of all orders" figure from Razorpay's acquisition announcement is an
order of magnitude below the 26% COD RTO rate from logistics reports. They are measuring different
things (fraud-flavoured RTO across all orders vs. all RTO on COD orders). We use the logistics
figures for base rates and cite the Razorpay figure only as context. This discrepancy is itself
worth a sentence in the pitch — it shows the market does not agree on the size of its own problem.

## 2. Razorpay Thirdwatch / Magic Checkout

| Claim | Detail | Source | Confidence |
|---|---|---|---|
| Acquisition | **August 2019** (a widely repeated "2020" is wrong — corrected 2026-08-23) | [Razorpay announcement](https://razorpay.com/blog/thirdwatch-acquisition-rto-fraud-ecommerce/) | High |
| Model inputs | "over 300 parameters" to separate genuine from fraud | [Razorpay blog](https://razorpay.com/blog/thirdwatch-acquisition-rto-fraud-ecommerce/) | High — vendor's own claim |
| Claimed impact | CEO expected 30–40% decrease in fraud | [Razorpay blog](https://razorpay.com/blog/thirdwatch-acquisition-rto-fraud-ecommerce/) | Low — a forward-looking statement, not a result |
| Output shape | Binary **safe / risky** user classification | [Risk Report docs](https://razorpay.com/docs/payments/magic-checkout/rto-analytics/risk-report/) | High |
| Risk reasons surfaced | Address contains many symbols / gibberish / no commas; low prepaid order count; high RTO% for that user or ZIP | [Risk Report docs](https://razorpay.com/docs/payments/magic-checkout/rto-analytics/risk-report/) | High |
| Action on risky order | COD payment option **disabled** for that customer | [Risk Report docs](https://razorpay.com/docs/payments/magic-checkout/rto-analytics/risk-report/) | High |
| Merchant controls | "Block or allow COD options", "Upload order status data", "Manually review COD orders", "Automate the actions on COD orders" | [Features docs](https://razorpay.com/docs/payments/magic-checkout/features/) | High |
| **Headline metric** | **"Cost Saved by COD Intelligence"** — savings from **blocked** risky orders. Also "Cost Saved Due to Manual Review". | [RTO Insights docs](https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/) | **High — this is the load-bearing claim of the entire project** |
| Analytics dimensions | RTO orders by ZIP code and IP address; risk %, order volume, return rates | [RTO Insights docs](https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/) | High |
| Widgets are read-only | "You can only view these widgets." | [RTO Insights docs](https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/) | High — direct quote |
| No RTO/risk API | No API endpoints documented on any RTO analytics page; the surface is dashboard-only | [RTO Insights](https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/), [Risk Report](https://razorpay.com/docs/payments/magic-checkout/rto-analytics/risk-report/) | High — confirmed by absence across pages |
| No address verification feature | Not listed anywhere in the Magic Checkout feature set | [Features docs](https://razorpay.com/docs/payments/magic-checkout/features/) | Medium — an argument from absence |
| Contact cost ₹5–10 per confirmation | — | Razorpay blog (cited in earlier research) | **UNVERIFIED — find the primary source or drop the specific number and use a sensitivity range instead** |
| "One action per RTO risk type" constraint | — | Not found on Features, Risk Report, or RTO Insights pages | **UNVERIFIED — do not put this in the deck until confirmed on the COD-review-workflow / automated-actions docs** |
| No predictive modelling / no root-cause analysis in RTO Insights | — | Not stated as a limitation; inferred from what the pages document | **Low — argument from absence. Phrase as "the documented surface does not include…", never as "Razorpay admits…"** |

### Honest framing note

Several gaps below are **arguments from absence** — the docs don't mention a capability, so we infer
it isn't there. That is legitimate evidence but weaker than a direct quote, and the pitch must say
so in those words. Overclaiming what a competitor "admits" is the fastest way to lose credibility
with judges who work there.

## 3. Competitors

| Vendor | Documented approach | Source | Confidence |
|---|---|---|---|
| **GoKwik** | RTO/risk scoring on order signals; block / restrict / verify actions | [GoKwik RTO explainer](https://www.gokwik.co/blog/what-is-return-to-origin-rto-in-ecommerce) | Medium — "200+ signals" figure is **UNVERIFIED** |
| **Delhivery** | RTO Predictor producing a 0.0–1.0 score with call/verify/cancel/convert actions | Earlier research | **UNVERIFIED — confirm or drop** |
| **Pragma** | Address validation + NDR management + RTO scoring; markets address quality explicitly | [Pragma blog](https://www.bepragma.ai/blogs/how-to-reduce-rto-in-indian-e-commerce-without-hurting-cod-orders) | Medium |
| **Shipway** | Logistics + RTO reduction tooling; publishes the ShipNotes industry report | [Shipway blog](https://blog.shipway.com/how-to-effectively-reduce-e-commerce-rto/) | Medium |

### The pattern that matters

Across every vendor examined, the architecture is identical:

```
order signals  →  risk score  →  risk bucket  →  one action per bucket  →  report "orders blocked"
```

Nowhere in the documented surface of any of these products is there:

- a counterfactual or holdout-based measurement of whether blocking helped,
- an order-value-dependent threshold,
- calibrated probability output,
- uplift/persuadability targeting for interventions,
- root-cause attribution distinguishing buyer / courier / address / fraud.

**This is the finding.** The gaps are *category-wide*, not Razorpay-specific — which makes them a
better place to build than a Razorpay-specific complaint would be.

## 4. Razorpay platform capabilities we can actually use

| Capability | Test-mode availability | Source | Confidence |
|---|---|---|---|
| Orders, Payments APIs | Yes — full simulation, separate test keys | [Test/Live modes](https://razorpay.com/docs/payments/dashboard/test-live-modes/) | High |
| Test cards firing real error codes | Yes — same API responses and webhook events as live | [API docs](https://razorpay.com/docs/api/) | High |
| Webhooks with signature verification | Yes — Account & Settings → Webhooks, with secret | [API docs](https://razorpay.com/docs/api/) | High |
| Payment Links | Yes | [API docs](https://razorpay.com/docs/api/) | High |
| **RTO scoring / COD Intelligence API** | **No — dashboard only** | See §2 | High |

Implication for the build: the adapter integrates genuinely with Orders / Payments / Webhooks /
Payment Links, and the logistics + NDR feed is simulated. This is stated openly in the README.

## 5. Open research tasks

- [ ] Confirm or drop the ₹5–10 per-contact cost (primary source needed)
- [ ] Confirm or drop the "one action per RTO risk type" constraint
- [ ] Confirm or drop GoKwik "200+ signals" and Delhivery's 0.0–1.0 score range
- [ ] Find any published Indian COD dataset with *shipped-anyway* high-risk orders (would strengthen
      the harness enormously; expected to fail — that absence is itself part of the argument)
