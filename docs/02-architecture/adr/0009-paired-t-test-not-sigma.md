# ADR-0009 — Every gate is decided by a paired t-test, not by a number called "sigma"

- **Date:** 2026-08-25
- **Status:** Accepted
- **Deciders:** Vedant (solo)
- **Supersedes the statistic used by:** F3 ([economics.md](../../01-methodology/economics.md)),
  [ADR-0008](0008-uplift-fails-its-gate.md), and the two threshold checks in
  [evaluation-protocol.md](../../01-methodology/evaluation-protocol.md)

## Context

Every gate in this project is decided the same way: run the same orders through two arms in each of
`n` independent worlds, take the per-world difference, and ask whether it is distinguishable from
zero. World seed is the pairing, so the correct statistic is a **paired t-test** on the difference
vector.

That is not what the code did. Both [`eval/compare.py`](../../../src/netlift/eval/compare.py) and
[`eval/uplift_compare.py`](../../../src/netlift/eval/uplift_compare.py) computed:

```python
sd = float(np.std(diff))                            # ddof=0 -- population sd, not sample sd
sigma = float(np.mean(diff) / sd) if sd > 0 else float("inf")
```

and then thresholded it at `> 2.0`, reporting the result to the reader as "4.2 sigma", "−11.3
sigma", "0.3 sigma". Three things are wrong with that, and they do not cancel:

1. **`np.std` defaults to `ddof=0`.** At n=5 that understates the sample sd by `sqrt(4/5)`, which
   *inflates* the statistic.
2. **It never divides by `sqrt(n)`.** What it measures is "how large is the difference relative to
   how much it varies between worlds" — a Cohen's *d*. That is an effect size, not evidence about
   the mean. This *deflates* it.
3. **`> 2.0` is read as a significance level and is not one.** Net of (1) and (2) the printed number
   is exactly `t / sqrt(n - 1)`, so at n=5 a threshold of 2.0 corresponds to **p = 0.116**. The
   correct two-sided 5% critical value at df=4 is **2.776**, not 2.0 and not 1.96.

There is a fourth, quieter defect: when every world produced an identical difference, `sd == 0` and
the expression returned `float("inf")` — which sails past any `> 2.0` threshold. Degenerate input
(a collapsed arm, accidentally shared seeds) would have **passed** the gate rather than raising.

I found this while auditing the two failed gates for bugs, on the theory that a gate can fail for a
bad reason as easily as a good one. It was not found by a test, because no test asserted what the
statistic meant.

## What was measured

Recomputed with a proper paired t-test (n = 5 worlds, df = 4, two-sided α = 0.05):

| Gate | Old printed | Mean difference | 95% CI | t(4) | p | Verdict |
|---|---:|---:|---|---:|---:|---|
| F3 @ 10% margin | 4.2σ | +₹215,300 | [+144,800, +285,900] | 8.47 | 0.0011 | EV wins — **unchanged** |
| F3 @ 30% margin | 1.2σ | +₹7,011 | [−1,271, +15,290] | 2.35 | 0.0785 | tie — **unchanged** |
| ADR-0008 uplift | −11.3σ | −1.221 per ₹100 | [−1.373, −1.070] | −22.36 | <0.0001 | FAILED — **unchanged** |

**Changing the statistic flips no verdict.** Every gate lands where it landed, and the two that
failed still fail — ADR-0008 more decisively than reported, not less. The relationship is exact and
is now pinned by a test: `t = old_sigma × sqrt(n − 1)`.

That isolation is deliberate: the table above is the *same data* under two statistics, which is the
only way to attribute a change to the statistic rather than to anything else.

