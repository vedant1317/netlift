# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-28, end of Day 6
- **Days elapsed:** 6 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule. Phase B started.

## Where we are

The risk model exists, and **open question Q5 is resolved** — the item flagged on Day 1 as the most
likely place this project is quietly wrong. It was real, and the answer was the opposite of what I
assumed.

**The model is well calibrated where it was trained and badly calibrated where it decides:**

| | ECE |
|---|---|
| Held-out naturally-shipped orders (its own test set) | **0.0078** |
| Blocked population (via the exploration arm) | **0.1041** |

It under-predicts risk on blocked orders by 10.4 points. Population-weighted ECE is **0.0184** — a
single headline number hides the failure completely.

**But recalibrating makes decisions worse.** Across five independent worlds, every method tested
reduces the bias and increases regret; uncalibrated wins by **₹32,475 ± 11,246**. The bias sits in
the high-risk tail while the EV decision fires near break-even in the bulk, so correcting the tail
distorts the region that actually decides. Decision agreement with an oracle drops 84.8% → 79.6%
among near-threshold orders.

[ADR-0004](../02-architecture/adr/0004-calibrate-on-the-ips-weighted-union.md) chose IPS-weighted
isotonic and was **superseded the same day** by
[ADR-0005](../02-architecture/adr/0005-do-not-recalibrate-report-the-decision-band.md). ADR-0004
never tested the null hypothesis — it compared four calibrators and never asked whether calibrating
helps at all. See [failures.md](failures.md#2026-08-28--day-6).

**Second transferable finding, and it rhymes with the first:** ECE is the wrong target for a
decision system. An aggregate calibration score averages over the region that matters, exactly as
"cost saved" averages over the orders it never observed.

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–5** — simulator, incumbent, decision log, estimators, frozen money slide | 58 tests |
| `models/risk.py` — GBM on observed features, shipped orders only | 14 more tests |
| `models/calibration.py` — regional + **decision-band** ECE, Brier, reliability | — |
| Q5 measured and resolved; ADR-0004 superseded by ADR-0005 | `test_recalibration_worsens_the_decision_band` |
| Model under-predicts risk on blocked orders | `test_model_underpredicts_risk_on_blocked_orders` |
| Aggregate ECE hides the failure | `test_aggregate_calibration_hides_the_failure` |
| No scalar `ece` field can be reintroduced | `test_calibration_report_has_no_scalar_ece` |
| Calibration unassessable without an exploration arm → raises | `test_calibration_cannot_be_assessed_without_an_exploration_arm` |
| Reports always from held-out data (isotonic self-fit trap) | `test_report_comes_from_held_out_data` |
| `netlift calibration` CLI | manual run |
| **72 tests pass, ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Day 6 closed cleanly.

## Next — Day 7 (29 Aug): the decision engine, and falsification F3

**Docs first:** `01-methodology/economics.md`, `lld/decide.md`, ADR on the exploration rate ε
(its cost and its ethics — deliberately shipping orders believed to be high-risk).

Then `src/netlift/decide/`:

1. `economics.py` — merchant-configurable unit economics; per-order break-even.
2. `policy.py` — per-order EV threshold, rupee-denominated justification string, ε-exploration arm
   with propensity logged **at decision time**.

**F3 is the day's real work, and it may go against us.** Does per-order EV beat a *well-tuned*
bucket threshold on net rupees? Day 5 showed an 11% block rate earns +₹103,991, so the bar is a
tuned incumbent, not a badly tuned one. Early signal is encouraging — an oracle EV policy reaches
₹991,786 against ship-everything's ₹735,122 — but our model captures only part of that, and the
honest answer might be "EV wins by less than the exploration costs".

**Acceptance for Day 7:** F3 answered with a number, either way, and written into
[evaluation-protocol.md](../01-methodology/evaluation-protocol.md).

## Known-broken / rough edges

- Model AUC is **0.588** held-out on shipped orders, against an oracle ceiling of 0.677. The
  shipped-only evaluation set is range-restricted, so this is not directly comparable to the
  incumbent replica's 0.608 on the full population. Worth reconciling before the pitch.
- `netlift priors` still skips nested values without a `value`/`low` key. Fix opportunistically.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- `block_rate_sweep` and `margin_sensitivity` hardcode rng seed 77.
- Contact/intervention actions exist in the simulator but no policy selects them — P2, Day 10.
- Bootstrap is a 500-iteration Python loop (~2s/estimate). May need vectorising for the Day 11 UI.
- Test suite ~50s and growing. Watch it.
- [Q9](../05-future/open-questions.md) opened: does the no-recalibration result reverse for
  thin-margin merchants whose break-even sits in the tail?

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift bias-demo && uv run netlift calibration
```

Expect 72 passing tests.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | ✅ complete |
| B — Decision engine | 28–31 Aug | 🟡 Day 6/4 done |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

## Blocked on the human (not on code)

- [ ] Razorpay **test-mode** API keys → `.env`. Needed by Day 9.
- [ ] `ANTHROPIC_API_KEY` → `.env`. Needed by Day 8; deterministic fallback exists.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional; priors already calibrate.
- [ ] Create the public GitHub repo and push.
