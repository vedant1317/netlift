# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-26, end of Day 4
- **Days elapsed:** 4 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule. **The P0 thesis is now fully demonstrated.**

## Where we are

The evaluation harness works end to end. A merchant with nothing but a decision log — no
counterfactuals, because nobody has those — can now recover the honest ledger.

Measured at n=50,000, ε=10% (`uv run netlift estimators`):

| | Oracle | Estimated (DR) | 95% CI |
|---|---|---|---|
| Returns genuinely averted | 3,281 | **3,288** | — |
| Genuine orders suppressed | 5,719 | **5,712** | — |
| False-positive rate | 63.5% | **63.5%** | [60.2%, 66.8%] |
| Net vs shipping everything | −₹1,289,425 | **−₹1,300,542** | [−1,493,694, −1,112,899] |

And the estimator comparison, which is the demo:

| Method | Estimate | 95% CI | Covers truth |
|---|---|---|---|
| truth | 0.3646 | — | — |
| **dm** | 0.2903 | [0.2891, 0.2913] | **NO** |
| ips | 0.3811 | [0.3389, 0.4206] | yes |
| snips | 0.3637 | [0.3309, 0.3963] | yes |
| dr | 0.3653 | [0.3321, 0.3978] | yes |

The direct method — the obvious approach — is **30× more confident and wrong**. That contrast is
the single most persuasive thing built so far.

**Still no NetLift risk model.** ADR-0001 held for the full four days.

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–3** — repo, docs, calibrated simulator, incumbent replica, decision log, naive metric | 35 tests |
| `eval/estimators.py` — DM, IPS, SNIPS, DR + bootstrap intervals | 16 more tests |
| Estimators read the log and nothing else | `test_estimators_never_touch_counterfactuals` (source-level) |
| DM biased and confidently wrong | `test_direct_method_is_biased_and_confidently_wrong` |
| IPS unbiased on average across 5 independent worlds | `test_ips_is_unbiased_on_average_across_worlds` |
| DR survives a deliberately biased outcome model | `test_dr_survives_a_biased_outcome_model` |
| Estimated ledger covers oracle at ε ∈ {2%, 5%, 10%, 20%} | `test_estimated_ledger_covers_truth_across_exploration_rates` |
| Intervals narrow monotonically with exploration | `test_more_exploration_narrows_the_interval_monotonically` |
| Zero propensity → zero weight, never NaN | fixed Day 4 |
| `netlift estimators` CLI | manual run |
| `estimators.md` incl. why contraction was deliberately **not** implemented | written before the code |
| **51 tests pass, ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Day 4 closed cleanly.

## Next — Day 5 (27 Aug): the money slide

**Docs first:** `01-methodology/evaluation-protocol.md` — the four numbers, how each is estimated,
and **what result would falsify the thesis**, stated operationally.

Then `uv run netlift bias-demo`: one reproducible command that prints, from a fixed seed —

```
dashboard reports        +Rs X
truth                    -Rs Y          overstatement N%
doubly-robust estimate   -Rs Z          within W% of truth, CI [...]
```

Freeze it. Everything after Day 5 is the product half.

**This is the 27 Aug checkpoint.** Current read: **low risk** — both halves already work
independently, so Day 5 is presentation and a falsification section, not new machinery. P2 (uplift)
looks safe.

## Known-broken / rough edges

- `netlift priors` skips nested values without a `value`/`low` key. Cosmetic; fix Day 7.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- `margin_sensitivity` hardcodes rng seed 77 rather than taking it from the scenario.
- Rupee estimates are much noisier than rate estimates (heavy-tailed order value). Honest and
  documented, but it means the *headline rupee figure* needs ε≥10% to be worth quoting.
- Contact/intervention actions exist in the simulator but no policy selects them yet — P2, Day 10.
  `contact_spend` is still always ₹0.
- Bootstrap is 500 resamples in a Python loop; ~2s per estimate. Fine now, may need vectorising if
  the dashboard calls it live on Day 11.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift incumbent && uv run netlift estimators
```

Expect 51 passing tests, then six tables.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | 🟢 Day 4/5 done |
| B — Decision engine | 28–31 Aug | ⚪ not started |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

## Blocked on the human (not on code)

- [ ] Razorpay **test-mode** API keys → `.env`. Needed by Day 9.
- [ ] `ANTHROPIC_API_KEY` → `.env`. Needed by Day 8; deterministic fallback exists.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional; priors already calibrate.
- [ ] Create the public GitHub repo and push.
