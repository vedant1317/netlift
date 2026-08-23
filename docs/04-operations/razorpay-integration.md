# Razorpay integration — what test mode does and does not expose

**Status:** implemented Day 9 · **Sources checked:** 2026-08-23 · **LLD:** [adapters.md](../02-architecture/lld/adapters.md)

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

## Implementation notes

**Signature verification** — `X-Razorpay-Signature`, HMAC-SHA256 over the **raw** request body,
compared with `hmac.compare_digest`. Two details that fail silently when wrong:

- the raw bytes are hashed, never a re-serialised dict (`json.dumps(json.loads(body))` changes
  whitespace and key order, and the signature stops matching — the most common production failure
  for this integration, guarded by `test_reserialising_the_body_breaks_the_signature`);
- constant-time comparison, because `==` on an HMAC is a timing oracle.

**Amounts cross in paise.** Razorpay takes currency subunits; NetLift works in rupees everywhere
internally. Conversion happens once, at the boundary, rounded half-up.

**Live keys are refused at construction.** A `key_id` without the `rzp_test_` prefix raises
`LiveKeyRefused`. This code creates orders and payment links; there is deliberately no override.

**An `order.paid` webhook nests two entities** — a payment and an order — and only the order carries
`receipt`. The adapter selects the entity carrying our own reference rather than trusting dict
order.

## Running without credentials

`adapters/fixtures.py` carries recorded payloads signed with a fixture secret, so the whole path
including verification runs offline. `uv run netlift demo` exercises it end to end.

**Verified live on 2026-09-05.** With test-mode keys in `.env`, `create_order` and
`create_payment_link` make genuine API calls — confirmed by creating `order_TTMn75SLt2UYpS`
(₹1,499.50 → 149,950 paise) and a Payment Link with a real `rzp.io` short URL. `_netlift_fixture`
is absent from live responses, which is how you tell them apart.

**Inbound webhooks remain fixture-signed.** Receiving a real Razorpay webhook needs a publicly
reachable URL and a webhook configured in their dashboard. The fixtures stub the *network*, not the
cryptography: signature verification is the same real HMAC-SHA256 path in both cases, exercised by
six tests including one that proves re-serialising the body breaks the signature.

**The test suite never uses ambient credentials.** `DecisionPath` defaults its adapter to
`from_env()`, so once real keys exist the suite would otherwise behave differently on a developer
machine than in CI — and `act()` on a ship decision would create real orders. Tests pass an explicit
`RazorpayAdapter(config=None)`, guarded by `test_the_suite_never_uses_ambient_credentials`.

## Setup

Keys and env vars: [setup.md](setup.md#4-optional-credentials).