> **Then the data changed too.** Later the same day,
> [ADR-0010](0010-executable-address-gate.md) removed seven oracle address columns that had been
> leaking into `RiskModel`. Both F3 arms depend on that model, so F3 was re-measured — and **one
> verdict did flip**, though not because of this ADR:
>
> | Gate | With oracle features | After ADR-0010 | |
> |---|---|---|---|
> | F3 @ 10% | +₹215,300, CI [+144,800, +285,900], p=0.0011 | +₹192,562, CI [+175,615, +209,508], **p<0.0001** | wins, more decisively |
> | F3 @ 30% | +₹7,011, CI [−1,271, +15,290], p=0.079 → **tie** | +₹5,195, CI [+1,717, +8,673], **p=0.014** | **flipped to EV wins** |
> | ADR-0008 uplift | −1.221, CI [−1.373, −1.070] | −1.221, CI [−1.373, −1.070] | identical |
>
> The counterintuitive part: removing leaked features made the comparison **more** conclusive, not
> less. The effect got *smaller* (₹7,011 → ₹5,195) while the interval got roughly four times
> tighter, so a real effect that n=5 could not previously resolve became detectable. The oracle
> features were adding between-world variance to both arms and swamping a small true difference.
>
> The uplift metric is unchanged to every digit because at a ₹1/order budget the WhatsApp arms
> contact essentially everyone, so risk *ranking* — the only thing `RiskModel` affects there — has
> nothing left to do. Only the IVR baseline moved (₹127,090 → ₹115,571), which incidentally
> strengthens the channel-switching finding from 2.8× to **3.1×**.

The address gate's "+₹508 ± 1,931 (0.3 sigma)" could **not** be recomputed, because no code computes
it — see [ADR-0010](0010-executable-address-gate.md).

## Decision

1. **One implementation, `[eval/stats.py](../../../src/netlift/eval/stats.py)`**, used by every
   gate. It returns `n, mean, sd, se, t, df, p_value, ci_low, ci_high` and the raw per-world
   differences.
2. **The name `sigma` is retired**, in code and in the interface. It was the ambiguous label that
   let an effect size be read as a significance level for four gates. `cohens_d` remains available
   and is reported *alongside* `t`, never instead of it.
3. **A gate passes only when the difference is significant AND in the favoured direction.** The old
   `sigma > 2.0` got the sign right only by accident of arithmetic.
4. **Degenerate input raises.** Zero variance across worlds now raises `ValueError` naming the
   likely cause (non-independent seeds) instead of returning `inf` and passing.
5. **Report intervals, not verdicts alone.** n = 5 is a small sample and the interface must not
   hide it; the dashboard shows the CI against zero with the per-world differences as ticks.

## Consequences

**Positive**
- Every number the project reports about a comparison is now the number it claims to be.
- The CI is strictly more informative than the old scalar, and F3 at a 30% margin proves it. Under
  both statistics it read "tie", but only the interval `[−1,271, +15,290]` says *why*: it straddles
  zero, so the honest reading was "not measurable at n=5", **not** "the two policies are equal". A
  scalar cannot express that difference. When ADR-0010 removed the leaked features and the interval
  tightened to `[+1,717, +8,673]`, the same small effect became resolvable — exactly what the wide
  interval had predicted was possible and the word "tie" had concealed.
- The `inf` path would have silently passed a gate on degenerate input. It is now the loudest
  failure in the module.

**Negative**
- Four published figures change their reported statistic, in a submission whose pitch quotes them.
  The mitigation is that this ADR is *itself* the strongest possible evidence for the project's
  thesis: a pre-registered measurement discipline caught its own measuring instrument.
- n = 5 worlds is genuinely small. A t-test is the right tool at that n, but the honest statement is
  that the CIs are wide, and F3 at 30% is underpowered rather than settled.

## Reversal condition

None for the statistic — the paired t-test is correct for this design. If `n` ever grows past ~30
worlds the normal approximation becomes acceptable and the t and z answers converge; that is a
simplification, not a reversal, and is not worth making.

If gates ever move to comparing more than two arms simultaneously, this ADR does **not** cover the
multiplicity correction that would then be required. See
[open-questions.md](../../05-future/open-questions.md).
