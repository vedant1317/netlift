# LLD — `api/`

**Status:** implemented Day 11 · **Depends on:** precomputed artifacts, `pipeline.DecisionPath`

A thin FastAPI layer. Two kinds of endpoint: **recorded** results read from JSON artifacts, and one
**live** endpoint that runs the decision path per order.

## Why the split

The honest numbers are expensive to compute — bootstrap resampling, five-world comparisons, T-learner
fits. Computing them per request would make the UI slow and non-deterministic across reloads, which
for a demo about honest measurement would be an unfortunate irony. They are precomputed at a fixed
seed by `netlift build-artifacts`; see [data-model.md](../data-model.md).

## Endpoints

| Method | Path | Source | Returns |
|---|---|---|---|
| GET | `/api/health` | — | status, artifact freshness, whether external APIs are live |
| GET | `/api/ledger` | artifact | Four-number ledger, oracle vs estimated, with intervals |
| GET | `/api/bias` | artifact | Naive vs DR vs truth; the block-rate sweep |
| GET | `/api/calibration` | artifact | Region-wise ECE, decision band, reliability curve |
| GET | `/api/gates` | artifact | All five gates (F1–F3, ADR-0007, ADR-0008) and their outcomes |
| GET | `/api/queue?limit=N` | **live** | Per-order decisions with rupee justifications |
| GET | `/api/order/{id}` | **live** | One order's full decision, economics, address note |

## Invariants

1. **Artifact endpoints never compute.** If an artifact is missing, the endpoint returns 503 with
   the command that would build it — never a silently different number computed a second way.
2. **Every artifact carries its seed and build command.** A number on screen must be traceable to a
   command a judge can run.
3. **The API never decides differently from the CLI.** Both call `pipeline.DecisionPath`. A second
   decision path would be a second thing to keep honest.
4. **No credentials required.** Every endpoint works with no Razorpay key and no LLM key, because
   the whole result set does.

## What this module must never do

- **Never recompute an artifact on request** to paper over a missing file.
- **Never expose a potential outcome.** The oracle numbers in artifacts are *precomputed results*
  presented as ground truth for comparison; the live endpoints run the product path only.
- **Never hold business logic.** Decisions come from `decide/` via `pipeline.py`.

## Edge cases

| Case | Behaviour |
|---|---|
| Artifacts not built | 503 with `uv run netlift build-artifacts` in the message |
| Unknown order id | 404 |
| `limit` beyond the population | Clamped to what exists |
