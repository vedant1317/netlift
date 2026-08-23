# LLD — `sim/`

**Status:** implemented Day 2 · **Depends on:** `data/priors.yaml`, `netlift.config`

Generates a population of COD orders in which **every counterfactual is visible**. This is the
instrument the evaluation harness is validated against
([ADR-0003](../adr/0003-simulator-with-visible-counterfactuals.md)). The causal structure and
structural equations are in [simulator-dgp.md](../../01-methodology/simulator-dgp.md).

## Files

| File | Responsibility |
|---|---|
| `world.py` | `WorldConfig`, `generate()` — the DGP and potential outcomes |
| `ground.py` | Calibrating free parameters to published base rates; validation; result caching |
| `policies.py` | Incumbent replica, exploration arm, and the decision log |

### `policies.py` contract

```python
INCUMBENT_FEATURES: tuple[str, ...]   # only Razorpay's *documented* risk reasons
LOG_COLUMNS: tuple[str, ...]          # everything a DecisionLog may contain

class IncumbentScorer:                # logistic regression fitted on fully observed history
class ShipAllPolicy:                  # the pre-intelligence world; generates that history
class IncumbentPolicy:                # score -> threshold -> block. Deterministic.
    @classmethod at_block_rate(scorer, df, block_rate) -> IncumbentPolicy
class ExploringPolicy:                # incumbent + logged epsilon arm on would-block orders

def add_city_history_features(df, history) -> pd.DataFrame
def log_decisions(policy, df, cfg, rng) -> pd.DataFrame   # THE SEAM
```

**`log_decisions` is the seam between simulation and evaluation.** It emits only what a production
system could record: action, propensity as sampled, the single revealed outcome, and economics.
Every potential outcome stays behind it. Guarded by
`test_decision_log_contains_no_potential_outcomes`.

The incumbent is deliberately a *fair* replica, not a weak one — it reaches AUC 0.608 against an
oracle ceiling of 0.677. Beating a strawman would prove nothing
(`test_replica_scorer_is_a_fair_strawman`).

## Public contract

```python
# world.py
ACTIONS: tuple[str, ...]          # ("block","ship_cod","whatsapp","sms","ivr","prepaid_offer")
CONTACT_ACTIONS: tuple[str, ...]  # ("whatsapp","sms","ivr")
LATENT_COLUMNS: frozenset[str]    # columns models must never consume
OBSERVED_COLUMNS: tuple[str, ...] # the legitimate feature surface

@dataclass(frozen=True)
class WorldConfig:
    @classmethod
    def from_priors(cls, priors=None) -> WorldConfig     # sourced values live in one place
    def with_calibration(self, beta0, city_sigma) -> WorldConfig

def city_effects(cfg) -> tuple[np.ndarray, np.ndarray]   # (latent z, observable tier) per city
def draw_population(n, cfg, rng) -> dict[str, np.ndarray]
def baseline_p(pop, beta0, city_sigma) -> np.ndarray     # p(RTO | ship as COD)
def generate(n, cfg=None, seed=None) -> pd.DataFrame
def feature_frame(df) -> pd.DataFrame                    # observed columns only, leakage-safe

# ground.py
def calibrate(cfg, seed=None, probe_n=200_000, tol=0.005) -> WorldConfig   # raises CalibrationError
def calibrated_config(seed=None, use_cache=True) -> WorldConfig            # cached entry point
def validate(df, cfg) -> ValidationReport
```

Solved calibration for the current priors: **β₀ = −2.6207, σ_city = 0.3140**.

### `generate` returns one row per order

| Group | Columns |
|---|---|
| Identity | `order_id`, `customer_id`, `city`, `city_tier`, `courier_id` |
| Observed features | `order_value`, `category`, `is_new_customer`, `prior_prepaid_orders`, `prior_cod_orders`, `address_defect_count`, `address_has_*` flags |
| Economics | `contribution_margin`, `rto_cost` |
| **Latent** | `customer_reliability`, `reachability`, `address_quality`, `courier_reliability`, `is_sleeping_dog`, `persuadability`, `city_effect`, `u_outcome`, `u_convert` |
| **Potential outcomes** | `p_rto__<action>`, `y_rto__<action>` for every action; `converts_prepaid` |

## Invariants

1. **Determinism.** Same `(n, config, seed)` ⇒ byte-identical frame. Every figure in the pitch
   depends on this.
2. **Coupled outcomes.** `y_rto__a = (u_outcome < p_rto__a)` using one shared `u_outcome`.
   Never an independent draw per action. See DGP §3 for why.
3. **`block` has no outcome of its own.** `p_rto__block = 0` and `y_rto__block = 0` because nothing
   ships — but `y_rto__ship_cod` remains recorded. *That column is the entire thesis:* it is the
   quantity the incumbent metric assumes it knows and cannot.
4. **No latent leakage.** `feature_frame()` is the only sanctioned path into a model. Enforced by
   `test_no_latent_leakage`.
5. **Calibrated, not tuned.** `β₀` and `σ_city` are solved numerically against `priors.yaml` at
   config-build time. Nobody hand-picks them to make a result look good.
6. **Geography is a property of the world, not of the sample.** `city_effects()` is deterministic.
   Resampling it per population was a real bug — calibration fitted to a 30-sample draw does not
   transfer ([failures.md](../../03-build/failures.md#2026-08-24--day-2)). Guarded by
   `test_geography_is_stable_across_samples`.

## What this module must never do

- **Never expose latents to a model.** Anything reading `sim` output for training goes through
  `feature_frame()`.
- **Never let an action's outcome depend on the *policy* that chose it.** The whole point of
  potential outcomes is that they exist prior to any decision. Policies select *which* column is
  revealed; they never change its value.
- **Never silently rescale to hit a target.** If calibration cannot reach the published base rates,
  it raises — a quiet fudge would invalidate the grounding claim
  ([ADR-0003 reversal condition](../adr/0003-simulator-with-visible-counterfactuals.md)).
- **Never add realism that is not testable.** Every structural feature must be checkable by an
  assertion, or it is decoration.

## Edge cases

| Case | Behaviour |
|---|---|
| `n` below ~1,000 | Generates, but calibration checks are skipped — sampling noise exceeds tolerance |
| Calibration fails to converge | `CalibrationError`, with achieved vs target in the message |
| Stale calibration cache | Fingerprint covers every config field and the seed; mismatched cache is ignored and re-solved |
| Corrupt calibration cache | Ignored, re-solved. Not worth failing over |
| `prepaid_offer` on an already-prepaid order | Out of scope; the population is COD-only by construction |
| Sleeping dog under `block` | No contact occurs, so the adverse effect does not apply |

## Consumers

`eval/` (Day 4) replays policies over this frame. `models/` (Day 6) trains on `feature_frame()`.
`uplift/` (Day 10) scores its estimates against the known per-order treatment effects.
