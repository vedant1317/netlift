# Status — the resume point

**Rewritten 2026-08-25.** Rewrite this file, never append to it. History lives in
`decisions-log.md` and `failures.md`.

## Where the project is

**Feature-complete and verified. The only work left is human: record the pitch video and submit.**

- 284 fast tests + 3 slow tests green; `ruff check` clean; all internal doc links resolve.
- 32 commits, pushed. Working tree clean.
- `uv run netlift verify` runs the whole story from a clean clone with no API keys.
- Dashboard and landing page verified in-browser at 1440×900 and 375×812: zero horizontal
  overflow, zero elements at `opacity: 0`, no console errors.

## What last happened: the gate audit (2026-08-25)

Two pre-registered gates had failed and been honoured, and that was the project's most-quoted
evidence of method. Nobody had asked whether they failed for the **right** reason. A gate can fail
from a bug as easily as from a real null, and a bug producing the expected answer is the one nobody
looks for.

Five defects, four of them in the machinery recording the project's *successes*:

| | Defect | Recorded in |
|---|---|---|
| 1 | A mislabelled statistic decided **four gates** — an effect size thresholded as significance. At n=5 that threshold bought p=0.116. Zero variance returned `inf` and **passed**. | [ADR-0009](../02-architecture/adr/0009-paired-t-test-not-sigma.md) |
| 2 | **ADR-0007's decision was never implemented.** Seven address columns stayed in the model — six of them ground-truth flags that ADR calls *"unavailable in reality"*. | [ADR-0010](../02-architecture/adr/0010-executable-address-gate.md) |
| 3 | That gate's published figures were **string literals**; no code computed them. Recomputed, they disagree. | [ADR-0010](../02-architecture/adr/0010-executable-address-gate.md) |
| 4 | The test enforcing it **could not fail** — it guarded `addr_*` while the real columns were `address_*`. | `tests/test_address.py` |
| 5 | **ADR-0008's reversal condition could not trigger.** Made runnable, it contradicted the ADR that set it. | [ADR-0011](../02-architecture/adr/0011-uplift-observability-is-not-the-binding-constraint.md) |

**Both failed gates still fail.** The verdicts survived; several of the numbers did not.

### Two results worth knowing before touching anything

1. **F3 at a 30% margin flipped from tie to win.** Removing the leaked oracle features made the
   effect *smaller* (₹7,011 → ₹5,195) while the interval tightened ~4×. Confirmed at n=10:
   +₹5,738, p=0.0008, zero negative worlds. Leaked features had been adding between-world variance
   to both arms and hiding a small real difference.
2. **ADR-0008's diagnosis was wrong.** Tripling identifiability closes only 21.5% of the gap and
   never crosses zero. Dog-avoidance *does* improve, so the segment is learnable. What never moves
   is cost per contact — ₹1.43 against the baseline's ₹1.00, while the oracle runs the same
   algorithm at ₹1.088. That is selection on noise, not unidentifiability.

## Current headline numbers

All post-audit. Anything in this repo dated **before 2026-08-25** that depends on `RiskModel` was
computed with leaked oracle features and should not be quoted.

| Result | Value |
|---|---|
| Reported metric has no interior optimum | destroys ₹374,217 while reporting 4.1× |
| Feedback loop, 12 generations | ₹351,273 destroyed by which number was on screen |
| Honest ledger recoverable (DR) | FPR 63.8% [61.2%, 66.7%] vs true 62.7% |
| F3 @ 10% margin | +₹192,562, CI [+175,615, +209,508], p<0.0001 |
| F3 @ 30% margin | +₹5,738, CI [+3,126, +8,350], p=0.0008 (n=10) |
| ADR-0002 address gate | **FAILED** — +₹6,522, CI [−3,806, +16,850], p=0.154 |
| ADR-0008 uplift gate | **FAILED** — −1.221 per ₹100, CI [−1.373, −1.070], p<0.0001 |
| IVR → WhatsApp, no ML at all | ₹115,571 → ₹355,108 = **3.1×** |

## Known-sharp edges

- **`-m slow` is not optional.** `test_f3_gate_passes_at_full_strength` is the only assertion of
  F3's actual verdict; the fast fixture is n=2 worlds, where the critical t is 12.71 and
  significance is unreachable by construction. A slow test was committed unrun once already.
- **No `ANTHROPIC_API_KEY`, deliberately.** The LLM path is implemented, cached and unit-tested but
  has never run against the live API. The dashboard header says "Fallback scorer" when it hasn't.
  Do not claim Claude scored anything.
- **n=5 worlds is small.** Intervals are wide. Anything marginal deserves n=10 before it is quoted.
- Both nulls remain conditional on DGP parameters that were chosen and cannot be sourced. ADR-0011
  makes the uplift one testable on a real pilot; neither is settled by this repo.

## Verify current state in one command

```bash
uv run netlift verify        # nine steps, no API keys, from a clean clone
```

Full check: `uv run pytest -q && uv run pytest -m slow -q && uv run ruff check src/ tests/`

## What is left

Nothing in code. Two human tasks, tracked in `YOUR-TODO.md`:

1. **Record the 5-minute pitch video** — script at `video-script.md`, re-timed and re-verified
   2026-08-25. Read the timing note first: it runs 5:31 at 150 wpm, with three marked cuts that
   bring it to 5:00.
2. **Submit the form.**
