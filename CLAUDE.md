# CLAUDE.md — read this before touching anything

You are picking up **NetLift**, a solo hackathon build with a hard deadline of **5 Sep 2026**.
This file exists so that a session with *zero prior context* can be productive rather than
confidently wrong.

## Cold start, in order

1. `docs/README.md` — what this project is and the reading order.
2. `docs/03-build/status.md` — **the resume point.** What is done, what is in flight and exactly
   where it stopped, what is next. Always read this before planning any work.
3. `docs/00-problem/problem-statement.md` — the thesis. If you do not understand *why* the
   evaluation harness was built before the model, you will "helpfully" break the entire premise.

Then read the LLD for whichever module you are about to touch, in `docs/02-architecture/lld/`.

## The one thing you must not get wrong

This project's entire claim is that **the incumbent way of measuring RTO prevention is invalid**,
because it counts blocked orders as averted returns and a blocked order has no observed outcome.
Every number this repo produces must be defensible under that scrutiny.

Concretely, do not:

- Report any metric computed over blocked/suppressed orders as if the outcome were known.
- Train or evaluate on shipped-only data without accounting for the selection.
- Remove or weaken the randomised exploration arm because it "loses money" — it is what makes the
  data honest.
- Replace a counterfactual estimate with an observational one because it is simpler or looks better.

If a change would make a headline number larger but less defensible, it is wrong.

## Working rules

- **Docs are part of the change, not a follow-up.** A module's `docs/02-architecture/lld/*.md` is
  written before or alongside its code. A real fork in the road gets an ADR in
  `docs/02-architecture/adr/` **on the day the decision is made** — ADRs are never edited after
  acceptance; supersede them with a new one instead.
- **End every working session** by rewriting `docs/03-build/status.md` (rewrite, do not append) and
  appending to `docs/03-build/decisions-log.md` and `docs/03-build/failures.md`.
- `docs/03-build/failures.md` is a **graded submission field** ("what broke and how I got out").
  Write the entry when the bug is fresh; it cannot be reconstructed later.
- **Every external claim carries a URL and the date it was checked.** Unsourced market claims are a
  liability — judges will spot-check them.
- **Determinism:** every run seeds from `NETLIFT_SEED`. A figure that cannot be regenerated from a
  clean clone does not go in the pitch.
- Never commit real keys. Razorpay **test mode only**.

## Environment

Python 3.12 via `uv` (system python is 3.9 — do not use it). `uv sync` then `uv run netlift --help`.
Setup detail lives in `docs/04-operations/setup.md`. No Docker on this machine.
