# Cut log

What was cut, when, why, and what it would take to add back. Written as cuts happened, not
reconstructed at the end.

---

## Cut: root-cause attribution (P3)

- **When:** Day 12, as planned. Marked "first to go" in the build plan on Day 1.
- **Why:** It needs NDR remarks and courier scan events, which means a logistics integration that
  does not exist. Everything it could show would be simulated end to end, with no real signal —
  and after two pillars already reported as negative results, a third half-built one adds noise
  rather than evidence.
- **To add back:** a logistics partner feed, plus a classifier over NDR text. See
  [roadmap §4](roadmap.md).

## Cut: address features from the risk model (P1.5, partial)

- **When:** Day 8, by [ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md).
- **Why:** Failed a gate set on Day 1. Recomputed 2026-08-25
  ([ADR-0010](../02-architecture/adr/0010-executable-address-gate.md)): +0.0025 AUC (p=0.075) and
  +₹6,522 decision value (95% CI [−3,806, +16,850], p=0.154). Both straddle zero. The *true* defect
  count beats the scorer's text-derived features — ADR-0007 called that "a one-line regex", which
  overstates it.
- **What survived:** the scorer itself, as explainability in the live queue.
- **Actually cut on 2026-08-25, not Day 8.** The ADR said the features were removed; the code kept
  training on all seven until ADR-0010. Honouring it cost 0.0046 AUC (p=0.007) and ₹8,331 (p=0.069).
- **To add back:** measure the defect/RTO correlation on real returns. Above ~0.10 it pays; ours is
  0.0549, and the gap to 0.10 is itself significant (p<0.0001). Requires superseding the ADR, not
  editing a tuple — enforced by a test that is now non-vacuous.

## Cut: uplift targeting (P2, not deployed)

- **When:** Day 10, by [ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md).
- **Why:** Failed its gate. 4.38 vs 5.58 RTOs prevented per ₹100 against propensity targeting with
  a well-chosen channel.
- **What survived:** the T-learner and budget assignment, tested, behind the failed gate — they are
  the evidence for the ADR. And the finding that fell out of building a fair baseline: switching
  IVR → WhatsApp is worth 2.8× on its own.
- **To add back:** a pilot where the harmful segment is identifiable from observables.

## Cut: post-hoc recalibration

- **When:** Day 6, by [ADR-0005](../02-architecture/adr/0005-do-not-recalibrate-report-the-decision-band.md),
  superseding ADR-0004 the same day.
- **Why:** Every method tested reduced bias on blocked orders and *increased* decision regret, by
  ₹32,475 ± 11,246. It fixes the high-risk tail at the cost of the near-break-even region, which is
  where the decision fires.
- **What survived:** `Calibrator`, off by default, plus `ece_decision_band` — the metric that
  actually predicts decision quality.
- **To add back:** thin-margin merchants whose break-even sits in the tail should expect the
  opposite result ([Q9](open-questions.md)).

## Cut: Lakkaraju's contraction technique

- **When:** Day 4, despite being named in the build plan.
- **Why:** Contraction substitutes for randomisation when none is available — it needs multiple
  decision-makers with quasi-random case assignment, none of which a single COD policy has. This
  project *built* the randomisation contraction exists to replace. Implementing it would have been
  name-dropping a paper. Reasoned out in [estimators.md §5](../01-methodology/estimators.md).

## Cut: a database

- **When:** Day 11, resolving a Day 6 deferral.
- **Why:** Everything regenerates deterministically from a seed. A database would add a service to
  the setup instructions and a second source of truth, and buy nothing.
- **To add back:** [data-model.md](../02-architecture/data-model.md) specifies the one table that
  would matter.

## Cut: cold start (gap 6)

- **When:** Day 1, in the [gap analysis](../00-problem/gap-analysis.md).
- **Why:** Real, unaddressed across the category, and it dilutes the thesis. Cannot be demonstrated
  convincingly in a fortnight.
