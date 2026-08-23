# LLD — `uplift/`

**Status:** implemented Day 10 · **Depends on:** a log with **randomised** treatment assignment
**Metric and gate:** [evaluation-protocol.md](../../01-methodology/evaluation-protocol.md)

Decides **who is worth contacting, and with what**, under a contact budget.

## The point

Every product in this market fires confirmation contacts at **high-risk** orders. That is the wrong
target. Contacting someone who was always going to refuse wastes the money; so does contacting
someone who was always going to accept. Value lives in the **persuadables**.

The simulator has carried this structure since Day 2, including an 8% **sleeping dog** segment for
whom contact *increases* refusal:

| Segment | IVR effect on p(RTO) |
|---|---:|
| Sleeping dogs (8%) | **+0.162** — contact actively hurts |
| Least persuadable decile | −0.032 |
| Most persuadable decile | **−0.241** |

A model that ranks by risk targets exactly the wrong people, and cannot see the sleeping dogs at
all — they look like ordinary high-risk orders.

## Uplift needs randomisation, for the same reason the ledger does

You cannot learn a treatment effect from a policy that chose its own treatments. If contacts were
sent to high-risk orders, the contacted and uncontacted populations differ in every way that
matters, and the difference in their outcomes is confounded beyond repair.

So `uplift/` requires a log in which the treatment was **randomly assigned with logged
propensities** — structurally the same requirement as
[causal-framing §5](../../01-methodology/causal-framing.md), arrived at from a different direction.
`InterventionExplorer` in `sim/policies.py` provides it: a randomised pilot across
`{ship_cod, whatsapp, sms, ivr, prepaid_offer}`.

## Files

| File | Responsibility |
|---|---|
| `tlearner.py` | `TLearner` — one outcome model per treatment arm; per-order uplift |
| `assign.py` | Budget-constrained assignment; the value model that turns uplift into rupees |

## Public contract

```python
# tlearner.py
@dataclass
class TLearner:
    def fit(log) -> TLearner                    # requires >=2 arms with logged propensities
    def predict_uplift(df) -> pd.DataFrame      # one column per treatment: p(RTO|control) - p(RTO|a)
    def best_treatment(df, economics) -> pd.DataFrame

# assign.py
def treatment_value(uplift, df, economics, action) -> np.ndarray
    #  = uplift * (margin + rto_cost) - contact_cost      -- rupees, per order
def assign_under_budget(values, costs, budget) -> np.ndarray   # greedy by value-per-rupee
def propensity_baseline(scores, costs, budget, action) -> np.ndarray   # contact the riskiest
```

## The value model

Treating order *i* with action *a* changes expected value by:

```
Δ(a) = [p(RTO|control) − p(RTO|a)] × (margin + rto_cost)  −  contact_cost(a)
                ╰─── uplift ───╯       ╰─ what is at stake ─╯
```

`(margin + rto_cost)` is what a prevented RTO is worth: the margin retained *plus* the cost avoided.
So the same uplift is worth far more on a high-value order — which is why assignment cannot rank on
uplift alone, and why a sleeping dog with negative uplift must never be contacted at any budget.

## Invariants

1. **Fitting requires randomised assignment.** `TLearner.fit` raises if the log has fewer than two
   treatment arms, rather than silently learning a confounded effect.
2. **Assignment maximises rupees, not uplift.** Ranking by uplift alone ignores order value and
   contact cost.
3. **Negative-uplift orders are never contacted**, at any budget. Sleeping dogs cost money twice —
   the contact and the RTO it causes.
4. **Contact costs are `ASSUMPTION`s** (the ₹5–10 figure is still unverified). Every budget result
   is reported as a **sensitivity curve over contact cost**, never a single number.
5. **`uplift/` never reads a potential outcome.** It consumes a decision log like every other
   product-path module.

## The gate, set before building

Same discipline as F3 and [ADR-0002](../adr/0002-llm-scope-address-parsing-only.md):

> **Metric:** incremental RTOs prevented per ₹100 of contact spend, on held-out orders, averaged
> over five worlds.
> **Baseline:** propensity targeting — contact the highest-risk orders until the budget is spent,
> which is what the market does today.
> **If uplift does not beat propensity targeting, it is reported as a negative result** and P2 is
> written up as "the structure is real and our model cannot exploit it."

## Edge cases

| Case | Behaviour |
|---|---|
| An arm with too few observations | Excluded from `predict_uplift`, with a warning in the report |
| Budget larger than the cost of contacting everyone | Contacts every positive-value order, no more |
| All uplifts negative | Contacts nobody; spend is ₹0 and that is the correct answer |
| Contact cost of zero | Still bounded by budget; ranking falls back to raw uplift value |
