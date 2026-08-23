# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-09-05, Day 14 — **deadline day**
- **Overall:** ✅ **Complete.** Everything I can do is done. What remains needs the human:
  [YOUR-TODO.md](../../YOUR-TODO.md).

## State

```
uv sync && uv run netlift verify     →  All 8 steps passed in 6.5 min, no credentials
```

150 tests, ruff clean, 41 documentation files with every internal link resolving, 15 commits.
Verified reproducing **figure for figure from a clean clone** on 2026-09-04.

## What the project says

1. **The incumbent metric has no interior optimum.** `naive_saving` sums non-negative costs over
   the blocked set, so its maximum is "block everything". Parameter-free — it follows from the
   definition, not from this simulator. Following it destroys ₹374,217 while reporting 4.1×
   improvement.
2. **The honest ledger is recoverable** from a decision log alone via a logged exploration arm:
   false-positive rate **63.8% [61.2%, 66.7%]** against a true 62.7%. The obvious approach returns
   an interval 30× narrower that does not contain the truth.
3. **Per-order EV beats a tuned risk threshold** by ₹215,337 (4.2σ) at thin margins, ties at 30%.
   Break-even varies 2.6× more than risk, so a risk threshold measures along nearly the wrong axis.
4. **Two of five pre-registered gates failed and were honoured** — the address scorer
   ([ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md)) and uplift
   targeting ([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)). The two pillars
   the plan marked cuttable on day one are exactly the two that failed.
5. **The best finding needs no model:** IVR → WhatsApp took propensity targeting from ₹128,425 to
   ₹355,139.

## Shipped

| | |
|---|---|
| `sim/` | Causal simulator, counterfactuals visible, calibrated numerically to published base rates |
| `eval/` | Naive metric, oracle ledger, four off-policy estimators, F3 and P2 comparisons |
| `models/` | Risk model + calibration diagnostics (deliberately not applied — ADR-0005) |
| `decide/` | Per-order economics, EV policy, honest bucket tuner |
| `llm/` | Address scorer + real deterministic fallback (features dropped — ADR-0007) |
| `uplift/` | T-learner + budget assignment (not deployed — ADR-0008) |
| `adapters/` | Razorpay test mode, real HMAC webhook verification, recorded fixtures |
| `pipeline.py` | Webhook → verify → score → decide → act, idempotent per order |
| `api/` + `web/` | FastAPI + React dashboard, five screens, one process |
| `docs/` | 41 files: problem, methodology, HLD/LLD, 8 ADRs, runbook, roadmap, 11 failure entries |

## Known limitations (accepted and stated, not fixed)

- **Neither external API called live** — no Razorpay key, no `ANTHROPIC_API_KEY`. Webhook signature
  verification is real HMAC and fully exercised offline. Stated in the README.
- **Both null results are conditional** on parameters we chose, and each names the number a merchant
  should measure to decide. They say "we cannot settle this", not "this doesn't work".
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED** and barred from the
  pitch.
- Dashboard bundle 607 kB (Recharts). `netlift priors` skips values without a `value`/`low` key.
  Two analyses hardcode rng seed 77. AUC comparison dropped from the pitch rather than reconciled
  late.

## The one lesson, if there is one

Eleven failure entries, one per build day. **Every bug that cost real time was silent and produced
plausible numbers.** Day 2 calibrated against a 30-sample draw that did not transfer — a miniature
version of the exact problem this project criticises. Day 4's estimator got worse with more data
because it was compared against a subtly different question. Day 8's baseline already contained the
answer. Day 12's decisions were not idempotent, so a retried webhook would have corrupted the
propensity log that everything else rests on. None raised an exception.

They were caught because the numbers had to agree with each other, and because two of them were
gates set before the code existed. That is what the harness is for.

## Remaining — human only

**[YOUR-TODO.md](../../YOUR-TODO.md)**: push to GitHub · record the video
([script ready](video-script.md)) · submit. Optionally add the two API keys to remove the
"never called live" caveat.
