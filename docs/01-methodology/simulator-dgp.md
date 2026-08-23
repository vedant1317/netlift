# Simulator data-generating process

**Status:** stable · **Last updated:** 2026-08-24 · **Module:** `src/netlift/sim/`

Published in full so a reader can verify the generator does not encode the answer the models are
supposed to find. Rationale for simulating at all:
[ADR-0003](../02-architecture/adr/0003-simulator-with-visible-counterfactuals.md).

## 1. Causal structure

```
   city/tier ──────────┐
                       │
   customer ──► reliability ─┐
      │            │         │
      │       reachability   │
      │            │         ├──► p_RTO(action) ──► y_RTO(action)   [potential outcomes]
   address ──► quality ──────┤              ▲
      │                      │              │
   courier ──► reliability ──┤         action effect
                             │        (heterogeneous)
   order ──► value, category─┘
```

Observed by the model: city, tier, courier id, order value, category, customer history counts,
address defect flags.
**Never observed** (`LATENT_COLUMNS`): `customer_reliability`, `reachability`, `address_quality`,
`courier_reliability`, `is_sleeping_dog`, `persuadability`, and every `p_rto_*` / `y_rto_*` column.
A test enforces that no model consumes them — otherwise the simulator would be handing over the
answer.

## 2. Structural equations

### Latents

| Variable | Distribution | Meaning |
|---|---|---|
| `customer_reliability` r | Beta(5, 2) | propensity to accept and pay for a delivery |
| `reachability` ρ | Beta(4, 2) | answers the phone / responds to messages |
| `address_quality` a | Beta(6, 2), truncated down when defects present | how findable the address is |
| `courier_reliability` c | Beta(a_j, b_j) per partner | attempts delivery properly |
| `city_effect` | σ_city · Φ⁻¹((c+0.5)/n_cities), **deterministic** | geographic variation |
| `is_sleeping_dog` | Bernoulli(0.08) | contacting them *increases* refusal |

### Baseline RTO probability under **ship as COD**

```
logit p_ship_cod =  β₀
                  + β_cust    · (1 − r)
                  + β_addr    · (1 − a)
                  + β_courier · (1 − c)
                  + city_effect
                  + β_value   · log(value / median_value)
                  + β_new     · is_new_customer
```

`β₀` is **solved by bisection** so the realised marginal matches the published 0.26 COD RTO rate;
`σ_city` is solved so the per-city spread reproduces the published 18–35% range. Neither is
hand-tuned — see [`sim/ground.py`](../../src/netlift/sim/ground.py). Solved values:
**β₀ = −2.6207, σ_city = 0.3140**.

### Why city effects are deterministic quantiles, not random draws

