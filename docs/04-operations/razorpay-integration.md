# Razorpay integration — what test mode does and does not expose

**Status:** research complete, implementation Day 9 · **Sources checked:** 2026-08-23

This document exists because the project's credibility depends on not overstating its integration.
The thesis is about honest measurement; claiming an integration we don't have would undercut it more
than the missing integration ever could.

## What test mode gives us — and we use

| Capability | Notes | Source |
|---|---|---|
| **Orders API** | Full simulation. Separate test keys (`rzp_test_` prefix). | [Test/Live modes](https://razorpay.com/docs/payments/dashboard/test-live-modes/) |
| **Payments API** | Test cards produce genuine error codes, not stubs | [API docs](https://razorpay.com/docs/api/) |
| **Webhooks** | Same events as live, with HMAC signature verification via a webhook secret | [API docs](https://razorpay.com/docs/api/) |
| **Payment Links** | Used for the COD→prepaid conversion intervention | [API docs](https://razorpay.com/docs/api/) |

Actions in test mode have no live consequences and use a separate dummy balance.

## What test mode does **not** expose

**There is no RTO-scoring or COD-Intelligence API.** Razorpay's RTO surface — risk flags, RTO
Insights, the risk report — is **dashboard-only and read-only**. The RTO Insights documentation
states plainly: *"You can only view these widgets."* No API endpoints are documented on any of the
RTO analytics pages
([RTO Insights](https://razorpay.com/docs/payments/magic-checkout/analytics/rto/insights/),
[Risk Report](https://razorpay.com/docs/payments/magic-checkout/rto-analytics/risk-report/),
checked 2026-08-23).

**Consequence for this build:** we cannot consume Thirdwatch's risk score, and we do not claim to.
NetLift computes its own.

## What is therefore simulated

| Simulated | Why |
|---|---|
| Logistics events (dispatch, attempt, delivery, RTO) | No logistics partner integration in scope |
| NDR remarks and courier scan events | Needed for root-cause attribution (P3); no source available |
| Historical order outcomes at volume | Bulk evaluation runs on the simulator by design — see below |
| The incumbent risk policy we benchmark against | Reconstructed from Razorpay's *documented* risk reasons, not from their model |

## Why bulk evaluation runs on the simulator anyway

This is not a workaround for missing API access — it is the method. You can only prove an off-policy
estimator unbiased in a world where the counterfactual is **visible**, and no production system
anywhere exposes that. So:

1. Validate the estimators in simulation, where truth is known.
2. Then apply the same estimators where truth is hidden, and report confidence intervals.

See [ADR-0001](../02-architecture/adr/0001-build-eval-harness-before-model.md).

## The demo path (Day 9)

```
Razorpay test-mode Order created
        ↓  (webhook, signature verified)
NetLift ingests order + address + customer history
        ↓
Address scorer (LLM, cached) → deliverability features
        ↓
Risk model → calibrated p(RTO)
        ↓
EV policy → decision in rupees (+ ε-exploration arm, propensity logged)
        ↓
Intervention: Razorpay Payment Link (prepaid conversion) | verify | ship | block
        ↓
Outcome logged → the four-number ledger
```

Genuine Razorpay calls at both ends. Simulated logistics in the middle. Stated exactly this way in
the README and the pitch.

## Setup

Keys and env vars: [setup.md](setup.md#4-optional-credentials).
