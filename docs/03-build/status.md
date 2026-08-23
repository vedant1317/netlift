# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-31, end of Day 9
- **Days elapsed:** 9 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 **Phase B complete.** The product runs end to end.

## Where we are

`uv run netlift demo` takes a **signed Razorpay webhook**, verifies it, scores the order, decides in
rupees, and acts — Payment Link, order, or block — with the exploration propensity recorded at
decision time.

```
Order 2848  Rs 1,241   webhook verified: True
  -> SHIP_COD   propensity 1.00
     Ship: 27% RTO risk is below the 38% break-even for a Rs 124 margin;
     shipping earns Rs 36 in expectation.

Forged signature -> verified=False, decision=None.
```

Signature verification is **real HMAC-SHA256** over the raw body, constant-time compared, and fully
exercised offline — genuine cryptography whether or not credentials exist. Live keys are refused at
construction: a `key_id` without `rzp_test_` raises, with no override, because this code creates
orders and payment links.

## ⚠️ Neither external API has been called for real

No `ANTHROPIC_API_KEY` and no Razorpay test key in this environment. The LLM scorer ran on its
deterministic fallback; the Razorpay path ran on recorded fixtures. Both are implemented and
unit-tested — but neither has touched a live endpoint. **This is in the README where a judge sees it
first.** Adding either key and re-running the relevant command would close the gap in minutes.

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–8** — simulator, estimators, money slide, risk model, decision engine, address scorer | 100 tests |
| `adapters/razorpay.py` — config, HMAC verification, Orders, Payment Links | 22 more tests |
| Live keys refused at construction, no override | `test_live_keys_are_refused` |
| Forged signature, tampered body, wrong secret all rejected | 3 tests |
| Re-serialising the body breaks the signature | `test_reserialising_the_body_breaks_the_signature` |
| Constant-time comparison | `test_comparison_is_constant_time` |
| Amounts cross in paise, rounded half-up once | `test_amounts_cross_the_boundary_in_paise` |
| `order.paid` reads the order entity, not the payment | `test_order_paid_reads_the_order_entity_not_the_payment` |
| `adapters/fixtures.py` — signed payloads, whole path offline | — |
| `pipeline.py` — webhook → verify → score → EV decide → act | 9 tests |
| Unverified webhook produces no decision | `test_unverified_webhook_produces_no_decision` |
| Propensity always matches the action taken | `test_propensity_matches_the_action_taken` |
| Exploration only converts block → ship | `test_exploration_only_converts_block_into_ship` |
| `netlift demo` CLI | manual run |
| **122 tests pass (~4 min), ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Phase B closed cleanly, on schedule.

## Next — Day 10 (1 Sep): uplift (P2)

**Docs first:** `lld/uplift.md`; extend `evaluation-protocol.md` with the uplift metric.

Then `src/netlift/uplift/`:

1. `tlearner.py` — one outcome model per treatment arm over
   `{whatsapp, sms, ivr, prepaid_offer, do nothing}`.
2. `assign.py` — budget-constrained assignment; knapsack on expected uplift per rupee, greedy if
   time is short.

**The simulator already has what this needs**, built on Day 2: heterogeneous treatment effects, and
an 8% **sleeping dog** segment for whom contact *increases* refusal (+0.162 under IVR against −0.120
for everyone else). A model that ranks by risk targets exactly the wrong people. That contrast is
the whole case for P2 and it is already measurable.

**Set the gate before building, as with F3 and ADR-0002:** the metric is **incremental conversions
per ₹100 of contact spend**, against a propensity-targeting baseline that contacts the highest-risk
orders. If uplift does not beat propensity targeting, it is reported as a negative result.

**Watch:** contact costs are `ASSUMPTION`s (the ₹5–10 figure is still unverified), so the budget
analysis must be a **sensitivity curve over contact cost**, never a single number.

## Known-broken / rough edges

- Neither external API exercised live (above).
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- `netlift priors` skips nested values without a `value`/`low` key.
- `block_rate_sweep` and `margin_sensitivity` hardcode rng seed 77.
- Test suite ~4 min; `-m slow` adds more. Approaching the point where it needs splitting.
- Model AUC 0.588 held-out vs incumbent replica's 0.608 on the full population — different
  evaluation sets; reconcile or drop the comparison before the pitch.
- `data-model.md` still deferred; SQLite arrives with the API on Day 11 if at all.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift demo && uv run netlift bias-demo
```

Expect 122 passing tests.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | ✅ complete |
| B — Decision engine | 28–31 Aug | ✅ **complete** |
| C — Uplift + surface | 1–3 Sep | ⚪ next |
| D — Ship | 4–5 Sep | ⚪ not started |

## Blocked on the human (not on code)

- [ ] **Razorpay test-mode keys → `.env`.** The adapter is finished and would light up immediately.
- [ ] **`ANTHROPIC_API_KEY` → `.env`.** Running `uv run netlift address` once would populate the
      cache and make the LLM path demonstrable and reproducible.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional.
- [ ] Create the public GitHub repo and push.