With only ~30 cities, drawing `city_z ~ Normal(0,1)` per population makes geography a *30-sample
estimate* of the geographic distribution. Calibration solved against one such draw does not transfer
to the next — the mean shifts too, since `E[σ(x)] ≠ σ(E[x])`. Cities therefore get evenly spaced
normal quantiles, fixed for the world. This was a real bug, caught on Day 2 and documented in
[failures.md](../03-build/failures.md#2026-08-24--day-2).

Observable **tier** is assigned by a fixed jittered ordering, so it correlates with the latent city
effect without being a perfect proxy for it — a perfect proxy would hand the model the answer.

Sign conventions: higher reliability, better address, better courier ⇒ lower RTO. Higher order value
⇒ mildly higher RTO (`β_value > 0`), reflecting greater buyer's remorse and refusal on expensive COD
parcels.

### Action effects

Actions: `ship_cod` (control), `block`, `whatsapp`, `sms`, `ivr`, `prepaid_offer`.

```
persuadability π = w₁·has_address_defect + w₂·bell(r) + w₃·is_new + w₄·ρ
```

`bell(r)` peaks at mid reliability — the segment whose outcome is genuinely in the balance. Certain
acceptors and certain refusers both get π ≈ 0, which is the whole point of uplift: they are
unpersuadable in opposite directions.

For a contact action *a*:

```
logit p_a = logit p_ship_cod − γ_a · π          (+ δ_sleeping_dog if is_sleeping_dog)
```

so the treatment effect is **heterogeneous by construction**, and **negative** for sleeping dogs.
γ ordering: `γ_ivr > γ_sms > γ_whatsapp`, matching cost ordering — more expensive contact is more
effective, which is what makes the budget allocation problem non-trivial.

`prepaid_offer`: converts with probability `p_convert = σ(κ₀ + κ₁·ρ + κ₂·discount)`. If converted,
RTO probability collapses to the published prepaid rate (0.02); if not, the order ships as COD
unchanged.

`block`: no shipment. No RTO cost, **no revenue**. The counterfactual `y_rto[ship_cod]` remains
recorded — which is the quantity the incumbent metric assumes it knows and does not.

## 3. Coupled potential outcomes — the critical detail

One uniform `u ~ U(0,1)` per order. For every action:

```
y_rto[a] = 1  if  u < p_a  else  0
```

**Not** an independent draw per action. Independent draws would imply that whether a customer
refuses when nudged is unrelated to whether they refuse when not nudged — false, and it would make
treatment effects trivially estimable in a way real data never permits. The coupling produces the
realistic structure: determined refusers refuse under every action, and only marginal cases move.

A second uniform governs prepaid conversion.

## 4. Economics attached to each order

| Quantity | Rule | Source |
|---|---|---|
| `order_value` | lognormal, median ₹899 | ASSUMPTION |
| `contribution_margin` | `value × 0.30` | ASSUMPTION, merchant-configurable |
| `rto_cost` | Uniform(180, 240), fixed per order | [sourced, medium confidence](../00-problem/market-research.md) |
| `contact_cost` | ₹1 WhatsApp / ₹2 SMS / ₹8 IVR | ASSUMPTION — reported as a sensitivity curve, not a point |

## 5. Validation (enforced by tests, not inspection)

| Check | Target | Test |
|---|---|---|
| Check | Target | Realised (n=50k) | Test |
|---|---|---|---|
| Marginal COD RTO rate | 0.26 sourced | **0.2604** | `test_marginal_rto_matches_published_rate` |
| City rate, 5th pct | ~0.18 sourced | **0.1851** | `test_city_spread_matches_published_range` |
| City rate, 95th pct | ~0.35 sourced | **0.3492** | `test_city_spread_matches_published_range` |
| RTO rate after prepaid conversion | 0.02 sourced | **0.0190** | `test_prepaid_conversion_collapses_rto` |
| Prepaid conversion rate | ASSUMPTION | 0.3048 | — |
| Sleeping dog share | 0.08 ASSUMPTION | 0.0796 | `test_sleeping_dogs_have_adverse_effect` |
| Defective addresses | 0.22 ASSUMPTION | 0.2188 | — |
| Outcomes coupled, not independent | monotone in `p_a` | ✓ | `test_potential_outcomes_are_coupled_not_independent` |
| No latent leakage | `LATENT ∩ features = ∅` | ✓ | `test_no_latent_leakage` |
| Calibration transfers to unseen samples | within 0.015 | ✓ | `test_calibration_transfers_to_fresh_samples` |
| Deterministic from seed | identical frames | ✓ | `test_generation_is_deterministic` |

### Realised treatment effects (true ATE, n=50k)

| Action | ATE on p(RTO) |
|---|---|
| WhatsApp | −0.0558 |
| SMS | −0.0663 |
| IVR | −0.0975 |
| Prepaid offer | −0.0737 |

Broken down, which is the point — **IVR effect by segment**:

| Segment | Effect |
|---|---|
| Sleeping dogs (8%) | **+0.162** — contact actively hurts |
| Least persuadable decile | −0.032 |
| Most persuadable decile | **−0.241** |

A model that ranks by *risk* and contacts the top decile targets the wrong people. That gap is the
entire case for P2.

## 6. Known limitations

- **No temporal dynamics.** Orders are i.i.d.; no seasonality, no repeat-customer learning, no
  courier degradation over time. Real RTO has all three. Affects any claim about online learning.
- **No fraud.** Deliberate refusal-as-fraud is folded into low `customer_reliability` rather than
  modelled separately. Fine here — the project is about measurement, not fraud typology — but it
  means NetLift has nothing to say about organised fraud rings.
- **Address defects are flags, not text.** Free-text address generation lands Day 8 with the LLM
  scorer; until then `address_quality` and defect flags stand in for it.
- **Courier confounding is simplified.** Courier assignment is independent of order attributes,
  whereas real merchants route by pincode and value. This makes root-cause attribution (P3) easier
  than reality.
- **Structural assumptions are the load-bearing risk.** The estimator guarantees demonstrated here
  transfer only to worlds shaped like this one. Stated in the pitch, not buried.
