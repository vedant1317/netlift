# Data model

**Status:** resolved Day 11 · **Decision: no database.**

Deferred from Day 6 with the note that writing a schema doc for a database that does not exist
would be fiction. On Day 11, with the API in front of me, the answer is that it still does not need
one.

## What the system actually stores

| Thing | Where | Why not a database |
|---|---|---|
| Simulated populations | in-memory `pandas`, optionally parquet | Regenerated deterministically from a seed in ~1s |
| Decision logs | in-memory `pandas` | Same |
| Calibration solution | `data/processed/calibration.json` | One pair of floats, fingerprinted |
| LLM address assessments | `data/processed/address_cache.json` | Keyed by prompt version + address hash |
| **Dashboard data** | `data/processed/artifacts/*.json` | Precomputed; see below |

Everything the dashboard shows is derived from a fixed seed. A database would add a service to the
setup instructions, a migration story, and a second source of truth — and buy nothing, because
there is no state that outlives a run.

## Why the dashboard reads precomputed artifacts

The honest numbers are expensive. The bootstrap is 500 resamples in a Python loop (~2s per
estimate), the F3 comparison builds five worlds, and the uplift gate fits five T-learners. Serving
those from a request handler would make the UI slow and, worse, **non-deterministic across
reloads** — a judge refreshing the page would see the numbers move.

So `netlift build-artifacts` computes everything once at a fixed seed and writes JSON. The API
serves those files. The live queue is the one exception: it is a per-order model call, fast enough
to compute on demand.

**Consequence to state plainly:** the dashboard shows *recorded* results, not a live computation.
Every artifact carries the seed and the command that produced it, and the runbook maps each screen
back to a CLI command a judge can run themselves.

## The one contract worth writing down

The **decision log** is the schema that matters, and it is already specified in
[`lld/sim.md`](lld/sim.md): `LOG_CORE_COLUMNS + OBSERVED_COLUMNS`, an allowlist. If this project
ever grew a database, that would be the table — and its one non-obvious column is `propensity`,
which must be **written at decision time and never recomputed**
([causal-framing §5](../01-methodology/causal-framing.md)).

## If it did need a database

SQLite, one table mirroring the decision log, `order_id` primary key, an index on
`(would_block, action)` for the ledger query. Not Postgres: single-writer, single-user, and the
setup cost is the point.
