# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-09-01, end of Day 10
- **Days elapsed:** 10 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule. All four pillars built. **Two of them failed their gates.**

## Where we are

P2 is built, measured, and **failed its pre-registered gate**.

| Arm | Contacted | RTOs prevented | Per ₹100 | Net ₹ |
|---|---:|---:|---:|---:|
| Propensity + IVR *(the market)* | 2,498 | 380 | 1.90 | ₹128,425 |
| **Propensity + best channel** | 19,989 | 1,115 | **5.58** | ₹355,139 |
| **NetLift uplift** | 14,023 | 875 | **4.38** | ₹282,459 |
| Oracle uplift | 18,376 | 1,252 | 6.26 | ₹399,572 |

Failed by −1.20 per ₹100 (−11.3σ), consistently from ₹0.25 to ₹4.00 per order. **The oracle beats
the baseline by ₹44,433** — the structure is real, our model cannot reach it. The sleeping-dog
segment is drawn independently of every observable and is unidentifiable by construction; the
learner predicts +0.089 uplift for orders whose true IVR effect is −0.162
([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)).

**The best finding of the day needs no model at all:** switching IVR → WhatsApp at the same budget
took propensity targeting from **₹128,425 to ₹355,139 — 2.8×**. It surfaced only because I was
building a fair baseline, and the baseline turned out to be the best idea on the page.

## Scorecard — the plan's own priority ordering was right

| | Pillar | Marked | Outcome |
|---|---|---|---|
| **P0** | Counterfactual harness | never cut | ✅ delivered — recovers the ledger from a log alone |
| **P1** | Margin-aware decisioning | never cut | ✅ delivered — beats a tuned bucket at thin margins (F3) |
| **P1.5** | LLM address scorer | cuttable | ❌ **failed its gate** ([ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md)) |
| **P2** | Uplift targeting | cuttable | ❌ **failed its gate** ([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)) |

Both gates were set before the code and both were honoured. That the two cuttable pillars are
exactly the two that failed is the strongest available evidence that the evaluation harness is real
and was not built to flatter — and it should lead the pitch, not be buried in it.

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–9** — harness, decision engine, address scorer, Razorpay adapter | 122 tests |
| `sim/policies.InterventionExplorer` — randomised treatment pilot | 14 more tests |
| `uplift/tlearner.py` — T-learner; raises on non-randomised logs | `test_uplift_requires_randomised_assignment` |
| Recovers average treatment effects within 0.02 | `test_learner_recovers_average_treatment_effects` |
| Cannot see sleeping dogs — the reason P2 failed | `test_learner_cannot_see_sleeping_dogs` |
| `uplift/assign.py` — ranks (order, channel) **pairs** under budget | `test_assignment_ranks_order_channel_pairs_not_best_per_order` |
| Negative-uplift orders never contacted at any budget | `test_negative_uplift_orders_are_never_contacted` |
| `eval/uplift_compare.py` — the four-arm gate | `test_uplift_gate_result_is_recorded_honestly` |
| Gate failure asserted, so it cannot be quietly flipped | same |
| `netlift uplift` CLI | manual run |
| **136 tests pass (~6 min), ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Day 10 closed cleanly.

## Next — Day 11 (2 Sep): the surface

**Docs first:** `lld/api.md`, `lld/web.md`, and `data-model.md` (deferred from Day 6 — decide now
whether SQLite is actually needed or whether the demo runs from parquet).

Four screens, no more:

1. **Live queue** — per-order decision with its rupee justification, plus the address note.
2. **The Ledger** — the four counterfactual numbers, with intervals.
3. **Calibration** — reliability curve, region-wise ECE, and the decision band.
4. **Bias demo** — naive vs DR vs truth, and the block-rate sweep.

**Scope warning.** Four days left and three of them have deliverables. The dashboard is the most
cuttable thing remaining: the headline results are all reproducible from the CLI with no
credentials, and a judge can run them. If Day 11 runs long, **cut screens 3 and 4** and point at
`netlift calibration` / `netlift bias-demo` instead.

**Performance note:** the bootstrap is a 500-iteration Python loop (~2s per estimate). If the UI
calls it live it will need vectorising or pre-computing.

## Known-broken / rough edges

- Neither external API exercised live — no Razorpay key, no `ANTHROPIC_API_KEY`.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- Test suite ~6 min and growing. Split before it becomes a disincentive to run.
- `netlift priors` skips nested values without a `value`/`low` key.
- `block_rate_sweep` and `margin_sensitivity` hardcode rng seed 77.
- Model AUC 0.588 held-out vs incumbent replica's 0.608 on the full population — different
  evaluation sets; reconcile or drop the comparison before the pitch.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift bias-demo && uv run netlift uplift
```

Expect 136 passing tests.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | ✅ complete |
| B — Decision engine | 28–31 Aug | ✅ complete |
| C — Uplift + surface | 1–3 Sep | 🟡 uplift done Day 10; surface is Day 11 |
| D — Ship | 4–5 Sep | ⚪ README, video, submit |

## Blocked on the human (not on code)

- [ ] **Razorpay test-mode keys → `.env`.** Adapter is finished; would light up immediately.
- [ ] **`ANTHROPIC_API_KEY` → `.env`.** One run of `netlift address` populates the cache and makes
      the LLM path demonstrable.
- [ ] Create the public GitHub repo and push. **This is a submission field — do not leave it to
      Day 13.**
