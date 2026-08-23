# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> It describes the present, not the history. History lives in
> [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-24, end of Day 2
- **Days elapsed:** 2 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule

## Where we are

The **simulator is built and grounded**. It generates COD orders in which every counterfactual is
visible — what each order would do under ship, block, and each of four interventions — with
marginals calibrated numerically to published Indian logistics base rates.

Still no risk model, by design ([ADR-0001](../02-architecture/adr/0001-build-eval-harness-before-model.md)).
Next comes the incumbent-policy replica and the naive metric it produces, then the estimators.

## Done and verified

| Item | Verified by |
|---|---|
| **Day 1** — repo, toolchain, `docs/00-problem/` in full, priors, ADR-0001/0002 | `uv run netlift priors` |
| `sim/world.py` — causal DGP with coupled potential outcomes | 18 tests |
| `sim/ground.py` — numeric calibration to published base rates + validation | `uv run netlift simulate` |
| Calibration solved, not tuned: **β₀ = −2.6207, σ_city = 0.3140** | `test_calibration_is_solved_not_hardcoded` |
| Realised COD RTO rate **0.2604** vs sourced 0.26 | `test_marginal_rto_matches_published_rate` |
| City spread **0.185 → 0.349** vs sourced 0.18–0.35 | `test_city_spread_matches_published_range` |
| Prepaid conversion collapses RTO to **0.019** vs sourced 0.02 | `test_prepaid_conversion_collapses_rto` |
| Heterogeneous treatment effects incl. sleeping dogs (**+0.162**) | `test_sleeping_dogs_have_adverse_effect` |
| No latent leakage into the model-facing feature frame | `test_no_latent_leakage` |
| Calibration transfers to unseen samples | `test_calibration_transfers_to_fresh_samples` |
| Calibration cached with auto-invalidating fingerprint (9.5s → 0.2s) | timed |
| `netlift simulate` CLI with a pass/fail grounding table | manual run |
| ADR-0003, `simulator-dgp.md`, `lld/sim.md` | written before the code |
| **18 tests pass, ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Day 2 closed cleanly.

## Next — Day 3 (25 Aug): the incumbent policy and the naive metric

**Docs first:** `01-methodology/causal-framing.md`, first draft of `02-architecture/hld.md`.

Then `src/netlift/sim/policies.py`:

1. **Incumbent-policy replica** — a risk-bucket blocker reconstructed from Razorpay's *documented*
   risk reasons (address defects, low prepaid history, high-RTO ZIP). Not their model; their
   documented logic. It must **log propensities at decision time** — without those the off-policy
   estimators on Day 4 have nothing to work with.
2. **`eval/naive.py`** — compute "Cost Saved by COD Intelligence" exactly as the dashboard does:
   every blocked order scored as an averted RTO. This is the strawman the whole project beats.
3. The ε-exploration arm: ship a logged fraction of high-risk orders anyway.

**Acceptance for Day 3:** the naive metric produces a large, confident, *wrong* number on the
simulated population — and because the simulator knows the truth, we can already say by how much.
That number is the first version of the money slide.

## Known-broken / rough edges

- `uv run netlift priors` still skips nested values without a `value`/`low` key, so
  `economics.contact_cost` and `rto_cost_components` don't render. Cosmetic; fix Day 7.
- Two claims in `market-research.md` remain **UNVERIFIED** and barred from the pitch: the ₹5–10
  per-contact cost, and "one action per RTO risk type".
- Simulator has no temporal dynamics, no fraud typology, and address defects are flags rather than
  text. Free-text addresses land Day 8 with the LLM scorer. All documented in
  [simulator-dgp.md §6](../01-methodology/simulator-dgp.md).
- `test_calibration_raises_rather_than_fudging` constructs a config via `__class__(...)`, which is
  clumsy. Tidy when convenient.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift simulate --n 50000
```

Expect 18 passing tests and a grounding table where every row reads OK.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | 🟢 Day 2/5 done |
| B — Decision engine | 28–31 Aug | ⚪ not started |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

**Next hard checkpoint — 27 Aug:** if the bias demonstration isn't producing a clean number by end
of day, cut P2 (uplift) entirely. Do not negotiate with this checkpoint.

## Blocked on the human (not on code)

- [ ] Generate **Razorpay test-mode** API keys → `.env`. Needed by Day 9.
- [ ] Set `ANTHROPIC_API_KEY` → `.env`. Needed by Day 8; deterministic fallback exists.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional — `priors.yaml` already carries the published
      base rates the simulator consumes, and Day 2 proved they calibrate.
- [ ] Create the public GitHub repo and push.
