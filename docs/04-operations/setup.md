# Setup — clean clone to running

Assumes nothing is installed except `git`. Verified on macOS (Apple Silicon), 2026-08-23.

## 1. Prerequisites

**`uv`** — the only hard requirement. Python 3.12 is installed *by* `uv`; do not use the system
Python (macOS ships 3.9, which this project does not support).

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Node 20+ is needed only for the dashboard (`web/`), which lands Day 11.

## 2. Install

```bash
git clone <repo-url> netlift
cd netlift
uv sync
```

`uv sync` reads `.python-version` (3.12), creates `.venv/`, and installs pinned dependencies.

## 3. Verify

```bash
uv run netlift version     # -> netlift 0.1.0 (seed=20260905)
uv run netlift priors      # -> the sourced priors table
```

If both work, the toolchain is correct.

## 4. Optional credentials

Everything below is optional — the simulator and evaluation harness run with no credentials at all,
which is deliberate: **the core result must be reproducible by a judge who has no API keys.**

```bash
cp .env.example .env
```

| Variable | Needed for | Without it |
|---|---|---|
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` | Live test-mode demo path (Day 9) | Adapter runs against recorded fixtures |
| `RAZORPAY_WEBHOOK_SECRET` | Webhook signature verification | Webhook path is skipped |
| `ANTHROPIC_API_KEY` | LLM address scorer (Day 8) | Deterministic heuristic fallback runs instead |
| `NETLIFT_SEED` | Sensitivity runs | Defaults to `20260905` |

**Razorpay keys must be test mode.** Dashboard → Account & Settings → API Keys, with the mode
toggle set to **Test**. Test and live keys are separate; a `rzp_test_` prefix is the check. Never
commit `.env`.

## 5. Reproducing the headline results

See [runbook.md](runbook.md) — every figure and number in the pitch has a command that regenerates
it from a fixed seed.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `OSError: Readme file does not exist` during `uv sync` | Building without `README.md` present | Ensure a full clone, not a partial checkout |
| `ModuleNotFoundError: No module named 'yaml'` | Running system `python3` instead of the venv | Prefix everything with `uv run` |
| `uv sync` picks Python 3.9 | `.python-version` missing | `uv python install 3.12` then re-sync |
