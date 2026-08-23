# ADR-0001 — Build the evaluation harness before any model

- **Date:** 2026-08-23
- **Status:** Accepted
- **Deciders:** Vedant (solo)

## Context

The project's thesis is that the incumbent way of measuring RTO prevention is invalid, because it
scores blocked orders as averted returns when their outcome was never observed
([problem statement §4](../../00-problem/problem-statement.md)).

The natural build order for a risk project is: get data → train a model → evaluate it. That order is
what produces the defect we are criticising. Evaluation designed after the fact can only use the
data the system happened to collect, and a deployed blocking policy does not collect the data needed
to measure its own false-positive cost. The exploration arm, the propensity logging, and the
estimator design all have to exist *before* the policy runs, or the information is gone.

There is also a credibility dimension. "We built the model, then measured it honestly" is an
assertion. "We built the measuring instrument first, validated it against known ground truth, and
only then built the thing being measured" is a demonstrable property of the repository's own commit
history.

## Options considered

1. **Model first, evaluation after.** Conventional; fastest to a visible demo; produces exactly the
   defect we are attacking. A judge could reasonably ask why we criticise a measurement flaw we
   reproduced.
2. **Model and evaluation in parallel.** Tempting for a 13-day build. In practice the model's needs
   drive the schedule and evaluation degrades to whatever metrics are convenient — which is how the
   incumbent design happened in the first place.
3. **Evaluation harness first, as a hard gate.** Days 2–5 produce a simulator with visible ground
   truth, an incumbent-policy replica, off-policy estimators, and a reproducible demonstration that
   the naive metric is biased. No model is trained until the estimators pass unbiasedness tests.

## Decision

**Option 3.** Days 2–5 build the instrument. No risk model before Day 6. The hard checkpoint on
27 Aug: if the bias demonstration is not producing a clean number, scope is cut elsewhere (P2), not
here.

## Consequences

**Positive**
- Every number the project reports is honest by construction rather than by assertion.
- The estimators are validated against known ground truth in a world where the counterfactual is
  visible — which is the only place that validation is possible.
- Structurally prevents us from reproducing the flaw we are criticising.

**Negative**
- Nothing visually impressive exists until Day 6. Uncomfortable in a 13-day build; requires
  discipline not to start the model early.
- ~40% of the schedule goes to work that is invisible unless it is *visualised* well. Mitigated by
  making "The Ledger" and "Bias demo" first-class dashboard screens rather than an appendix.
- If the harness fails, the project has no fallback thesis. Accepted deliberately: a working bias
  demo with an ugly UI beats a polished dashboard reporting an indefensible number.

## Reversal condition

If by end of 27 Aug the estimators cannot recover ground truth in simulation, the harness is not
trustworthy. In that case: fall back to a **simple randomised holdout** comparison (measured lift
against a control group, no off-policy estimation), which is weaker but still strictly more honest
than the incumbent metric. Record the failure in `failures.md` — it would be good pitch material.

## References

- Lakkaraju, Kleinberg, Leskovec, Ludwig, Mullainathan. *The Selective Labels Problem: Evaluating
  Algorithmic Predictions in the Presence of Unobservables.* KDD 2017.
