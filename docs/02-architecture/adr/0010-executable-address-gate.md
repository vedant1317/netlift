# ADR-0010 — The address gate is executable; ADR-0007's decision is implemented and its numbers corrected

- **Date:** 2026-08-25
- **Status:** Accepted
- **Deciders:** Vedant (solo)
- **Amends:** [ADR-0007](0007-drop-address-features-from-the-model.md) — its **verdict stands**;
  its published figures do not.
- **Depends on:** [ADR-0009](0009-paired-t-test-not-sigma.md)

## Context

Auditing the two failed gates for bugs — on the principle that a gate can fail for a bad reason as
easily as a good one — turned up two defects in the address pillar. Neither was a modelling mistake.
Both were worse.

**1. The gate was never executable.** ADR-0007 published a held-out AUC table and a decision-value
figure of "+₹508 ± 1,931 (0.3 sigma)". **No code computed any of it.** `uv run netlift address`
printed those values as hardcoded string literals in `cli.py`, and `artifacts.py::build_gates()`
named that same command as the thing that reproduces the gate. The chain of reproducibility
terminated in a string. This violates CLAUDE.md's determinism rule directly: *"A figure that cannot
be regenerated from a clean clone does not go in the pitch."* It was in the pitch.

**2. The decision was never implemented.** ADR-0007's Decision 1 reads *"Address features are
removed from the risk model's feature set."* `models/risk.py` said `FEATURES = OBSERVED_COLUMNS`,
which contains `address_defect_count` and six `address_has_*` flags. All seven were still in the
live model. Those six flags are the **simulator's own ground-truth defect labels** — ADR-0007's own
table labels them *"(unavailable in reality)"*. So the shipped risk model was training on oracle
features no merchant can observe, in direct contradiction of a decision I had published, quoted in
the pitch, and cited as evidence of method.

## What was measured

