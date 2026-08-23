# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-27, end of Day 5
- **Days elapsed:** 5 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 **Phase A complete. Checkpoint passed. P2 is safe.**

## Where we are

**The money slide is frozen.** `uv run netlift bias-demo` runs the whole argument from a fixed seed
with no credentials.

The central claim was upgraded today from "the metric overstates" to something parameter-free:

> **`naive_saving` sums non-negative costs over the blocked set, so it is monotone in that set. Its
> maximum is "block everything". It has no interior optimum.**

This follows from the metric's *form*, so it holds for any population, base rate, margin, or risk
model. Nothing about it depends on the simulator being realistic — which is the property this
project has been chasing since the Day 3 margin scare.

Measured consequence, in a regime where blocking genuinely earns money:

| Block rate | True net | Dashboard reports |
|---:|---:|---:|
| **11%** | **+₹103,991** ← true optimum | ₹1,385,399 |
| 45% | −₹270,226 | ₹5,719,020 |

Following the reported number destroys ₹374,217 of real value while it reports a 4.1× improvement.

## Checkpoint — 27 Aug: **PASSED**

The bias demonstration produces a clean, reproducible, tested number. **P2 (uplift) is not cut.**

## Falsification conditions

Committed to in [problem-statement.md §8](../00-problem/problem-statement.md) before results.

| | Condition | Status |
|---|---|---|
| **F1** | Naive metric roughly right in some realistic regime | **Not falsified.** Minimum overstatement 6.9× at a 1% block rate, where FPR is still 55.3% |
| **F2** | Estimators cannot recover ground truth | **Not falsified.** IPS/SNIPS/DR cover at ε ∈ {2,5,10,20}% |
| **F3** | Per-order EV doesn't beat tuned bucket thresholds | **Untested — Day 7.** A real risk: a *well-tuned* 11% block rate does earn money, so the bar is a well-tuned incumbent |

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–4** — simulator, incumbent replica, decision log, naive metric, estimators | 51 tests |
| `eval/ledger.block_rate_sweep` — the monotonicity demonstration | 7 more tests |
| Naive metric monotone in the blocked set (structural) | `test_naive_metric_is_monotone_in_the_blocked_set` |
| Dashboard has no interior optimum; truth does | `test_naive_metric_has_no_interior_optimum`, `test_true_value_does_have_an_interior_optimum` |
| F1 tested across block rates 1–18% in a profitable regime | `test_f1_no_regime_where_the_naive_metric_is_close` |
| Headline numbers reproducible at a fixed seed | `test_headline_numbers_are_reproducible` |
| `netlift bias-demo` — four-act frozen demo | manual run |
| `evaluation-protocol.md` with falsification results | written |
| README carries the headline table | — |
| **58 tests pass, ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Phase A closed cleanly.

## Next — Day 6 (28 Aug): the risk model, at last

**Docs first:** `lld/models.md`, `data-model.md`, ADR on calibration method.

Then `src/netlift/models/`:

1. `features.py` — extend `netlift/features.py` for the model's feature surface.
2. `risk.py` — `HistGradientBoostingClassifier` for p(RTO | ship), trained on **shipped-only data
   deliberately**, so the compounding selection bias can be shown.
3. `calibration.py` — isotonic calibration, reliability diagram, ECE, Brier.

**Check [open question Q5](../05-future/open-questions.md) FIRST — it is the most likely place this
project is quietly wrong.** Isotonic calibration fit on shipped-only data is calibrated *for shipped
orders*, which is not the population the policy decides over. Compare calibration on the exploration
arm (an unbiased sample) against the shipped-only fit. If they diverge materially, calibration must
be fit on the exploration arm alone, at a cost in sample size.

**Acceptance for Day 6:** a calibrated model with a reliability diagram, ECE and Brier reported, and
an explicit answer to Q5 either way.

## Known-broken / rough edges

- `netlift priors` skips nested values without a `value`/`low` key. Cosmetic; fix Day 7.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- `block_rate_sweep` and `margin_sensitivity` both hardcode rng seed 77.
- Rupee estimates much noisier than rate estimates (heavy-tailed order value). Documented and tested.
- Contact/intervention actions exist in the simulator but no policy selects them — P2, Day 10.
  `contact_spend` still always ₹0.
- Bootstrap is a 500-iteration Python loop, ~2s per estimate. May need vectorising if the Day 11
  dashboard calls it live.
- Test suite now ~35s. Fine, but watch it.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift bias-demo
```

Expect 58 passing tests and a four-act demo ending in the block-rate sweep.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | ✅ **complete** |
| B — Decision engine | 28–31 Aug | ⚪ next |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

## Blocked on the human (not on code)

- [ ] Razorpay **test-mode** API keys → `.env`. Needed by Day 9.
- [ ] `ANTHROPIC_API_KEY` → `.env`. Needed by Day 8; deterministic fallback exists.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional; priors already calibrate.
- [ ] Create the public GitHub repo and push.
