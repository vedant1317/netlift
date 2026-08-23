# LLD — `web/`

**Status:** implemented Day 11 · **Stack:** React 19 + Vite 6 + Tailwind 4 + Recharts

Five screens. Built to `web/dist` and served by the API, so the demo is one command.

## Screens

| Tab | Source | Shows |
|---|---|---|
| **Live queue** | `/api/queue` — live | Per-order decisions with rupee justifications and the exploration arm |
| **The ledger** | artifact | Four numbers with intervals, oracle vs estimated, plus the dashboard metric |
| **Why the metric fails** | artifact | Block-rate sweep (truth vs reported) and the estimator comparison |
| **Calibration** | artifact | Region-wise ECE, the decision band, reliability curve |
| **Gates** | artifact | All five pre-registered gates and their outcomes |

## Invariants

1. **Every panel handles loading, error, and "artifact not built" explicitly.** A blank box is the
   worst failure mode for a dashboard about honest measurement, so `ErrorBoundary` renders the
   stack rather than nothing.
2. **Every recorded panel shows its provenance** — the seed and the CLI command that reproduces it.
   Nothing on screen is unattributable.
3. **The header states which external APIs are live.** If the address scorer is running on its
   deterministic fallback, the page says so.
4. **The Gates screen exists to show the failures.** Two of five gates failed; burying them would
   undercut everything else on the site.

## What this must never do

- **Never compute a headline number in the browser.** The UI renders what the harness produced.
- **Never hide a caveat that the CLI states.** Address features are labelled explainability-only in
  the queue, because they are out of the model (ADR-0007).

## Running

```bash
npm --prefix web install && npm --prefix web run build   # once
uv run netlift build-artifacts                            # ~17s
uv run netlift serve --port 8123
```

Dev mode (`npm --prefix web run dev`) proxies `/api` to port 8000.

## Known rough edges

- Bundle is ~607 kB (174 kB gzipped), almost all Recharts. Fine for a local demo; would want
  code-splitting for anything public.
- No routing — tab state is local. Deep links to a screen are not supported.
- The live queue fetches once on mount; there is no polling.
