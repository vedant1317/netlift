# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> It describes the present, not the history. History lives in
> [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-23, end of Day 1
- **Days elapsed:** 1 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule

## Where we are

Day 1 of the plan: repository scaffolded, toolchain working, and the entire `00-problem`
documentation section written in full. No modelling code yet — **by design**, see
[ADR-0001](../02-architecture/adr/0001-build-eval-harness-before-model.md). The evaluation harness
(Days 2–5) is the next and most important work.

## Done and verified

| Item | Verified by |
|---|---|
| Repo scaffold, git initialised | `find . -type d` |
| Python 3.12 toolchain via `uv`, all deps installed | `uv sync` clean |
| `netlift` CLI entry point | `uv run netlift version` → `netlift 0.1.0 (seed=20260905)` |
| Seeded RNG + priors loader (`src/netlift/config.py`) | `uv run netlift priors` renders the table |
| `data/priors.yaml` — sourced empirical priors, ASSUMPTIONs labelled | parses under `uv run` |
| `docs/00-problem/` — problem statement, market research, gap analysis | written, sources cited |
| `CLAUDE.md` cold-start pointer | — |
| `docs/README.md` index and reading order | — |
| ADR-0001 (harness before model), ADR-0002 (LLM scope) | — |
| README.md — judge-facing, states scope limits honestly | — |
| `docs/04-operations/setup.md` — clean-clone instructions | followed literally below |
| `docs/04-operations/razorpay-integration.md` — what test mode does/doesn't expose | sources checked 2026-08-23 |
| `docs/04-operations/runbook.md` — claim → command mapping | — |
| `docs/05-future/open-questions.md` — each with a resolution criterion | — |
| Stubs for all scheduled docs; every internal link resolves | link checker, 0 broken |
| `ruff` clean | `uv run ruff check .` |

## In flight

Nothing mid-edit. Day 1 closed cleanly.

## Next — Day 2 (24 Aug): simulator core

**Write the docs first** ([ADR-0001 rationale](../02-architecture/adr/0001-build-eval-harness-before-model.md)):

1. `docs/01-methodology/simulator-dgp.md` — the causal graph and every distribution's source
2. `docs/02-architecture/lld/sim.md` — module contract
3. ADR-0003 — simulator over real data (why synthesis is the instrument, not a shortcut)

Then build `src/netlift/sim/`:

- `world.py` — causal DGP. Latent customer intent, address quality, courier reliability, category,
  order value. **Every generated order must carry its true outcome under *ship*, *block*, and each
  intervention.** That is the whole point: the counterfactual has to be visible so the estimators
  can be validated against it.
- `ground.py` — fit marginals to `data/priors.yaml`; assert the generated COD RTO rate lands near
  the sourced 0.26 with the 0.18–0.35 city spread.

**Acceptance for Day 2:** generate 50k orders, and a test asserts the realised marginal RTO rate
matches `priors.yaml` within tolerance. If the simulator doesn't reproduce the sourced base rates,
nothing downstream is credible.

## Known-broken / rough edges

- `uv run netlift priors` skips nested values without a `value`/`low` key, so
  `economics.contact_cost` and `economics.rto_cost_components` don't render. Cosmetic; fix when the
  economics module lands on Day 7.
- Two claims in `market-research.md` are marked **UNVERIFIED** and are blocked from the pitch until
  sourced: the ₹5–10 per-contact cost, and the "one action per RTO risk type" constraint.
- No tests yet. First tests arrive Day 2 with the simulator.

## Verify current state in one command

```bash
uv sync && uv run netlift version && uv run netlift priors
```

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | 🟢 Day 1/5 done |
| B — Decision engine | 28–31 Aug | ⚪ not started |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

**Next hard checkpoint — 27 Aug:** if the bias demonstration isn't producing a clean number by end
of day, cut P2 (uplift) entirely. Do not negotiate with this checkpoint.

## Blocked on the human (not on code)

- [ ] Generate **Razorpay test-mode** API keys (Dashboard → Account & Settings → API Keys, with Test
      mode selected) and put them in `.env`. Needed by Day 9, not before.
- [ ] Set `ANTHROPIC_API_KEY` in `.env` for the address scorer. Needed by Day 8. A deterministic
      fallback exists, so this is not blocking.
- [ ] Download the Kaggle India multi-partner delivery logistics dataset into `data/raw/`
      (needs a Kaggle account). Deferred from Day 1 — `priors.yaml` already carries published base
      rates from named sources, which is what Day 2 actually consumes.
- [ ] Create the public GitHub repo when ready to push.
