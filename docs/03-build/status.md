# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-25 — post-MVP audit of the two failed gates
- **Overall:** ✅ **Complete and shipping.** What remains needs the human:
  [YOUR-TODO.md](../../YOUR-TODO.md).

## State

```
uv sync && uv run netlift verify     →  all steps pass, no credentials required
uv run pytest                        →  full suite green
```

45 documentation files, ruff clean. Verified reproducing **figure for figure from a clean clone**.

**Every gate figure is now computed by code that runs.** Until 2026-08-25 the address gate's numbers
existed only as string literals in `cli.py` — see [ADR-0010](../02-architecture/adr/0010-executable-address-gate.md).

## What the project says

1. **The incumbent metric has no interior optimum.** `naive_saving` sums non-negative costs over
   the blocked set, so its maximum is "block everything". Parameter-free — it follows from the
   definition, not from this simulator. Following it destroys ₹374,217 while reporting 4.1×
   improvement.
2. **The honest ledger is recoverable** from a decision log alone via a logged exploration arm:
   false-positive rate **63.8% [61.2%, 66.7%]** against a true 62.7%. The obvious approach returns
   an interval 30× narrower that does not contain the truth.
3. **Per-order EV beats a tuned risk threshold at every margin tested** — ₹192,562 at 10%
   (p<0.0001), ₹24,698 at 20% (p=0.0003), ₹5,195 at 30% (p=0.014). Break-even varies 2.6× more than
   risk, so a risk threshold measures along nearly the wrong axis. *The 30% case read as a tie until
   2026-08-25; see "What changed" below.*
4. **Two of five pre-registered gates failed and were honoured** — the address scorer
   ([ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md), corrected by
   [ADR-0010](../02-architecture/adr/0010-executable-address-gate.md)) and uplift targeting
   ([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)). The two pillars the plan
   marked cuttable on day one are exactly the two that failed.
5. **The best finding needs no model:** IVR → WhatsApp took propensity targeting from ₹115,571 to
   ₹355,108 — **3.1×**, with no machine learning at all.

## What changed on 2026-08-25 — read this before trusting any earlier figure

I audited the two failed gates on the theory that **a gate can fail for a bad reason as easily as a
good one**. Four defects came out, three of them the same shape: *a claim was recorded, cited, and
believed, while the thing it described was not true.*

| # | Defect | Where it landed |
|---|---|---|
| 1 | The statistic deciding four gates was an effect size thresholded as if it were a significance level. At n=5 that threshold bought **p = 0.116**. | [ADR-0009](../02-architecture/adr/0009-paired-t-test-not-sigma.md) |
| 2 | **ADR-0007's decision was never implemented.** `FEATURES = OBSERVED_COLUMNS` kept seven address columns in the model — six of them the simulator's own ground-truth flags, which the ADR itself calls *"unavailable in reality"*. | [ADR-0010](../02-architecture/adr/0010-executable-address-gate.md) |
| 3 | The address gate's published table was **string literals**; nothing computed it. Recomputed, the decision value is +₹6,522 (sd 8,334), not the published +₹508 ± 1,931. | ADR-0010 |
| 4 | The test enforcing all this **could not fail** — it guarded `addr_*` (never in `FEATURES`, and unable to be) while the real columns are `address_*`. | ADR-0010 |

**Consequences for the numbers.** Changing the statistic flipped no verdict. Removing the leaked
oracle features flipped one: **F3 at a 30% margin went from *tie* to *EV wins*.** The effect got
*smaller* (₹7,011 → ₹5,195) while the interval got ~4× tighter — the oracle features were adding
between-world variance to both arms and swamping a small real difference. Re-checked at **n=10:
+₹5,738, p=0.0008, none of ten worlds negative.**

The uplift gate metric is unchanged to every digit: at a ₹1/order budget the WhatsApp arms contact
essentially everyone, so risk *ranking* — the only thing `RiskModel` affects there — has nothing to
do. Only the IVR baseline moved.

**Anything in this repo dated before 2026-08-25 that depends on `RiskModel` was computed with
oracle features and should not be trusted.** The ADRs of that period are deliberately left standing
with their original numbers; the corrections live in ADR-0009 and ADR-0010.

## Shipped since the MVP

| | |
|---|---|
| `eval/stats.py` | The one paired t-test every gate is decided by. No domain knowledge; raises on degenerate input rather than returning `inf` and passing |
| `eval/address_gate.py` | The ADR-0007 gate, executable. Four feature-set arms, held out, with `blast_radius_*` measuring what honouring the decision costs |
| `eval/uplift_boundary.py` | ADR-0008's reversal condition made executable: a λ sweep over *alternative* worlds asking how observable sleeping dogs would have to be. **λ=0 verified bit-identical to the shipped world** |
| `tests/test_invariants.py`, `tests/test_determinism.py` | Runtime oracle-boundary checks, seed determinism, decision idempotency — the properties whose absence let defects 2 and 4 survive |
| Dashboard gates panel | A gate is now an **interval against zero** with per-world ticks, not a scalar against a threshold. The word "sigma" appears nowhere in the UI |

## Known limitations (accepted and stated, not fixed)

- **Neither external API called live** — no Razorpay key in CI, no `ANTHROPIC_API_KEY`. Webhook
  signature verification is real HMAC and fully exercised offline. The address scorer's LLM path
  remains **unexecuted**; every address figure comes from the deterministic fallback.
- **Both null results are conditional** on parameters I chose and cannot source. Each now names the
  number a merchant should measure, and `uplift_boundary.py` makes ADR-0008's reversal condition a
  function call rather than a project. They say *"we cannot settle this"*, not *"this doesn't work"*.
- **n = 5 worlds is a small sample.** A t-test is right at that n, but the intervals are wide; the
  dashboard shows them rather than hiding them behind a verdict. Anything marginal deserves n=10.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED** and barred from the
  pitch.

## The one lesson, if there is one

Fourteen failure entries. **Every bug that cost real time was silent and produced plausible
numbers.** Day 2 calibrated against a 30-sample draw that did not transfer. Day 4's estimator got
worse with more data because it answered a subtly different question. Day 8's baseline already
contained the answer. Day 12's decisions were not idempotent. None raised an exception.

The 2026-08-25 audit adds the sharper version. Those were bugs in *code*. Defects 2, 3 and 4 were
bugs in **the relationship between the documentation and the code** — an ADR that was never
implemented, a table that was never computed, a test that could never fail. I had built a
documentation discipline good enough that I began trusting the documents *instead of* the code,
which is precisely the failure the documents exist to prevent.

The asymmetry underneath it is the thing worth carrying: a discrepancy that flatters you is not
scrutinised. The recomputed numbers came out *worse* than published, which is the only reason I
looked hard enough to find that a null claim in the same ADR was also wrong.

**Rules adopted:** a figure in an ADR names the function that computes it, or it does not go in the
ADR. Any test asserting an absence needs a companion proving the excluded thing exists.

## Remaining — human only

**[YOUR-TODO.md](../../YOUR-TODO.md)**: record the video ([script](video-script.md)) · submit.
Optionally add `ANTHROPIC_API_KEY` to remove the "LLM path never executed live" caveat.
