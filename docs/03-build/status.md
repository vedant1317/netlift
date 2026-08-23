# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-25, end of Day 3
- **Days elapsed:** 3 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule, ahead on the argument

## Where we are

**The core claim is now demonstrated, not asserted.** The incumbent policy has been replicated from
Razorpay's documented risk reasons, deployed on simulated orders, and measured two ways: as the
dashboard would measure it, and as the truth actually is.

Headline (n=60,000, 18% block rate):

| | |
|---|---|
| Dashboard reports | **+₹2,269,847 saved** |
| Charitable variant (risk-weighted) | +₹858,916 |
| Truth (oracle) | **−₹1,480,579** |
| False-positive rate | **62.7%** |

**Read the framing carefully before quoting it.** The *sign* of the true figure depends on
contribution margin, which is an `ASSUMPTION`. The defensible claim is the invariance: true net
value changes sign across a plausible margin range while the dashboard figure does not move at all.
See [failures.md, Day 3](failures.md#2026-08-25--day-3) — this was nearly a serious overclaim.

Second finding, and possibly the better one: under a **perfect** risk model, blocking 18% still
gives a **54.3%** false-positive rate. False positives are not a model-quality problem.

Still no NetLift risk model — by design ([ADR-0001](../02-architecture/adr/0001-build-eval-harness-before-model.md)).

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–2** — repo, docs, priors, calibrated simulator with visible counterfactuals | 18 tests |
| `sim/policies.py` — incumbent replica, exploration arm, **decision log** | 17 more tests |
| Decision log leaks no potential outcomes | `test_decision_log_contains_no_potential_outcomes` |
| Deterministic incumbent has zero overlap; ε-arm restores it | `test_deterministic_policy_has_no_overlap` |
| Propensity stored as sampled, never recomputed | `test_logged_propensity_matches_the_sampled_action` |
| Replica is a fair strawman: AUC **0.608** vs oracle ceiling **0.677** | `test_replica_scorer_is_a_fair_strawman` |
| `eval/naive.py` — both readings of the dashboard metric | — |
| Naive metric can never understate (structural) | `test_naive_metric_can_never_understate` |
| Dashboard metric invariant to margin | `test_dashboard_metric_is_invariant_to_margin` |
| False-positive floor >35% even with a perfect model | `test_false_positives_are_not_a_model_quality_problem` |
| `eval/ledger.py` — oracle four-number ledger + sensitivity analyses | 4 tests |
| `netlift incumbent` CLI — the money slide, v1 | manual run |
| `causal-framing.md`, `hld.md`, `lld/eval.md` | written before the code |
| **35 tests pass, ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Day 3 closed cleanly.

## Next — Day 4 (26 Aug): the estimators

**Docs first:** `01-methodology/estimators.md` — derivations, assumptions, and explicitly what each
estimator *cannot* tell you.

Then `src/netlift/eval/estimators.py`:

1. **IPS** and **SNIPS** — inverse propensity weighting over the exploration arm.
2. **Doubly-robust** — outcome model + IPS correction; unbiased if *either* is right.
3. **Lakkaraju contraction** — compares against the incumbent policy directly.
4. Bootstrap confidence intervals on all of them.

**The hard constraint:** `estimators.py` may import from the decision log and nothing else. A test
must assert it never touches a potential outcome. That separation is what makes Day 5's validation
mean anything.

**Acceptance for Day 4:** each estimator recovers the oracle ledger's `net_rupees` within tolerance,
from the log alone. Estimators that fail their own unbiasedness test do not go in the pitch.

## Known-broken / rough edges

- `netlift priors` still skips nested values without a `value`/`low` key. Cosmetic; fix Day 7.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- `margin_sensitivity` re-runs `log_decisions` per margin rate with a hardcoded rng seed (77).
  Correct but inelegant; the seed should come from the scenario.
- No temporal dynamics, no fraud typology, address defects are flags not text (Day 8).
- Contact/intervention actions exist in the simulator but no policy chooses them yet — that arrives
  with P2 on Day 10. `contact_spend` is currently always ₹0.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift incumbent
```

Expect 35 passing tests and four tables ending in the false-positive floor.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | 🟢 Day 3/5 done |
| B — Decision engine | 28–31 Aug | ⚪ not started |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

**Next hard checkpoint — 27 Aug:** if the bias demonstration isn't producing a clean number by end
of day, cut P2 (uplift). Current read: the oracle half already works, so the risk is concentrated in
the estimators landing on Day 4.

## Blocked on the human (not on code)

- [ ] Razorpay **test-mode** API keys → `.env`. Needed by Day 9.
- [ ] `ANTHROPIC_API_KEY` → `.env`. Needed by Day 8; deterministic fallback exists.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional; priors already calibrate.
- [ ] Create the public GitHub repo and push.
