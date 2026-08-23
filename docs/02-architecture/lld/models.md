# LLD — `models/`

**Status:** implemented Day 6 · **Depends on:** `netlift/features.py`, a decision log
**Decision record:** [ADR-0005](../adr/0005-do-not-recalibrate-report-the-decision-band.md) (supersedes [ADR-0004](../adr/0004-calibrate-on-the-ips-weighted-union.md))

Produces `p(RTO | ship)` from a decision log, and an honest account of how well calibrated it is.

The counterintuitive part, measured in [ADR-0005](../adr/0005-do-not-recalibrate-report-the-decision-band.md):
**the score is deliberately not recalibrated.** Every recalibration method tested reduces bias on
blocked orders and *increases* decision regret, stably across five worlds, because the bias sits in
the high-risk tail while the EV decision fires near break-even in the bulk. Calibration here is a
**diagnostic**, not a transform.

## Files

| File | Responsibility |
|---|---|
| `risk.py` | `RiskModel` — gradient boosting on observed features, trained on shipped orders |
| `calibration.py` | Calibration diagnostics: regional + decision-band ECE, Brier, reliability. `Calibrator` retained but off by default |

## Public contract

```python
# risk.py
@dataclass
class RiskModel:
    def fit(log, sample_weight=None) -> RiskModel   # trains on action == "ship_cod" only
    def score(df) -> np.ndarray                     # p(RTO); log-loss trained, not recalibrated
    def auc(log) -> float

# calibration.py
@dataclass(frozen=True)
class CalibrationReport:
    ece_natural: float; ece_blocked: float; ece_population: float
    ece_decision_band: float             # <- the one that predicts decision quality
    brier: float; blocked_bias: float
    blocked_effective_n: float; n_decision_band: int
    bins: pd.DataFrame                   # reliability curve
    @property trustworthy -> bool        # blocked effective n >= 200

@dataclass(frozen=True)
class FittedRisk:
    report: CalibrationReport            # the DEPLOYED (raw) model
    report_recalibrated: CalibrationReport   # what recalibration would do -- the evidence against it
    def predict(df) -> np.ndarray        # raw score, per ADR-0005

class Calibrator:                        # OFF BY DEFAULT
    def fit(scores, log) -> Calibrator
    def predict(scores) -> np.ndarray

def fit_and_evaluate(log, test_frac=0.3, seed=0) -> FittedRisk   # report is ALWAYS held-out
def calibration_report(p, log) -> CalibrationReport
def decision_band_mask(p, log, halfwidth=0.08) -> np.ndarray
def ips_weights(log) -> np.ndarray
```

## Measured (n=80k live, ε=10%, held out)

| Model | Natural | Blocked | Population | **Decision band** | Blocked bias |
|---|---:|---:|---:|---:|---:|
| deployed (raw score) | 0.0078 | 0.1041 | 0.0184 | **0.0565** | −0.1036 |
| if recalibrated | 0.0338 | 0.1095 | 0.0390 | **0.0723** | −0.0506 |

Recalibration halves the bias and degrades the decision band. Population ECE of 0.0184 would hide
the 0.1041 blocked-region failure entirely.

## Invariants

1. **The deployed score is not recalibrated**, and is knowingly biased low on high-risk orders.
   That bias is *reported*, not corrected — correcting it costs ₹32,475 ± 11,246 of decision value
   ([ADR-0005](../adr/0005-do-not-recalibrate-report-the-decision-band.md)).
2. **ECE is reported per region, never as a single number.** Enforced structurally:
   `CalibrationReport` has no scalar `ece` field, asserted by
   `test_calibration_report_has_no_scalar_ece`.
3. **`ece_decision_band` is the metric that matters**, because break-even is per-order and a
   calibration error only costs money where it flips a decision.
4. **Trained on shipped orders only, deliberately.** That is the selectively-labelled sample a real
   deployment has. The point is to surface the failure, not to avoid it.
5. **Calibration cannot be assessed without an exploration arm.** Without one there is no unbiased
   sample of the blocked region. `calibration_report` and `Calibrator.fit` both raise rather than
   silently reporting on the natural sample alone.
6. **Reports always come from held-out data.** Isotonic is exactly calibrated on its own weighted
   training sample; ECE there returns ~0.0000 and means nothing. `fit_and_evaluate` makes the split
   non-optional so that trap cannot be hit by accident.

## What this module must never do

- **Never read a potential outcome.** `models/` sits on the product path; production has none.
- **Never expose a single headline ECE.** Structurally prevented by the report's shape.
- **Never recompute a logged propensity** — use the stored value.
- **Never quietly enable `Calibrator` on the decision path.** If the decision band moves into the
  tail (very thin margins), re-run the five-world regret comparison and *supersede* ADR-0005 rather
  than flipping a flag.

## Edge cases

| Case | Behaviour |
|---|---|
| No exploration arm in the log | `ValueError` — calibration is unverifiable, fail loudly |
| Reporting on training data | Prevented by `fit_and_evaluate`; a suspiciously perfect ECE is caught by `test_report_comes_from_held_out_data` |
| Effective n in blocked region < 200 | Fits, but `trustworthy=False`; caller must surface it |
| Score outside the calibrator's training range | `out_of_bounds="clip"` |
| A region with no orders | ECE for that region is `nan`, never silently 0 |
