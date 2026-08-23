# Unit economics and the decision rule

**Status:** stable · **Last updated:** 2026-08-29 · **Module:** `src/netlift/decide/`

## 1. The rule

Blocking is correct only when the expected loss from shipping exceeds the expected gain:

```
block  iff   p(RTO) · rto_cost   >   (1 − p(RTO)) · margin
```

Rearranged, this is a **per-order threshold**:

```
block  iff   p(RTO)  >  breakeven_i        where   breakeven_i = margin_i / (margin_i + rto_cost_i)
```

Both quantities are in rupees, and both vary by order.

## 2. Why a single risk threshold is provably suboptimal

If `breakeven_i` were constant, thresholding on `p` would be optimal. It is not constant:

- `margin_i = order_value_i × margin_rate` — order value is lognormal, spanning ₹199 to ₹14,999
- `rto_cost_i` is roughly **flat** at ₹180–240, because it is dominated by freight both ways

So break-even rises with order value. At a 30% margin:

| Order value | Margin | RTO cost | Break-even p(RTO) |
|---:|---:|---:|---:|
| ₹399 | ₹120 | ₹210 | **0.363** |
| ₹899 | ₹270 | ₹210 | **0.563** |
| ₹4,999 | ₹1,500 | ₹210 | **0.877** |

A ₹399 order and a ₹4,999 order at identical risk are **opposite decisions**. Every product in this
market buckets by risk alone, which discards order value entirely and therefore cannot express this.

With a *perfectly known* `p`, per-order EV strictly dominates any single threshold. With an
*estimated* `p`, that is no longer guaranteed — extra precision in the threshold may not survive
noise in the probability. That is falsification condition F3, tested below.

## 3. Parameters and where they come from

| Parameter | Value | Source | Confidence |
|---|---|---|---|
| `rto_cost` | ₹180–240 all-in | [trade sources](../00-problem/market-research.md) | Medium — not audited |
| `margin_rate` | 0.30 default, merchant-configurable | **ASSUMPTION** | Low |
| `contact_cost` | ₹1 / ₹2 / ₹8 | **ASSUMPTION** — ₹5–10 figure unverified | Low |

**The margin rate is the parameter everything turns on, and we made it up.** It is exposed as a
slider in the demo for exactly that reason. Every rupee headline in this project is reported
alongside a sweep over it ([evaluation-protocol §2](evaluation-protocol.md)).

## 4. Calibration is required, and is not applied

EV arithmetic needs `p` on an absolute scale — `p × rto_cost` is meaningless for a score. The model
used here is trained with log loss, a proper scoring rule, and is well calibrated on the region
where most orders sit (ECE 0.0078).

It is **knowingly biased low on high-risk orders** (−0.104), and that bias is *reported rather than
corrected*, because every correction tested made decisions worse
([ADR-0005](../02-architecture/adr/0005-do-not-recalibrate-report-the-decision-band.md)). What
matters for this rule is calibration in the **decision band** — near each order's own break-even —
not aggregate calibration error.

## 5. Falsification condition F3 — the design, committed before the result

> **F3: if per-order EV does not beat a well-tuned bucket threshold on net rupees, the second defect
> is real but not worth fixing.**

The bar must be the *strongest* version of the incumbent, not a convenient one. Day 6's lesson was
that a comparison table without the null in it answers a question nobody asked, so all five arms:

| Arm | Uses | Why it is in the table |
|---|---|---|
| **Ship everything** | nothing | The null. If nothing beats this, the whole category is pointless |
| **Bucket, dashboard-tuned** | naive metric | What a merchant actually does today — tuned against a metric with no interior optimum |
| **Bucket, honestly tuned** | model score + honest ledger | **The real bar.** Best single risk threshold, tuned with NetLift's own measurement |
| **NetLift EV** | model score + per-order economics | The candidate |
| **Oracle EV** | true p + economics | Upper bound. Shows how much of the gap is model quality vs decision rule |

Rules fixed in advance:

- Tuning the bucket arm uses the **same information** NetLift gets — the honest ledger. Handicapping
  it to the dashboard metric would be rigging the comparison.
- Net rupees against ship-everything, on **held-out** orders, averaged over **five worlds** with a
  standard deviation. A single-world win is not a result.
- The margin rate is **swept**, not fixed. If EV wins only at one margin, that is the finding.
- Exploration cost is charged to NetLift, not to the buckets. It is a real cost of the approach.

**If EV loses, it goes in the pitch as a negative result**, and P1 is reported as "the theory is
right and the model is not good enough to exploit it" — which is itself worth knowing.
