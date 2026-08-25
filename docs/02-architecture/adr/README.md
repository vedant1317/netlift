# Architecture decision records

One file per real fork in the road, written **on the day the decision was made** and never edited
afterwards. A superseded ADR gets a new one pointing back rather than a rewrite — the record of what
was believed at the time is the point.

| # | Decision | Date | Status |
|---|---|---|---|
| [0001](0001-build-eval-harness-before-model.md) | Build the evaluation harness before any model | 23 Aug | Accepted |
| [0002](0002-llm-scope-address-parsing-only.md) | Scope the LLM to address deliverability; promote above uplift | 23 Aug | Accepted |
| [0003](0003-simulator-with-visible-counterfactuals.md) | Evaluate on a simulator with visible counterfactuals | 24 Aug | Accepted |
| [0004](0004-calibrate-on-the-ips-weighted-union.md) | Calibrate on the IPS-weighted union | 28 Aug | **Superseded by 0005, same day** |
| [0005](0005-do-not-recalibrate-report-the-decision-band.md) | Do not recalibrate; report the decision band | 28 Aug | Accepted |
| [0006](0006-exploration-rate.md) | Exploration rate: 10%, and what it costs | 29 Aug | Accepted |
| [0007](0007-drop-address-features-from-the-model.md) | Drop address features from the model — **gate failed** | 30 Aug | Accepted |
| [0008](0008-uplift-fails-its-gate.md) | Uplift targeting is not deployed — **gate failed** | 1 Sep | Accepted; diagnosis corrected by 0011 |
| [0009](0009-paired-t-test-not-sigma.md) | Every gate is decided by a paired t-test, not "sigma" | 25 Aug | Accepted |
| [0010](0010-executable-address-gate.md) | The address gate is executable; 0007's decision implemented, its numbers corrected | 25 Aug | Accepted |
| [0011](0011-uplift-observability-is-not-the-binding-constraint.md) | 0008's reversal condition executed — observability is not what binds | 25 Aug | Accepted |

## The two that decided the project

**[0001](0001-build-eval-harness-before-model.md)** — building the harness first is why every number
here is honest by construction rather than by assertion. It held for five days with nothing visually
impressive to show.

**[0004 → 0005](0005-do-not-recalibrate-report-the-decision-band.md)** — written and superseded on
the same day. ADR-0004 compared four calibrators and never tested the null: whether calibrating at
all helps. It doesn't. That is why the record of a wrong decision is kept rather than deleted.

## The two gates that failed

> **The 25 Aug audit.** ADRs 0009–0011 come from asking whether the two failed gates failed for the
> *right reason*. They found a mislabelled statistic deciding four gates, a decision recorded but
> never implemented, a published table no code computed, a test that could not fail, and a reversal
> condition that could not trigger. **ADRs 0007 and 0008 are deliberately left exactly as written**
> — corrections live in the newer ADRs, because a corrected trail is more honest than a tidy one.
> Any figure in this repo dated before 25 Aug that depends on `RiskModel` was computed with leaked
> oracle features.

[0007](0007-drop-address-features-from-the-model.md) and
[0008](0008-uplift-fails-its-gate.md) record pre-registered gates that were set before the code and
then failed. Both were honoured, and both are enforced by tests — restoring either feature requires
superseding an ADR, not editing a tuple.
