# Off-policy estimators

**Status:** stable · **Last updated:** 2026-08-26 · **Module:** `src/netlift/eval/estimators.py`

How the four-number ledger is computed from a decision log alone — with no counterfactuals, as
production would have to.

## 1. The estimand

Let `W` be the set of orders the incumbent policy **would block**. The quantity we need is what
those orders would have done had they shipped:

```
μ_Y = E[ Y(ship) | i ∈ W ]          the RTO rate among blocked orders
μ_V = E[ V(ship) | i ∈ W ]          the rupee value of shipping them
```

where `V(ship) = (1 − Y)·margin − Y·rto_cost`.

Everything in the ledger follows from these two:

| Ledger number | From |
|---|---|
| Returns genuinely averted | `\|W\| · μ_Y` |
| Genuine orders suppressed | `\|W\| · (1 − μ_Y)` |
| Net ₹ vs shipping everything | `− \|W\| · μ_V` — because `V(block) = 0` |

The last line is the payoff of the asymmetry in
[causal-framing §2](causal-framing.md): blocking's value is known exactly, so the entire
estimation problem is one expectation on one subset.

## 2. The data

Under the exploring policy, for `i ∈ W`:

```
A_i = ship  with probability ε   (logged)
A_i = block with probability 1−ε
```

`Y_i` is observed only when `A_i = ship`. Write `T_i = 1[A_i = ship]`. Since ε is **known and
logged at decision time**, the propensity is not estimated — which removes the single largest
source of error in observational causal inference.

## 3. The four estimators

### Direct method (DM) — included because it is wrong

```
μ̂_DM = (1/|W|) Σ_{i∈W} ĝ(x_i)
```

Fit an outcome model `ĝ` on the orders whose outcome was observed, then predict on the blocked set.

This is what a competent engineer reaches for first, and it is exactly the extrapolation
[causal-framing §4](causal-framing.md) warns about. `ĝ` is fitted on `P(x | A = ship)` and applied
to `P(x | i ∈ W)`, two different distributions. It is implemented **so the demo can show it
failing**, not as a candidate.

- **Unbiased if:** the outcome model is correctly specified *and* extrapolates correctly outside its
  training support. Neither is checkable from the data.
- **Cannot tell you:** anything about the region where it has no training data — which is precisely
  the region of interest.

### Inverse propensity scoring (IPS)

```
μ̂_IPS = (1/|W|) Σ_{i∈W} (T_i / ε) · Y_i
```

Each explored order stands in for `1/ε` of its peers. Unbiased whenever ε > 0:

```
E[(T/ε)·Y] = E[ E[T|x]/ε · Y(ship) ] = E[Y(ship)]
```

- **Unbiased if:** propensities are correct. They are, by logging.
- **Cannot tell you:** anything with useful precision when ε is small. Variance scales like `1/ε`.
  Report the **effective sample size** `(Σw)²/Σw²` alongside it — a confident-looking IPS estimate
  resting on 40 explored orders is not a measurement.

### Self-normalised IPS (SNIPS)

```
μ̂_SNIPS = Σ (T_i/ε)·Y_i  /  Σ (T_i/ε)
```

Divides by the realised weight total rather than `|W|`. **Consistent but slightly biased** in finite
samples; typically much lower variance, and it cannot return a value outside the range of observed
outcomes — IPS can, which is how you get a "27% RTO rate" estimate of −3%.

- **Cannot tell you:** an unbiased answer at small sample sizes. Trades a little bias for a lot of
  variance, which is usually the right trade and should be stated rather than hidden.

### Doubly robust (DR) — the one we report

```
μ̂_DR = (1/|W|) Σ_{i∈W} [ ĝ(x_i) + (T_i/ε)·(Y_i − ĝ(x_i)) ]
```

Model-based prediction, plus an IPS correction applied to the model's *residuals*.

Unbiased if **either** the outcome model or the propensities are correct. Here the propensities are
correct by construction, so DR is unbiased **even when `ĝ` is badly biased** — and because the
correction acts on residuals rather than outcomes, its variance is far below plain IPS.

This is the estimator the pitch reports, and the reason is worth saying out loud: it takes the
biased model the incumbent architecture would have used anyway, and repairs it using a small amount
of randomisation.

- **Cannot tell you:** anything if ε = 0. No estimator can. DR is not magic; it is IPS with a
  variance reduction.

## 4. Confidence intervals

Nonparametric bootstrap over `W`, 500 resamples, percentile intervals. Chosen over analytic
standard errors because the IPS weights make the sampling distribution visibly non-normal at small
ε, and a symmetric interval would misrepresent it.

**Intervals are reported everywhere, always.** A point estimate of the honest number, presented
without its uncertainty, would repeat the incumbent metric's central sin in a more sophisticated
costume.

## 5. An estimator we deliberately did not implement

The build plan named **Lakkaraju et al.'s contraction technique** (KDD 2017). It is not implemented,
and the reason is a design judgement worth recording.

Contraction solves selective labels when there is **no randomisation available**. It exploits
quasi-random assignment of cases to multiple decision-makers of differing leniency: evaluate the
algorithm on the most lenient decision-maker's caseload, where the observed fraction is largest.

That requires (a) several decision-makers, (b) near-random assignment of cases to them, and (c) real
variation in their leniency. A merchant running one COD policy has **none of the three**.

More to the point, contraction is a *substitute* for randomisation, and this project's entire
argument is that the randomisation should exist. Having built the exploration arm, using a technique
designed to cope with its absence would be strictly worse — more assumptions, wider intervals, no
benefit.

Implementing it anyway to name-drop the paper would have been decoration. It is cited in the
[problem statement](../00-problem/problem-statement.md) for the framing it provides, which is what
it actually contributes here.

## 6. Assumptions, and what breaks them

| Assumption | Breaks when | Detectable? |
|---|---|---|
| ε > 0 on the blocked set | Exploration is switched off, or a human overrides it | Yes — effective sample size collapses |
| Logged propensity = propensity used | Someone recomputes it from a newer model | **No** — this is why it is an invariant in code, not a convention |
| Randomisation is genuine | Ops staff quietly rescue "obviously fine" orders from the arm | Only by audit |
| Stationarity | Seasonality, courier drift, festival spikes | Not from a single period |
| SUTVA | Merchant-wide reputation effects | No |

Row two is the one that would silently destroy every number in this project, and it is an
engineering property rather than a statistical one. It is enforced by
`test_logged_propensity_matches_the_sampled_action`.

## 7. Validation

Every estimator is scored against `oracle_ledger`, which reads the potential outcomes the
estimators cannot see. The acceptance bar is stated before the results, in
[evaluation-protocol.md](evaluation-protocol.md):

- DM is **expected to fail** and its failure is part of the demonstration.
- IPS, SNIPS and DR must recover the oracle value within their reported confidence intervals.
- An estimator that fails its own unbiasedness test does not appear in the pitch.
