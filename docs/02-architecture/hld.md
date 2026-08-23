# High-level design

**Status:** first draft (Day 3), finalised Day 11 · **Last updated:** 2026-08-25

## 1. What the system is

A decision engine that sits between order intake and fulfilment, and a measurement harness that can
say — honestly — whether its decisions made the merchant money.

The unusual property is that **the measurement half was built first** and is the larger half.
That is deliberate ([ADR-0001](adr/0001-build-eval-harness-before-model.md)): building the model
first is what produces the defect the project exists to criticise.

## 2. Component map

```
                    ┌──────────────────────────────────────────────────┐
                    │  data/priors.yaml   (sourced base rates)         │
                    └───────────────────────┬──────────────────────────┘
                                            │ calibrates
                    ┌───────────────────────▼──────────────────────────┐
    OFFLINE         │  sim/                                            │
    (the            │    world.py    causal DGP, all counterfactuals   │
    instrument)     │    ground.py   numeric calibration + validation  │
                    │    policies.py incumbent replica, exploration    │
                    └───────────────────────┬──────────────────────────┘
                                            │ logged decisions
                    ┌───────────────────────▼──────────────────────────┐
                    │  eval/                                           │
                    │    naive.py       reproduces the dashboard metric│
                    │    estimators.py  IPS / SNIPS / DR / contraction │
                    │    ledger.py      the four-number ledger         │
                    └───────────────────────┬──────────────────────────┘
                                            │ validates
    ────────────────────────────────────────┼──────────────────────────────
                                            │
    ONLINE          ┌───────────────────────▼──────────────────────────┐
    (the            │  models/     risk.py + calibration.py            │
    product)        │  llm/        address.py  (deliverability)        │
                    │  decide/     economics.py + policy.py            │
                    │  uplift/     tlearner.py + assign.py             │
                    └───────────────────────┬──────────────────────────┘
                                            │
                    ┌───────────────────────▼──────────────────────────┐
                    │  adapters/razorpay.py  ·  api/  ·  web/          │
                    └──────────────────────────────────────────────────┘
```

## 3. The two data paths

### Offline: replay and evaluation

```
population ──► policy ──► DecisionLog ──► estimators ──► ledger
   (all          (chooses    (action,        (recover      (4 numbers
 counterfactuals)  an action)  propensity,    E[Y(ship)]     + CIs)
                               revealed Y)    on blocked)
```

The `DecisionLog` is the seam. It contains **exactly what a production system could log** — the
action taken, the propensity at decision time, and the single revealed outcome. Estimators consume
only the log; they never touch the potential outcomes. That separation is what makes the validation
meaningful, and it is enforced by test rather than by convention.

The oracle ledger *does* read the counterfactuals, and is used only to score the estimators.

### Online: the live decision path

```
Razorpay webhook (test mode)
   ↓
order + address + customer history
   ↓
llm/address.py       → deliverability features (cached, deterministic fallback)
   ↓
models/risk.py       → p(RTO | ship)
models/calibration.py→ calibrated p
   ↓
decide/policy.py     → per-order EV, threshold, action + rupee justification
   ↓                   (ε-exploration arm; propensity logged HERE, never recomputed)
uplift/assign.py     → which intervention, under a contact budget
   ↓
action: ship | block | whatsapp | sms | ivr | Razorpay Payment Link
   ↓
outcome logged → feeds the offline path
```

## 4. Key design decisions

| Decision | Why | Where |
|---|---|---|
| Evaluation harness precedes the model | Otherwise we reproduce the defect we criticise | [ADR-0001](adr/0001-build-eval-harness-before-model.md) |
| LLM scoped to address parsing only | The one place it is genuinely the right tool | [ADR-0002](adr/0002-llm-scope-address-parsing-only.md) |
| Simulator with visible counterfactuals | Estimators can only be validated where truth is visible | [ADR-0003](adr/0003-simulator-with-visible-counterfactuals.md) |
| Propensity stored at decision time | Recomputing it silently invalidates every estimate | [causal-framing §5](../01-methodology/causal-framing.md) |
| Blocking has a known payoff | Reduces the estimation problem to one unknown | [causal-framing §2](../01-methodology/causal-framing.md) |

## 5. The structural insight that shapes the code

`V(block) = 0` — nothing ships, so no cost and no revenue. `V(ship)` depends on one unknown,
`Y(ship)`.

So the system never needs to estimate six counterfactuals per order. It needs **one**, on the subset
the deployed policy refused to ship. That is why the exploration arm targets precisely those orders,
and why `DecisionLog` is as thin as it is.

## 6. Boundaries

- **Razorpay integration is real but bounded.** Orders, Payments, Webhooks and Payment Links are
  genuine test-mode calls. There is no RTO-scoring API to consume; logistics and NDR events are
  simulated. [Detail](../04-operations/razorpay-integration.md).
- **Single-merchant.** No cross-merchant pooling, so no cold-start story
  ([gap 6](../00-problem/gap-analysis.md), out of scope).
- **Stationary.** No seasonality or drift. The weakest assumption in the project, stated in
  [causal-framing §7](../01-methodology/causal-framing.md).

## 7. Deployment

Not deployed. Local FastAPI + Vite for the demo; the headline results run offline with **no
credentials at all**, so a judge can reproduce them from a clean clone
([runbook](../04-operations/runbook.md)).
