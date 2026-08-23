# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-09-03, end of Day 12
- **Days elapsed:** 12 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 **Feature-complete and frozen.** Days 13–14 are writeup, video and submission.

## Where we are

Everything builds, runs, and is verifiable from a clean clone with **no credentials**:

```bash
uv run netlift verify      # runs every claim, ~8 minutes
```

Eight steps: the full test suite, then each headline result re-derived rather than read from a
file. It ends by stating that two of five pre-registered gates failed and were honoured.

The dashboard is built and served from one process (`uv run netlift serve --port 8123`), verified
rendering in a real browser across all five screens.

## What the project says, in order

1. **The incumbent metric has no interior optimum.** `naive_saving` sums non-negative costs over the
   blocked set, so its maximum is "block everything". Parameter-free — it follows from the
   definition. Following it destroys ₹374,217 while reporting a 4.1× improvement.
2. **The honest ledger is recoverable** from a decision log alone, via a logged exploration arm:
   false-positive rate 63.8% [61.2%, 66.7%] against a true 62.7%.
3. **Per-order EV beats a tuned risk threshold** at thin margins (+₹215,337, 4.2σ) and ties at 30%.
   Break-even varies 2.6× more than risk does, so a risk threshold measures along nearly the wrong
   axis.
4. **Two pillars failed their gates and were dropped** — the address scorer and uplift targeting.
5. **The best single finding needs no model:** switching confirmation calls IVR → WhatsApp took
   propensity targeting from ₹128,425 to ₹355,139.

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–11** — harness, decision engine, adapters, dashboard | 148 tests |
| `netlift verify` — re-derives every claim end to end | manual run, 8/8 |
| Decisions are **idempotent per order** | `test_the_same_order_always_gets_the_same_decision` |
| Exploration still varies across orders | `test_exploration_still_varies_across_orders` |
| `docs/05-future/` complete — roadmap, cut log, open questions | — |
| **150 tests pass, ruff clean** | `uv run pytest` |

## In flight

Nothing. The build is frozen — Days 13–14 are writeup and submission only.

## Next — Day 13 (4 Sep): the submission

1. **README final pass** — it is the judge's first screen and has grown organically.
2. **`docs/03-build/video-script.md`** — shot-by-shot, with exact commands and timings.
3. **Docs consistency pass** — every link resolves, every LLD matches shipped code, `setup.md`
   works from a clean clone.
4. **Clean-clone test** — fresh directory, `uv sync`, `netlift verify`. If it fails there, the repo
   URL is worthless.

## Known-broken / rough edges (accepted, not fixing)

- Neither external API exercised live — no Razorpay key, no `ANTHROPIC_API_KEY`. Stated in the
  README. See [YOUR-TODO.md](../../YOUR-TODO.md).
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED** and are barred from
  the pitch.
- Dashboard bundle is 607 kB, almost all Recharts. Fine for a local demo.
- `netlift priors` skips nested values without a `value`/`low` key. Cosmetic.
- `block_rate_sweep` and `margin_sensitivity` hardcode rng seed 77.
- Test suite ~6 min; `-m slow` adds more.
- Model AUC 0.588 held-out on shipped orders vs the incumbent replica's 0.608 on the full
  population — different evaluation sets. **Decision: drop the comparison from the pitch** rather
  than reconcile it late.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | ✅ complete |
| B — Decision engine | 28–31 Aug | ✅ complete |
| C — Uplift + surface | 1–3 Sep | ✅ complete |
| D — Ship | 4–5 Sep | 🟡 next |

## Blocked on the human

See **[YOUR-TODO.md](../../YOUR-TODO.md)** — the single list. Summary: push to GitHub, record the
video, submit. Optionally add the two API keys to remove the "never called live" caveat.