`eval/address_gate.py` now computes the gate: 5 worlds, seeds `(11,22,33,44,55)`, 10% margin,
held out (~25,079 shipped orders per world), heuristic scorer path (there is still no
`ANTHROPIC_API_KEY`, exactly as ADR-0007's Consequences section warned).

| Feature set | Recomputed AUC | vs baseline | ADR-0007 published | published Δ |
|---|---:|---:|---:|---:|
| no address information | **0.5778** | — | 0.5839 | — |
| + true defect count | **0.5828** | +0.0050 | 0.5884 | +0.0045 |
| + scorer features from text | **0.5803** | +0.0025 | 0.5855 | +0.0016 |
| + true defect flags *(oracle)* | **0.5824** | +0.0046 | 0.5861 | +0.0022 |

Decision value, net rupees on the held-out half:

| Arm | Mean | vs baseline | 95% CI | t(4) | p |
|---|---:|---:|---|---:|---:|
| no address information | 186,307 | — | — | — | — |
| + true defect count | 196,017 | **+9,710** | [+1,277, +18,140] | 3.20 | **0.033** |
| + scorer features | 192,829 | **+6,522** | [−3,806, +16,850] | 1.75 | 0.154 |
| + oracle flags | 194,638 | **+8,331** | [−1,035, +17,700] | 2.47 | 0.069 |

**The verdict is unchanged: the gate FAILED.** The scorer's interval straddles zero on both
decision value (p = 0.154) and AUC (p = 0.075). Per-world rupee differences are
`[−201, +6,601, +12,179, +16,993, −2,959]` — two worlds negative.

### Where the recomputation disagrees with ADR-0007

1. **All AUC levels are ~0.006 lower.** The *ordering* of the four arms reproduces exactly.
2. **The oracle-flags gain is double the published one:** +0.0046 against +0.0022.
3. **The decision-value figures do not reproduce at all.** Published: ₹430,741 / ₹431,250 /
   **+₹508 ± 1,931**. Recomputed: ₹186,307 / ₹192,829 / **+₹6,522 (sd 8,334)**. The levels differ
   by more than 2× (this gate scores only the held-out half) and the difference is 13× the
   published mean with 4× the sd. **The verdict that figure supported survives; the figure does
   not.** It cannot be reconciled, because nothing ever computed it.
4. **ADR-0007's sentence "A one-line regex counting defects beats the full scorer feature set, and
   neither is distinguishable from zero" is half wrong.** The first clause reproduces. The second
   does not: the defect-count arm **is** distinguishable from zero, on AUC (p = 0.0026) and on
   rupees (p = 0.033).
5. **…and the first clause overstates what was compared.** That arm feeds `address_defect_count`,
   the simulator's *ground-truth* count — an upper bound on what any regex over the text could
   recover, not a regex output. The label now says so.

### What honouring Decision 1 costs

Removing the seven oracle address columns from `FEATURES`, measured as `oracle_flags − none`:

- **Held-out AUC: −0.0046** [−0.0021, −0.0071], t(4) = 5.13, **p = 0.0068** — significant, same
  sign in all five worlds.
- **Decision value: −₹8,331** [−₹17,700, +₹1,035], p = 0.069 — directionally consistent (all five
  worlds positive) but **not** distinguishable from zero at n = 5.

Also recomputed: corr(observable defects, RTO) = **0.0549** against ADR-0007's published 0.058, and
against its own r ≥ 0.10 reversal threshold: −0.0451 [−0.0499, −0.0402], t(4) = −25.72, p < 0.0001.
The reversal condition is not close to met, which is the one thing ADR-0007 got exactly right.

## Decision

1. **`eval/address_gate.py` is the gate.** `uv run netlift address` runs it — about a minute, on
   real data, printing only numbers that run produced. No gate figure may exist as a literal again.
2. **`models/risk.FEATURES` excludes the address columns**, which is ADR-0007 Decision 1, executed.
   `FEATURES_WITH_ADDRESS_ORACLE` is retained **solely** so the gate can measure the cost of the
   exclusion, and is not for the product path.
3. **ADR-0007's verdict stands and its numbers are superseded by the table above.** ADRs are not
   edited after acceptance, so ADR-0007 keeps its original text and this ADR carries the
   correction.
4. **The "one regex" claim is retired** in favour of the accurate one: the *true defect count*
   beats the scorer's text-derived features.
5. **Gate artifacts carry their interval** (`difference`: n, mean, CI, t, df, p, per-world values),
   so the dashboard shows an interval against zero rather than a scalar against a threshold.

## Consequences

**Positive**
- The project's most-cited evidence of method — "a pre-registered gate failed and I honoured it" —
  is now *true in the code*, not only in the prose. It was previously true in neither.
- The gate got **stronger**, not weaker: the failure is now demonstrable on demand by a judge.
- The cost of honesty is quantified rather than assumed: ~0.005 AUC, and a rupee figure that is
  suggestive but which n = 5 cannot resolve. Reporting it as "not significant" rather than as
  "₹8,331" is the whole discipline in one line.

**Negative**
- Every number downstream of `RiskModel` moved when the oracle features came out, and the recorded
  figures had to be regenerated. That is the correct direction of travel, but it means figures in
  this repo dated before 2026-08-25 were computed with oracle features and should not be trusted.
- ADR-0007 is now a document whose reasoning is sound and whose numbers are wrong. Left standing
  deliberately: a corrected ADR trail is more honest than a tidy one.

## Reversal condition

Unchanged from ADR-0007, and now actually measurable: run the gate against **real** Indian addresses
with **real** RTO outcomes. If observable defects correlate with RTO at r ≥ 0.10 there, add the
text-derived features back and supersede both ADRs. `defect_rto_correlation()` computes that number
on any dataset with the right columns, so the reversal test is a function call rather than a project.

Nothing about the simulated world can trigger it: measured r = 0.0549, and the gap to 0.10 is itself
significant at p < 0.0001.
