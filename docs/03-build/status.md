# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-30, end of Day 8
- **Days elapsed:** 8 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule. P1.5 built, measured, and **failed its own gate**.

## Where we are

The address scorer works and does not pay for itself. Both halves matter.

**Detection is solid** — recall 82–100%, precision 89–100% across all six defect types. But those
defects come from our own generator, so that is a plumbing check and nothing more.

**The value gate, set on day one in [ADR-0002](../02-architecture/adr/0002-llm-scope-address-parsing-only.md), failed:**

| Feature set | Held-out AUC | vs baseline |
|---|---:|---:|
| No address information | 0.5839 | — |
| + defect count only (one regex) | 0.5884 | +0.0045 |
| **+ scorer features from text** | **0.5855** | **+0.0016** |

Decision value across five worlds: **+₹508 ± 1,931 (0.3σ)**. Noise.

**Honoured it.** Address features are out of `models.risk.FEATURES`
([ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md)), enforced by
`test_address_features_are_not_in_the_risk_model`. The scorer stays in the product as
explainability — the queue can say *why* an address is hard to deliver, next to the rupee
justification.

**Why it failed, expressed usefully.** In the DGP, observable defects correlate with RTO at
r = 0.058, because `address_quality = Beta(6,2) × 0.85^defect_count` and the Beta noise dominates.
The 0.85 is an `ASSUMPTION` with no source. Sweeping it gives a condition rather than a verdict:

| Defect penalty | corr(defects, RTO) | AUC gain |
|---:|---:|---:|
| 0.85 *(ours)* | 0.058 | +0.007 |
| 0.70 | 0.104 | +0.020 |
| 0.55 | 0.144 | +0.036 |

> An address scorer pays for itself when observable defects correlate with RTO at r ≳ 0.10. Ours
> correlate at 0.058 — a number we chose and cannot source. This project cannot settle the real
> question; it can say what a merchant should measure on their own returns.

## ⚠️ Unresolved honesty problem

**The LLM path has never executed against the live API.** No `ANTHROPIC_API_KEY` in this
environment, so every measured number came from the deterministic fallback. The Claude path is
implemented (structured outputs via `messages.parse`, prompt-cached system prompt, disk cache) and
unit-tested against injected failures — but unproven. Stated in the README where a judge hits it
early, not buried.

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–7** — simulator, incumbent, estimators, money slide, risk model, decision engine, F3 | 86 tests |
| `sim/address.py` — free-text Indian addresses generated from defect flags | 14 more tests |
| Locality/city/PIN now internally consistent | `test_pin_matches_city_unless_the_defect_is_flagged` |
| `llm/address.py` — Claude scorer + real deterministic fallback + disk cache | `test_heuristic_is_a_real_scorer_not_a_stub` |
| Any API failure degrades to the heuristic | `test_scorer_falls_back_when_the_api_raises` |
| Prompt version is part of the cache key | `test_cache_key_changes_with_the_prompt_version` |
| ADR-0007 enforced structurally | `test_address_features_are_not_in_the_risk_model` |
| `netlift address` CLI — scorer, plumbing check, the failed gate | manual run |
| **100 tests pass (~3 min), ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Day 8 closed cleanly.

## Next — Day 9 (31 Aug): Razorpay test-mode adapter

**Docs first:** `lld/adapters.md`. Most of the research is already written in
[razorpay-integration.md](../04-operations/razorpay-integration.md).

Then `src/netlift/adapters/razorpay.py`:

1. Create test-mode Orders; receive and **verify webhook signatures** (HMAC, not optional).
2. Drive the demo path end to end: webhook → features → risk → EV decision → action.
3. Payment Links for the prepaid-conversion intervention.
4. **Recorded fixtures** so the path is testable and demoable without credentials — the same
   discipline as the address fallback, and for the same reason.

**Say plainly what is real:** Orders/Payments/Webhooks/Payment Links are genuine test-mode calls;
logistics and NDR events are simulated; there is no RTO-scoring API to consume.

## Known-broken / rough edges

- **No Razorpay keys yet** — Day 9's live path will be unexercised unless they arrive. Build the
  fixture path first so the work is not wasted.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- `netlift priors` skips nested values without a `value`/`low` key.
- `block_rate_sweep` and `margin_sensitivity` hardcode rng seed 77.
- Contact/intervention actions exist in the simulator but no policy selects them — P2, Day 10.
- Test suite ~3 min and growing; `-m slow` adds more.
- Model AUC 0.588 held-out vs incumbent replica's 0.608 on the full population — different
  evaluation sets, reconcile or drop the comparison before the pitch.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift address && uv run netlift decide
```

Expect 100 passing tests.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | ✅ complete |
| B — Decision engine | 28–31 Aug | 🟢 Day 8/4 done; Day 9 is Razorpay |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

## Blocked on the human (not on code)

- [ ] **Razorpay test-mode API keys → `.env`. Needed tomorrow.** Dashboard → Account & Settings →
      API Keys with the mode toggle on **Test**; the `rzp_test_` prefix is the check.
- [ ] `ANTHROPIC_API_KEY` → `.env`. The LLM path is written but has never run. Adding the key and
      running `uv run netlift address` would populate the cache and make it demonstrable.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional.
- [ ] Create the public GitHub repo and push.
