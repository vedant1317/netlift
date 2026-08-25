# What broke and how I got out

> **This is a graded submission field.** Write the entry while the bug is fresh — it cannot be
> reconstructed on 4 Sep. One entry per real failure: what broke, what I *thought* was wrong, what
> was *actually* wrong, and how I found it.

---

## 2026-08-23 · Day 1

### `uv sync` failed on a missing README

**What broke.** First `uv sync` died with a wall of hatchling traceback ending in
`OSError: Readme file does not exist: README.md`.

**What I thought was wrong.** The traceback is ~20 lines of hatchling internals, so my first read
was that the build backend or the `[tool.hatch.build.targets.wheel]` packages path was misconfigured
— I'd written a `src/` layout and assumed I'd got the package discovery wrong.

**What was actually wrong.** Nothing to do with packaging. `pyproject.toml` declared
`readme = "README.md"`, and I hadn't written the README yet — it was scheduled for Day 13. Hatchling
validates metadata fields before it builds anything, so a missing README is a hard failure, not a
warning.

**How I got out.** Read the *last* line of the traceback rather than the first. Wrote the README
immediately.

**What it actually changed.** The README moved from Day 13 to Day 1, and that turned out to be the
right order anyway: writing the judge-facing pitch on Day 1 forced me to state the scope limits
(no RTO-scoring API in test mode, simulator-based evaluation) before building anything, rather than
discovering on Day 13 that the honest version of the pitch was weaker than the one I'd been
carrying in my head. A packaging error accidentally enforced good practice.

**Lesson.** In a build where documentation is a deliverable, let the tooling demand it early.

---

## 2026-08-24 · Day 2

### The simulator was calibrated to a sample of 30 numbers

**What broke.** Calibration solved for the intercept and the geographic spread so the simulated
world would reproduce the published Indian base rates — 26% COD RTO nationally, an 18–35% spread
across cities. The solver reported success. Then I generated a fresh population and validated it:

```
COD RTO rate         0.2522   target 0.26     (4 standard errors low)
City rate, 95th pct  0.3100   target 0.35     FAIL
```

Calibration had converged to the target and the target was still missed.

**What I thought was wrong.** Three wrong guesses, in order.

First, that the potential outcomes were biased — that `y = u < p` was somehow correlating `u` with
`p`. Checked: `mean(u) = 0.498`, and `mean(y) = 0.2522` against `mean(p) = 0.2515`. Outcomes track
their probabilities exactly. Not it.

Second, that the calibration probe and the generated population were drawn from different
distributions — some parameter not being threaded through. Read the code twice. Both call the same
`draw_population` with the same config. Not it.

Third, sampling noise. But n=50,000 gives a standard error around 0.002, and the gap was 0.008.
Too big.

**What was actually wrong.** I stopped guessing and printed the same statistic on both populations:

```
mean p (probe, n=200k)      = 0.2600     <- exactly the target
mean p (generated, n=50k)   = 0.2515
city spread (probe)         = 0.174 .. 0.344
city spread (generated)     = 0.183 .. 0.318
```

Two samples from what I believed was the same distribution, disagreeing systematically. That
narrowed it to something drawn *per sample* that should not have been.

It was the geography. `city_z_by_city = rng.standard_normal(cfg.n_cities)` — **30 draws.** The
per-city latent effects were being resampled every time a population was generated. Calibration had
solved `beta0` and `city_sigma` against one particular realisation of those 30 numbers, and a
30-sample estimate of a distribution's spread is wildly noisy. The next population drew a different
30, and the carefully solved parameters no longer applied.

The mean shifted too, because `E[sigmoid(x)] ≠ sigmoid(E[x])` — Jensen's inequality. A different set
of city effects moves the *average probability* even when the effects average to roughly zero.

**How I got out.** Made geography a fixed property of the world rather than a per-sample draw.
Cities now get evenly spaced normal quantiles, `z_c = Φ⁻¹((c + 0.5) / n_cities)`, computed
deterministically. No sampling, so calibration transfers exactly to any population drawn afterwards.

That required an inverse normal CDF without adding scipy (Winitzki's approximation plus two Newton
steps on `math.erf`). Observable city *tier* is assigned by a fixed jittered ordering, so tier
correlates with the latent effect — real tier-3 cities do have worse RTO — without being a perfect
proxy for it, which would have handed the model the answer.

After the fix, all seven grounding checks pass, and calibration holds on samples it was never solved
against: 0.2592, 0.2595, 0.2619, 0.2647 across four fresh seeds.

**What it actually changed.** Two things, and the second matters more than the fix.

A regression test now exists specifically for this
(`test_geography_is_stable_across_samples`), plus `test_calibration_transfers_to_fresh_samples`,
which is the property I actually care about — calibration must hold on data it did not see.

And it changed what I think the real risk of this project is. I had been treating the simulator as
the easy part and the estimators as the hard part. But this bug would have been *completely
invisible* downstream: the world would have looked plausible, every RTO rate would have been in a
believable range, and the off-policy estimators would have been validated against a world that
quietly didn't match its stated grounding. The pitch says "marginals grounded in published data" —
that sentence would have been false, and nothing would have caught it. The only reason it surfaced
is that validation is a test with a numeric tolerance rather than a chart someone glances at.

**Lesson.** A random effect over a small number of groups is a *sample*, not a *parameter*. If you
calibrate against it, you have fitted the sample. And: check that a fitted thing transfers to data it
was not fitted on — which is, with some irony, the exact failure mode this entire project exists to
criticise. I built a miniature version of the selective-labels problem into my own simulator on day
two and did not notice until the numbers disagreed.

---

## 2026-08-25 · Day 3

### I almost shipped a headline that was an artifact of my own assumption

**What broke.** Not code. The argument.

The incumbent replay produced exactly the result the project was hoping for, and it was
spectacular:

```
Dashboard reports    +Rs 2,269,847 saved
Truth                -Rs 1,480,579 lost
False-positive rate           62.7%
```

A sign flip. The dashboard claims you saved ₹2.27M; you actually destroyed ₹1.48M of value. I
wrote it down as the headline slide and started building the CLI around it.

**What I thought was right.** That I had demonstrated COD Intelligence loses merchants money.

**What was actually wrong.** The sign of that number is controlled by `contribution_margin_rate`,
which is **0.30 in `priors.yaml` and is labelled `ASSUMPTION`** — I made it up. I had labelled it
honestly on Day 1 and then, two days later, built a headline on top of it as if it were sourced.

The arithmetic is not subtle once you look. Blocking pays only when

```
p(RTO) × rto_cost  >  (1 − p(RTO)) × margin
```

At a 30% margin on a mean order of ~₹1,187, margin is ~₹356 against an RTO cost of ~₹210, so
blocking is correct only above **p(RTO) = 0.63**. Almost nothing in a population with a 26% base
rate clears that. Of course blocking 18% of orders destroyed value — I had assumed a margin that
made blocking almost never correct.

**How I got out.** Swept the margin rate instead of asserting one:

```
margin   break-even p(RTO)      true net      dashboard says
   10%               0.361      + 71,680          +2,269,847
   15%               0.459      -316,384          +2,269,847
   20%               0.531      -704,450          +2,269,847
   30%               0.629    -1,480,579          +2,269,847
   40%               0.694    -2,256,709          +2,269,847
```

The truth changes sign across a plausible range of merchant economics. **The dashboard figure does
not move at all.**

**What it actually changed.** The finding got weaker and the argument got much stronger.

The claim is no longer "COD Intelligence loses money" — which was unfalsifiable marketing dressed
as a result, and which a Razorpay judge would have dismantled in one question by asking where the
margin number came from. The claim is now:

> The reported metric is **invariant to the quantity that determines whether the decision was
> correct.** It returns the same rupee figure whether the policy earned or destroyed value.

That is a statement about the metric's structure rather than about anyone's P&L, it survives any
choice of margin, and it is a much better argument for per-order expected value (P1) than the
sensational version was.

I also stopped to check whether my replica scorer was a strawman, since a weak incumbent would have
inflated the result the same way. It scores **AUC 0.608 against an oracle ceiling of 0.677** — the
ceiling is low because RTO is genuinely stochastic, and the replica captures most of the available
signal. Fair fight.

That check produced the day's best finding by accident: under a **perfect** risk model, blocking 18%
of orders still yields a **54.3%** false-positive rate (against 62.7% for the replica). False
positives are not a model-quality problem. p(RTO) is simply never close to 1 for most of the
population, so no quantity of extra features moves that floor. Only changing the decision *rule*
does.

**Lesson.** Label your assumptions on day one, then check on day three whether you have started
quoting them as findings. The failure mode is not making an assumption — it is forgetting you did.
Three tests now enforce the corrected framing: `test_dashboard_metric_is_invariant_to_margin`,
`test_false_positives_are_not_a_model_quality_problem`, and `test_replica_scorer_is_a_fair_strawman`.

---

## 2026-08-26 · Day 4

### The estimator was answering a slightly different question than the oracle

**What broke.** With the estimators built, I swept the exploration rate to check that more
exploration means tighter intervals. It did. But the highest-exploration run stopped covering the
truth:

```
 eps   effective n      DR net       CI width   covers?
  2%           246  -1,332,191      1,049,197      True
  5%           555  -1,624,684        577,309      True
 10%          1107  -1,455,464        362,404      True
 20%          2210  -1,249,136        237,794     False
```

The wrong direction. More data should not make an unbiased estimator wrong.

**What I thought was wrong.** That the doubly-robust estimator was inheriting bias from its outcome
model, and that at high ε the IPS correction term was somehow being overwhelmed. I started reading
the DR implementation looking for a sign error in the residual correction.

**What was actually wrong.** Nothing in the estimator. The bias was in what I was comparing it
*to*.

The pattern gave it away: the error grows monotonically with ε, and the ratio looked suspiciously
like `1 − ε`. Under an exploring policy, the number of orders **actually blocked** is
`|W|·(1−ε)`, while the number the base policy **would block** is `|W|`. My `estimated_ledger`
scaled its per-order estimate by the first; the oracle ledger scaled by the second.

So at ε = 20% the estimate was low by almost exactly 20%, and at ε = 2% by almost exactly 2% —
which is why the bug hid at the small ε values I had been testing with, and only surfaced when I
pushed exploration up.

Both quantities are meaningful. "What did my exploring policy cost me?" and "what is my blocking
policy actually worth?" are different questions. But only the second is the one a merchant is
asking, and only the second is what the oracle computes.

**How I got out.** Scaled by `would_block` rather than `action == "block"`, and wrote the estimand
into the `EstimatedLedger` docstring in the imperative — *this evaluates the base policy, not the
policy that generated the log* — because the code cannot tell you which question it is answering
and the two differ by a term that looks like noise until it doesn't.

After the fix, all four exploration rates cover, and the error shrinks monotonically as it should:

```
 eps   effective n      DR net       truth      error   covers?
  2%           246  -1,363,190  -1,480,579      +7.9%      True
  5%           555  -1,712,544  -1,480,579     -15.7%      True
 10%          1107  -1,621,379  -1,480,579      -9.5%      True
 20%          2210  -1,569,837  -1,480,579      -6.0%      True
```

**What it actually changed.** This is the second time in four days that a bug turned out to be a
mismatch between two things I believed were the same quantity — Day 2 was calibration fitted to one
sample and applied to another, this is an estimand defined one way and compared against another.
Neither was a coding error in any useful sense. Both were me being imprecise about *what the number
means* and letting the code inherit the imprecision.

It also produced an honest limitation I would not otherwise have measured. Estimating a **rate** is
much easier than estimating a **rupee total**: order value is lognormal, so `V(ship)` is
heavy-tailed and its IPS estimate is far noisier. At ε = 10% the false-positive rate lands within
0.1 points of truth while the net rupee figure still carries a ±14% interval. That is now asserted
by `test_rates_are_easier_to_estimate_than_rupees`, so it cannot quietly stop being true, and it
belongs in the pitch — a merchant should be told which of these numbers to trust first.

**Lesson.** When an estimator gets *worse* with more data, suspect the comparison before the
estimator. And write the estimand down in words, next to the code, in a sentence that says which
question is being answered — because "the ledger" is not a question, and I had two of them.

---

## 2026-08-27 · Day 5

### I spent three days making the weaker version of my own argument

**What broke.** Nothing. That is what took so long to notice.

Since Day 3 the pitch had been: *the dashboard metric overstates savings, and is invariant to the
margin that decides whether blocking was correct.* Both true, both demonstrated, both tested. I was
ready to freeze it.

While writing the falsification section I ran a block-rate sweep in a regime where blocking
genuinely earns money — trying to falsify my own claim by finding a setting where the metric is
roughly right. It never was. But the table showed something I had not been looking for:

```
block rate     true net    dashboard
       1%       38,819      268,796
      11%      103,991    1,385,399   <- true optimum
      25%       -6,041    3,244,596
      45%     -270,226    5,719,020
```

The right column never stops rising. The left column peaks at 11% and then falls through zero.

**What I had been missing.** "Overstates" is a much weaker criticism than I had been treating it as.
A metric that overstates by a constant factor is still perfectly usable — you can rank policies
with it, tune against it, and land on the right answer. Bias in a decision metric is only fatal if
it distorts the *ordering*.

And this one does, in the worst possible way. `naive_saving` sums non-negative `rto_cost` terms over
the blocked set, so blocking one more order can only increase it. It is **monotone non-decreasing in
the blocked set**, which means its maximum over all policies is *block everything*. It has no
interior optimum at all. A merchant tuning against it is not receiving a noisy signal — they are
receiving a signal that points away from the optimum, without bound, forever.

**How I got out.** Reframed the central claim around the monotonicity, and stated it as a
proposition rather than a measurement: it follows from the metric's *form*, so it holds for any
population, any base rate, any margin, any risk model. The simulator illustrates it; nothing about
the argument depends on the simulator being realistic.

Then measured the damage: following the reported number from its true optimum to a 45% block rate
destroys ₹374,217 of real value while the dashboard reports a 4.1× improvement.

**What it actually changed.** The claim is now parameter-free, which is the property I have been
chasing since the Day 3 margin scare. Everything else in this project depends on
`ASSUMPTION`-tagged priors and can be argued with. This cannot — it is arithmetic about the
definition. Four tests pin it: monotonicity, no interior optimum for the dashboard, an interior
optimum for the truth, and the value destroyed between them.

It also, belatedly, explains why every vendor in this market converged on the same architecture.
If your success metric is maximised by blocking more, the product will drift toward blocking more.
Nobody had to decide that.

**Lesson.** Having a defensible claim is not the same as having the strongest true claim, and the
gap between them is invisible from the inside — the weaker version passes all its own tests. The
thing that surfaced it was writing the falsification section, i.e. actively trying to prove myself
wrong. Three days of confirmation would not have found it. Front-load the falsification attempt
next time, rather than treating it as a write-up step.

---

## 2026-08-28 · Day 6

### I wrote an ADR in the morning and superseded it in the afternoon

**What broke.** Day 1 flagged open question Q5 as "the most likely place this project is quietly
wrong": isotonic calibration fitted on shipped-only data is calibrated for shipped orders, which is
not the population the policy decides over. Day 6 opened by testing it.

Q5 was real, and worse than I expected:

```
ECE on held-out naturally-shipped orders (the model's own test set)   0.0068
ECE on the exploration arm (unbiased sample of the blocked region)    0.1077
```

A model that looks essentially perfectly calibrated on its own test set is 16× worse where it makes
decisions, under-predicting risk by ~8 points in every decile. I measured four ways of fixing it,
ranked them by decision regret against an oracle, wrote [ADR-0004](../02-architecture/adr/0004-calibrate-on-the-ips-weighted-union.md)
choosing IPS-weighted isotonic, and started implementing.

Then the implementation disagreed with its own ADR. On a clean held-out split, calibration made
every ECE figure *worse* while halving the bias.

**What I thought was wrong.** That my implementation had drifted from what the ADR measured — the
ADR trained on naturally-shipped orders, the code trained on all shipped. I rewrote the comparison
against the actual shipped code expecting the discrepancy to vanish.

It got worse. **Uncalibrated had the lowest regret**, in both training configurations.

**What was actually wrong.** ADR-0004 compared calibration methods against each other and **never
tested the null hypothesis.** It had no "don't calibrate" row. I had taken
[`causal-framing.md`](../01-methodology/causal-framing.md)'s line — *calibration is a precondition,
not a refinement* — as settled, so the only question I thought I had was *which* calibrator.

Across five independent worlds:

| Method | Mean regret | Blocked-region bias |
|---|---:|---:|
| **Uncalibrated** | **−₹79,576** ± 14,596 | −0.0816 |
| Isotonic on natural | −₹106,469 ± 15,722 | −0.0453 |
| Isotonic, IPS-weighted (ADR-0004's pick) | −₹112,051 ± 15,679 | −0.0289 |
| Platt, IPS-weighted | −₹103,815 ± 12,909 | −0.0314 |

Every method reduces bias and increases regret. Uncalibrated beats ADR-0004's choice by
₹32,475 ± 11,246 — 2.9σ, not split noise.

**How I got out.** Tested two mechanisms and rejected both. *Resolution loss from isotonic's step
function?* No — Platt produces 16,784 distinct values against isotonic's 65 and still loses.
*Variance in the correction from a thin exploration arm?* No — the penalty survives at ε=90% with
6,863 explored orders.

The answer came from splitting by **true** `p(RTO)`, so the regions don't depend on the method being
tested:

| Region (by true p) | ECE uncalibrated | ECE calibrated |
|---|---:|---:|
| Bulk (low risk) | 0.0588 | 0.0595 |
| **Near the decision threshold** | **0.0449** | **0.0713** |
| Tail (high risk) | 0.1753 | 0.1524 |

Decision agreement with the oracle, among near-threshold orders: **84.8% → 79.6%**.

**Calibration fixes the region where the bias is, and damages the region where the decision is.**
The selection bias lives in the tail, because the tail is what the incumbent blocked. But an EV rule
fires where `p` crosses break-even — around 0.30 at a 10% margin, which is in the bulk. IPS
weighting drags the fit toward the tail and pays for it in the bulk.

Wrote [ADR-0005](../02-architecture/adr/0005-do-not-recalibrate-report-the-decision-band.md)
superseding ADR-0004, and marked ADR-0004 superseded rather than editing it — the record of what I
believed at 11am is the point of having ADRs at all.

**What it actually changed.** The project gained its second transferable finding, and it rhymes with
the first: **ECE is the wrong target for a decision system.** An aggregate calibration score
averages over the region that matters, exactly as "cost saved" averages over the orders it never
observed. I have now caught the same failure mode twice — once in the incumbent's metric, once in my
own choice of model metric. The second one was wearing a respectable statistical costume and I
walked straight into it.

`ece_decision_band` now sits beside the regional figures, and `CalibrationReport` has a test
asserting it has no scalar `ece` field, so nobody can reintroduce a single quotable number.

**Lesson.** Three days ago I learned to front-load falsification. I front-loaded it against the
*incumbent's* claim and not against my own design assumption. "Which of these four?" is not a
question, it is four answers with the real question — "any of these?" — already assumed away. Put
the null in the comparison table, always.

---

## 2026-08-29 · Day 7

### I built the bar my own method had to clear, and built it badly — twice

**What broke.** Falsification F3 asks whether per-order expected value beats a well-tuned risk
threshold. The whole result depends on "well-tuned" being true, so I wrote the comparison design
into [economics.md](../01-methodology/economics.md) before measuring, including the line *"the bar
must be the strongest version of the incumbent, not a convenient one."*

Then I ran it and got a bucket arm with **negative** net value: −₹31,764 against shipping
everything. That should be impossible. "Set the threshold above every score and block nothing"
earns exactly zero, so a tuned threshold can never do worse.

EV was winning by 5.8σ. It would have been very easy to write that down.

**What I thought was wrong.** A bug in `oracle_ledger`, or in how the train/test split carried
`contribution_margin`. I went looking through the ledger code first — which is where you look when
you want the flattering number to survive.

**What was actually wrong.** Twice, in two different ways.

*First:* my tuning grid was `np.arange(0.50, 1.00, 0.01)`, topping out at the 99th percentile. The
optimal threshold sat at the **99.5th**. At q=0.99 the test value is −₹7,794; at q=0.995 it is
+₹3,127. I had searched a grid that excluded the answer, and the grid's own edge became the
result.

*Second, after fixing the grid:* the bucket arm was **still** negative. The optimal single threshold
blocks 0.02% of orders — about six orders out of 30,000. Selecting a threshold by scoring it on the
same data produced a train value that was positive noise and a test value that was negative noise.
The tuner was overfitting to a handful of orders.

**How I got out.** Rebuilt the tuner properly, in
[`decide/tuning.py`](../../src/netlift/decide/tuning.py):

- a grid dense in the tail, out to the 99.98th percentile,
- **"never block" explicitly in the search space**, because a merchant who could measure honestly
  would switch off a threshold that loses money — so the bar can never be worse than the null,
- threshold selection on a **held-out validation split**, not on the data it is scored on.

The bucket arm settled at roughly zero, which is the honest answer: at realistic margins the best
single risk threshold is worth approximately nothing, and the sign of that nothing is noise.

F3 still passes, and the corrected margin is the one I trust:

| Margin | Tuned bucket | NetLift EV | After exploration | Oracle EV | EV − bucket |
|---:|---:|---:|---:|---:|---:|
| 10% | −₹20,699 | +₹194,638 | +₹174,434 | +₹333,694 | **+₹215,337 (4.2σ)** |
| 20% | −₹4,610 | +₹29,639 | +₹25,474 | +₹108,815 | **+₹34,249 (4.3σ)** |
| 30% | −₹2,178 | +₹4,833 | +₹3,919 | +₹43,135 | +₹7,011 (1.2σ, **tie**) |

**And a third instance of the same thing, an hour later.** Moving the comparison into the test suite
at reduced scale (n=15,000), the "advantage shrinks as margins rise" assertion *reversed*. Same
cause: at that size the tuner overfits so badly it blocks 30% of orders where the optimum is 1%.
The claim is real, but it is a claim about *adequately sampled* tuning, so the test is marked `slow`
and runs at the scale the claim was measured at — rather than being quietly weakened until it
passed.

**What it actually changed.** The honest F3 answer is narrower than the raw numbers suggest. EV wins
decisively at 10% and 20% margins and **ties at 30%**, where almost nothing should be blocked and
both policies converge on shipping everything. That belongs in the pitch: NetLift is worth most to
thin-margin merchants, and a fat-margin merchant should probably not run it at all.

It also produced the mechanism, which is a better slide than the win itself. Break-even spans
0.111–0.594 across orders while the model's risk score spans only 0.154–0.342. **Break-even varies
2.6× more than risk does**, because it tracks order value while RTO cost stays flat. A threshold on
risk cannot see the variable that dominates the decision. That is why the bucket arm is worth zero —
not because it is badly tuned, but because it is measuring along nearly the wrong axis.

**Lesson.** Three days ago: front-load falsification. Two days ago: put the null in the comparison
table. Today: **when you build your opponent, you will build it weak, and you will not notice
because the result looks good.** All three are the same failure wearing different clothes — the
error that flatters you is the one you stop debugging early. The tell was mechanical and I should
learn it: a baseline that scores *worse than doing nothing* is never a finding, it is always a bug.

---

## 2026-08-30 · Day 8

### The gate I set on day one failed, and I nearly measured it against the wrong baseline

**What broke.** Two things, and the second is the one that matters.

*First, a data bug.* The address generator drew locality and city independently, producing
"Gomti Nagar, Pune" — Gomti Nagar is in Lucknow. **Every** address was internally inconsistent,
which meant the `pin_locality_mismatch` defect was indistinguishable from the baseline and the label
the scorer would be graded on carried no information at all. Caught by printing ten addresses and
reading them, which took thirty seconds and should have been the first thing I did.

*Second, the real one.* [ADR-0002](../02-architecture/adr/0002-llm-scope-address-parsing-only.md)
set a gate on day one: if the address scorer does not improve the model, it comes out of the feature
set. Day 8 ran it.

My first run compared "model with address features" against "model without", using the existing
`OBSERVED_COLUMNS` as the baseline. The scorer added +0.0016 AUC. I was about to write that down as
the answer when I noticed what the baseline contained: `address_defect_count` and six
`address_has_*` boolean flags.

**No merchant has labelled address defect flags.** They are an artefact of my simulator. I had been
handing the baseline the very information the scorer exists to *produce*, and then reporting that
producing it added nothing. The comparison was meaningless in the scorer's favour and against it at
the same time — it would have understated the feature while resting on a baseline that could not
exist.

**How I got out.** Rebuilt the comparison so the baseline is a model with **no address information
at all**, which is what a real deployment starts from:

| Feature set | Held-out AUC | vs baseline |
|---|---:|---:|
| No address information | 0.5839 | — |
| + defect **count** only (one regex) | 0.5884 | +0.0045 |
| **+ scorer features from text** | **0.5855** | **+0.0016** |
| + true defect flags (unavailable in reality) | 0.5861 | +0.0022 |

Decision value across five worlds: **+₹508 ± 1,931 — 0.3σ.** Noise. On defective addresses alone,
−₹285. A one-line regex counting defects beats the full scorer, and neither is distinguishable from
zero.

**The gate failed, so I honoured it.** Address features are out of the risk model
([ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md)); the scorer stays
as explainability, with a test asserting the features are absent from `FEATURES` so it cannot be
quietly reversed.

**What it actually changed.** Understanding *why* it failed turned a null into something useful. In
the DGP, `address_quality = Beta(6,2) × 0.85^defect_count`. The Beta noise dominates: observable
defects correlate with RTO at **r = 0.058**. There is almost nothing to find, however well the text
is parsed.

And **the 0.85 is an `ASSUMPTION` I invented with no source.** Sweeping it:

| Defect penalty | corr(defects, RTO) | AUC gain |
|---:|---:|---:|
| 0.85 *(mine)* | 0.058 | +0.007 |
| 0.70 | 0.104 | +0.020 |
| 0.55 | 0.144 | +0.036 |

So the honest output is a condition rather than a verdict: *an address scorer pays for itself when
observable defects correlate with RTO at roughly r ≥ 0.10; ours correlate at 0.058, a number I chose
and cannot source.* Market research says address quality is a top-two RTO cause, which points the
other way — and that is a reason to distrust my parameter, **not** a licence to retune it until the
feature wins.

The temptation to do exactly that was strong and specific: this is an AI buildathon, and the gate
just removed the LLM from the model. I want to record that I felt it, because "the assumption I
invented happens to be the one that decides whether my most demo-friendly component survives" is the
precise situation where a number gets quietly adjusted.

**A separate honesty problem, unresolved.** There is no `ANTHROPIC_API_KEY` in this environment, so
**every number above comes from the deterministic fallback.** The LLM path is implemented, cached,
and unit-tested against injected failures — but it has never executed against the live API. That
belongs in the README where a judge reads it first, not in a footnote where they find it themselves.

**Lesson.** Day 5: front-load falsification. Day 6: put the null in the comparison. Day 7: your
opponent will be built weak. Today: **check what the baseline already knows.** All four are the same
question — *what is this number actually being compared against?* — and I have now got it wrong four
different ways in four days. The recurring tell is that I only inspect the comparison when the
result surprises me, which means a wrong comparison producing an unsurprising result would still be
sitting in this repo.

---

## 2026-08-31 · Day 9

### Three boundary bugs, and only one of them raised an error

**What broke.** The Razorpay adapter went together cleanly — signature verification passed on the
first try, fixtures signed and verified, tampered bodies rejected. Then I wired the end-to-end path
and it returned `None` for every order.

**Bug 1 — order ids change type at a system boundary, silently.** Order ids are `np.int64` inside
the simulator. Razorpay echoes them back in `receipt`, which is **text**. So
`event.order_id not in self._by_id.index` was comparing `"6357"` against an index of integers, never
matching, and `handle_webhook` returned "no decision" exactly as designed for an unknown order.

No exception. No warning. A production system would have processed webhooks all day and quietly
decided nothing, and the only symptom would have been a decision count of zero on a dashboard
nobody was watching yet.

**Bug 2 — I took the wrong entity out of the payload.** An `order.paid` webhook nests **both** a
payment entity and an order entity under `payload`. Only the order carries `receipt` — our id; the
payment carries `order_id`, which is Razorpay's. My `_first_entity` took whichever came first in
dict order, so half the event types would have yielded an empty order id.

I only caught this because I deliberately put `payment` first in the fixture. Had I written the
fixture in the order that felt natural — order, then payment — the bug would have passed every test
I wrote and shipped.

**Bug 3 — `TypeError: Object of type int64 is not JSON serializable`**, when signing a fixture with
a pandas order id. This one raised loudly and took ten seconds to fix. It is in this list only as a
contrast.

**How I got out.** Normalised at the boundary rather than at the call sites: order ids are coerced
to `str` once, when the index is built and when a webhook is read. `_first_entity` now selects the
entity that carries our own reference instead of trusting dict order. Fixture ids are coerced too.

Three regression tests, and the one I care about most is
`test_reserialising_the_body_breaks_the_signature` — which is not a bug I hit, but the one that
would have been next: `json.dumps(json.loads(body))` changes whitespace and key order, the HMAC
stops matching, and it is the single most common way this integration fails in production.

**What it actually changed.** Bug 1 is the pattern worth keeping. Every failure this week that cost
real time has been silent: Day 2's calibration fitted a sample and transferred wrong, Day 4's
estimand answered a different question, Day 8's baseline already knew the answer. All produced
plausible numbers. Bug 3 raised an exception and cost ten seconds.

The lesson is not "test more" — I have 122 tests. It is that **the tests I write follow the shape of
the code I just wrote**, so they inherit its assumptions. My fixture put `payment` first only
because I was being deliberately awkward that morning. That is not a methodology.

What actually caught these was running the whole path end to end and looking at the output — three
orders, printed, read with my eyes. That found in one minute what the unit tests were structurally
incapable of finding, because the unit tests and the code shared an author and a mental model.

**Lesson.** Types are assumptions, and they are only checked where something raises. At a system
boundary, normalise on the way in rather than trusting agreement — and print the end-to-end output
and read it, before believing a green test suite.

---

## 2026-09-01 · Day 10

### My uplift model lost to "send everyone a WhatsApp"

**What broke.** The P2 gate, twice, in two different ways — and the first time it *passed*.

The gate was set in [lld/uplift.md](../02-architecture/lld/uplift.md) before any code: beat
propensity targeting on RTOs prevented per ₹100. First run:

```
propensity + IVR    1.71 per Rs 100
NetLift uplift      2.42 per Rs 100     +0.71, 17 sigma -- UPLIFT WINS
```

Seventeen sigma. I very nearly wrote it down.

**What I noticed.** Uplift contacted 12,879 orders to propensity's 4,997 on the same budget. That is
not a targeting difference — that is uplift buying cheap WhatsApp messages while the baseline was
locked to ₹8 IVR calls. **I had fixed the baseline's channel and let mine choose.** Day 7's lesson,
which I had written down four days earlier, arriving again in a new costume: when you build your
opponent, you build it weak, and you do not notice because the result looks good.

So I built `propensity_baseline_best_channel` — same risk-based targeting, but it also gets to pick
the channel with the best average uplift-per-rupee, which is available from the same pilot without
any per-order model. Withholding that would have been withholding information, not a fair test.

```
propensity + best channel   5.58 per Rs 100
NetLift uplift              2.42 per Rs 100     -3.16, -67 sigma -- GATE FAILS
```

**Second bug, found because the oracle failed too.** Uplift with *perfect* knowledge of the true
treatment effects also lost — 2.57 against 5.58. That is diagnostic: a perfect model losing means
the fault is not in the model.

It was in the assignment. `best_action_per_order` picked each order's **highest-value** channel,
and only then ranked by value-per-rupee. Those are different things under a budget: an IVR call can
genuinely be an order's best action and still be the wrong purchase, because eight WhatsApp messages
to other orders beat it for the same ₹8. The fix ranks every **(order, channel) pair** by
value-per-rupee — the correct knapsack-with-choice formulation. Oracle went 2.57 → 4.55, ours 2.42 →
3.15.

**And the gate still failed**, at every budget from ₹0.25 to ₹4.00 per order.

**Why.** The biggest source of treatment heterogeneity is the sleeping-dog segment, and
`is_sleeping_dog` is drawn as `Bernoulli(0.08)` **independent of every observable**. It is
unidentifiable by construction — the learner predicts **+0.089** uplift for orders whose true IVR
effect is **−0.162**, because nothing it can see separates them.

That independence is an `ASSUMPTION` I wrote on Day 2 because it was the simplest thing to type, and
it is probably wrong about reality: real behavioural segments leave traces. **I did not change it.**
Retuning a DGP parameter after seeing which way it decides a gate is the exact failure this project
exists to criticise, and it is now the second time in three days I have had to not do it.

**What it actually changed.** Two things.

The honest result is *"the structure is worth ₹44,433 and our model captures none of it"* — better
than either "uplift works" or silence, and it tells a merchant exactly what they would need
(a pilot where the harmful segment is identifiable) before buying anything.

And the diversion produced the most actionable finding in the project, which needs no machine
learning at all: **switching IVR → WhatsApp at the same budget takes propensity targeting from
₹128,425 to ₹355,139.** A 2.8× improvement from choosing a cheaper channel. I only measured it
because I was building a fair opponent, and the opponent turned out to be the best idea on the page.

**Lesson.** Two gates set in advance have now failed and both were honoured. That is the point of
setting them in advance — but the thing I keep getting wrong is not the gate, it is the *baseline*.
Day 7 the bucket bar was tuned badly. Day 8 the baseline already knew the answer. Today the baseline
was denied a choice mine was allowed. Three different mechanisms, one habit: **I build the thing I
want to win first, and the comparison second, and the comparison inherits whatever the first one
happened to need.**

---

## 2026-09-03 · Day 12

### The same order got two different answers

**What broke.** I added `netlift verify` — one command that re-runs every claim for a judge — and
the first step failed: `test_api_and_cli_decide_identically`, which had passed in isolation an hour
earlier.

**What was actually wrong.** `DecisionPath.decide` fell back to `np.random.default_rng()` when given
no generator. So the exploration coin was re-rolled on every call. For an order near the block
threshold, two identical requests could return **ship** and **block**.

The test caught it as a mismatch between the API and a direct call. That framing hid the real
problem, which is worse than a test disagreement: **Razorpay retries webhooks.** A retried delivery
would have re-rolled exploration, produced a second action for one order, and logged a propensity
that described neither. The honest ledger is built on those propensities. And a judge refreshing the
dashboard would have watched a decision change.

**How I got out.** Seeded the per-order generator from `sha256(global_seed:order_id)`. The same order
now always gets the same decision, stable across processes and runs, while exploration still varies
across orders — both asserted, because "make it deterministic" has a trivial wrong solution that
never explores.

**What it actually changed.** This is idempotency, and I had not thought about it once in nine days
of building an integration that receives retried webhooks. Every failure this fortnight has been
silent, and this one was heading for the most expensive kind of silence: it would have corrupted the
propensity log, which is the single input the entire measurement story depends on. Nothing would
have looked wrong. The ledger would have kept producing plausible numbers.

It surfaced only because I wrote a command whose whole purpose is to run everything at once. The
per-module tests each passed; the interaction did not.

**Lesson.** A test named after a *symptom* ("API and CLI agree") can be pointing at a *property*
("decisions are idempotent") that matters far more than the symptom. When a test fails, ask what
property it was accidentally checking.

---

## 2026-09-05 · after the MVP

### I had a claim in my own problem statement that turned out to be wrong

**What broke.** Building the feedback-loop demonstration meant finally testing a claim the problem
statement had made since Day 1 and never demonstrated:

> The model never sees the good orders it wrongly blocked, receives no correction, and **grows
> steadily more confident in blocking them.** The bias compounds with each retraining cycle.

I built eight retraining generations expecting to watch a model eat itself. It did not:

| | Generation 1 | Generation 8 |
|---|---:|---:|
| False-positive rate | 0.6455 | 0.6280 |
| AUC, all orders | 0.5863 | 0.6059 |
| AUC, blocked region | 0.5258 | 0.5436 |

It got **slightly better.** I tried a rolling training window instead of accumulating history, and a
40% block rate for more severe selection. The sign flipped but the magnitudes stayed around ±0.01 —
indistinguishable from noise.

**Why the claim is wrong.** Selection only truncates the feature space to the extent the model can
*separate* it. At AUC ≈ 0.59, "the top 18% by predicted risk" is a noisy slice scattered across
feature space, not a clean region, so the training set never loses coverage of anywhere that
matters. **A weak model cannot hurt itself much, because it cannot select sharply.**

That is a more interesting statement than the one I made — and considerably less reassuring, since
it says the compounding-bias risk *grows with model quality*. It also means I had cited the
selective-labels literature for a mechanism I never checked applied at my model's strength.

**How I got out.** I was about to write this up as a third negative result when I noticed I had been
simulating the wrong loop entirely. My own Day 5 finding says the reported metric is **monotone in
the blocked set** — it has no interior optimum. So the dangerous feedback is not a model quietly
decaying. It is **a human turning a dial against a number that can never tell them to stop.**

I had proved the static half on Day 5 and never connected it to a dynamic process.

Twelve generations, two operators, same model, same data — only the number on their screen differs:

| | Dashboard-guided | Ledger-guided |
|---|---:|---:|
| Block rate | 18% → **78%**, never once reverses | 18% → **2%** |
| Reported savings | **4.3×** | **0.1×** |
| True net, final | **−₹377,723** | **−₹26,450** |

**₹351,273 destroyed**, purely by which number was on the screen. And the row that lands hardest:
the honest operator's *reported* savings fall by **90%** while it ends up **14× better off.**
Following the reported number and following the truth are anti-correlated.

**Two bugs found on the way there**, both of which produced plausible-looking output:

*The operator wasn't hill-climbing.* I set the direction from whether the metric improved, rather
than relative to the move just made. So it ran away in whichever direction it happened to start,
regardless of the metric — which sometimes gave a "dashboard operator" that ratcheted *down*. The
right result for entirely the wrong reason, and it would have been very easy to keep the runs where
it went up.

*The honest operator needs volume.* At 10,000 orders per generation it oscillates around 22% and
never converges, because generation-to-generation sampling noise is larger than the effect it is
chasing. From 20,000 up it settles at 2–3%. I had written a test at 12,000 that was measuring noise
and calling it a finding. The threshold is now a documented result rather than a hidden assumption,
and the tests run above it.

**What it actually changed.** The strongest result in the project is now a *dynamic* one, and the
problem statement carries a dated correction rather than a claim I never earned. It also explains
the market structure better than anything else here: if every vendor's success metric is maximised
by blocking more, every vendor's product drifts toward blocking more. **Nobody has to decide that.**

**Lesson.** Twelve days of failure entries about silent bugs producing plausible numbers, and this
one was a *claim* producing plausible agreement. I wrote it on Day 1, cited a paper for it, repeated
it in the README, and never tested it — because it sounded right and nothing depended on it being
checked. The gates I set caught the things I *built*. Nothing was watching the things I merely
*said*.

---

## 2026-09-05 · the UI rebuild

### I made the content depend on the animation, four different ways

**What broke.** Rebuilding the interface around Razorpay's visual language, I reached for the
standard scroll-reveal pattern: start at `opacity: 0`, animate to 1 when the element enters the
viewport. Every section, every card, every list row.

Then I checked it in a browser pane that was not compositing frames, and **the entire page rendered
white.** The text was in the DOM, correct, selectable by the DOM API — and invisible.

**What was actually wrong**, in four escalating layers, each of which I "fixed" before finding the
next:

1. **JS-driven reveals.** `whileInView` sets `opacity: 0` and drives it to 1 on
   `requestAnimationFrame`. No frames, no animation, permanent `opacity: 0`.
2. **CSS transitions.** I switched to a class flip with a `transition`. Transitions *interpolate*,
   and interpolation is also frame-driven. `getComputedStyle` returned 0 the whole time.
3. **`AnimatePresence mode="wait"`.** Navigation to the dashboard silently did nothing: the URL
   changed, the route state changed, and the new page never mounted — because the outgoing page's
   *exit animation* had to finish first, and it never got a frame. **A route change gated on an
   animation.**
4. **CSS keyframes with `animation-fill-mode: backwards`.** The fill mode holds the from-state
   until the animation starts. If it never starts, the from-state — `opacity: 0` — is forever.

And a fifth, quieter one: `Counter` animated a number up from zero. With no frames it displayed
**`0`** — not missing, not blank. A *wrong number*, rendered confidently, in a project whose entire
thesis is about numbers that are confidently wrong.

**How I got out.** One rule, applied everywhere: **animation may only ever enhance; it must never
be what makes content visible or navigation happen.** Concretely —

- `Reveal` sets the final style from JS with a failsafe timer, and **drops the transition entirely**
  when the failsafe fires. Interpolating from the fallback would land back in the failure case.
- Keyframes animate **transform only, never opacity**. Worst case the element sits where it belongs,
  fully visible.
- Routing and tab switching have no exit animations at all.
- `Counter` writes the true value after a failsafe regardless of whether it ever counted.

Verified: **zero elements at `opacity: 0`** anywhere in the app, on either route, across all five
dashboard screens.

**What it actually changed.** Chasing this replaced both animation dependencies with ~120 lines of
CSS and one small component, and the bundle went from **765 kB to 234 kB** (226 → 73 gzipped). The
charts went with it — Recharts renders nothing until a `ResizeObserver` reports a non-zero width, so
it had the same defect in a different costume. A hand-rolled `viewBox` chart needs no measurement,
draws at any container size, and matches the hero.

**Lesson.** I spent twelve days making sure no *number* could be confidently wrong, then built an
interface where the *content* could be confidently absent — and the failure mode was identical:
silent, plausible-looking, no error. A blank panel and a dashboard reporting ₹2.9M of imaginary
savings are the same bug wearing different clothes. It took a broken rendering environment to
surface it; on my own machine every version of this looked perfect.

## 2026-08-25 · auditing the two failed gates

Two pillars had failed their pre-registered gates and been honoured. That was the project's proudest
fact, so I had never once asked the obvious question: **did they fail for the right reason?** A gate
can fail because of a bug as easily as because of a null result, and a bug that produces the
*expected* answer is the one nobody goes looking for.

### The statistic that decided four gates was the wrong statistic

**What broke.** Every gate compares two arms across `n` independent worlds. Both comparison modules
did this:

```python
sd = float(np.std(diff))
sigma = float(np.mean(diff) / sd) if sd > 0 else float("inf")
```

then thresholded at `> 2.0` and printed the result to the reader as "4.2 sigma", "−11.3 sigma".

**What I thought was wrong.** Nothing, for twelve days. I was auditing the *uplift assignment logic*
— looking for a repeat of the Day-10 bug where the baseline was locked to one channel — and read
past the sigma line twice before the `np.std` registered.

**What was actually wrong.** Three compounding errors:

1. `np.std` defaults to `ddof=0`. Population sd, not sample sd — *inflates* the number.
2. It never divides by `sqrt(n)`. That makes it an effect size (Cohen's *d*), not evidence about
   the mean — *deflates* it.
3. `> 2.0` was being read as "5% significance". Net of (1) and (2) the printed number is exactly
   `t / sqrt(n−1)`, so at n=5 that threshold buys **p = 0.116**. The correct critical value at
   df=4 is **2.776**.

And a fourth I only saw while rewriting it: `sd == 0` returned `float("inf")`, which passes any
threshold. Degenerate input — a collapsed arm, accidentally shared seeds — would have **passed**
the gate instead of raising.

**How I found it.** By deciding that "the gates failed" was a claim like any other and auditing the
code behind it. Then I did the arithmetic on paper before touching anything, and confirmed
numerically that `t = old_sigma × sqrt(n−1)` exactly. That relationship is now a test, so the claim
in ADR-0009 is checkable rather than asserted.

**The result.** Every verdict held. F3 still wins at a 10% margin (t(4)=8.47, p=0.0011) and is still
a tie at 30% (p=0.078). Uplift still fails, harder than reported (t(4)=−22.36). **Nothing changed
except that the numbers now mean what they say.**

**Lesson.** I audited the estimators for months and never audited the thing that decided whether the
estimators had won. The measuring instrument had a measuring instrument, and I had checked one of
them. It is also the second time in this project that a *plausible* number went unexamined for days
while an *implausible* one got caught in minutes — the Day-7 negative baseline was found instantly
because it was impossible; "−11.3 sigma" survived because it looked like exactly what I expected.

### A decision I recorded in an ADR was never implemented in code

**What broke.** ADR-0007's Decision 1 reads: *"Address features are removed from the risk model's
feature set. The gate was set in advance and it failed."* I wrote that, published it, quoted it in
the pitch, and cited it as evidence of method.

`models/risk.py` says `FEATURES = OBSERVED_COLUMNS`. `OBSERVED_COLUMNS` contains
`address_defect_count` and six `address_has_*` flags. **All seven were still in the live model.**

**Why that is worse than an unimplemented decision.** Those six flags are the simulator's
ground-truth defect labels. ADR-0007's own table labels them *"(unavailable in reality)"* — I marked
them as oracle features in the very document whose decision I failed to carry out. So the shipped
risk model was training on features no merchant can observe, and every number downstream of it
inherits that.

**How I found it.** Reading `OBSERVED_COLUMNS` to write an unrelated agent brief, and noticing the
address columns were in a tuple I knew the ADR had removed them from. Then one line to confirm:

```python
[c for c in FEATURES if c.startswith("address")]  # -> seven columns
```

**Lesson.** An ADR records a decision; it does not enforce one. I had built a documentation
discipline good enough that I trusted the documents *instead of* the code — which is precisely the
failure the documents exist to prevent. The fix is not more prose. It is a test that asserts the
decision, so the next unimplemented ADR fails the suite instead of shipping.

### The gate I was proudest of had no code behind it

**What broke.** ADR-0007's headline table — four feature sets, four held-out AUCs, and
"+₹508 ± 1,931 (0.3 sigma)" of decision value — was printed by `uv run netlift address` as
**hardcoded string literals**. No function computed any of it. `artifacts.py` named that same
command as the one that reproduces the gate, so the reproducibility chain ended in a string I had
typed on Day 8.

**What I thought was wrong.** Nothing. I was writing a brief for someone else to extend the address
work, and went to find the function that produced the table so I could describe it. There wasn't
one. `grep 0.5839` returned three documentation files and one `t2.add_row(...)`.

**What was actually wrong.** Two things, and the second is worse than the first:

1. The gate was **unfalsifiable as shipped**. A judge running the command sees a table that looks
   computed and isn't.
2. Writing `eval/address_gate.py` to compute it properly, the numbers **did not reproduce**. AUC
   levels all ~0.006 low; the oracle gain double the published figure; and the decision value
   +₹6,522 (sd 8,334) against a published +₹508 ± 1,931 — 13× the mean, 4× the spread. The
   *verdict* survived, which is the only reason this is a correction and not a retraction.

Worse still, ADR-0007's claim that "neither is distinguishable from zero" turned out to be half
wrong: under a proper paired test the defect-count arm **is** distinguishable, p = 0.0026 on AUC and
p = 0.033 on rupees. I had asserted a null I never tested.

**Lesson.** I built a documentation discipline good enough that I started trusting the documents
*instead of* the code — which is exactly the failure the documents exist to prevent. The rule I
should have had from Day 1, and now do: **a figure in an ADR names the function that computes it, or
it does not go in the ADR.** Prose is not a measurement.

There is a nastier version of this I got lucky on. Had the recomputed numbers come out *better* than
published, I would very likely have shrugged and moved on. They came out different in a direction
that cost me — which is the only reason I looked hard enough to find that the null claim was wrong
too. A discrepancy that flatters you is not scrutinised; that asymmetry is the bug in me, not in the
code.

### The test that enforced the decision could not fail

**What broke.** ADR-0007's outcome was supposedly protected structurally. `docs/.../lld/llm.md` and
`docs/03-build/decisions-log.md` both cite the mechanism by name:

> enforced by `test_address_features_are_not_in_the_risk_model`

That test existed. It passed. It had passed on every run for twelve days, while all seven oracle
address columns sat in `models.risk.FEATURES`.

**What was actually wrong.** The test asserted:

```python
assert not (set(ADDRESS_FEATURES) & set(FEATURES))
```

`ADDRESS_FEATURES` is the **scorer's** derived feature list — `addr_deliverability`,
`addr_defect_count`, `addr_symbol_ratio`, and so on. The columns ADR-0007 actually removed are the
**simulator's** ground-truth flags — `address_defect_count`, `address_has_gibberish`, and five more.

`addr_*` and `address_*`. Two prefixes, one character apart, and the two sets are disjoint **by
construction**: the `addr_*` names are produced by the scorer at runtime and are not in
`OBSERVED_COLUMNS`, so they could never have appeared in `FEATURES` in the first place. The
assertion compared a set against a set it could not intersect. It was incapable of failing.

**How I found it.** Not by running anything. I was updating `llm.md` and read the sentence claiming
the outcome was enforced by a test, and — having just been burned by an ADR whose decision was never
implemented — went to read the test instead of believing the sentence. One line in.

**How I got out.** The test now asserts the oracle columns are absent, asserts *no* `address*`
column is present at all, and is paired with an explicit **non-vacuity** test proving the excluded
columns genuinely exist and are genuinely available to the model — so the guard is excluding
something real.

**Lesson.** This is the third defect in one day from the same family: a claim was recorded, cited,
and believed, while the thing it described was not true. The ADR that wasn't implemented, the gate
that was a string literal, and now the test that couldn't fail. The common cause is that I checked
whether the *artifact existed* — an ADR, a printed table, a named test — and never whether it
**did what its name said**.

A green test is evidence of nothing until you have seen it go red. I now think the honest minimum
for any test asserting an absence is a companion test proving the thing being excluded is really
there — otherwise "no X in Y" passes most loudly when you are looking in the wrong place entirely.

### The reversal condition I wrote could not be triggered — and when I made it triggerable, it said I was wrong

**What broke.** Nothing, in the sense of an error. ADR-0008 ended with a reversal condition:

> Fit the T-learner where sleeping dogs are partially observable. If uplift then beats propensity +
> best channel on held-out data, supersede this ADR. **Nothing in the current simulated world can
> trigger that.**

I wrote that sentence as a mark of rigour. It is the opposite. A falsification condition that
nothing can satisfy is not a condition — it is a decoration that *looks* like accountability while
costing nothing. I had done the same thing three times in one project without noticing: an ADR whose
decision was never implemented, a gate whose numbers were never computed, a test that could never
fail, and now a reversal condition that could never fire.

**How I got out.** Added an opt-in coupling λ to the DGP — default 0, verified bit-identical to the
shipped world by hashing both frames — and swept it, so the condition could actually run.

**What it said.** Tripling identifiability (uplift↔truth correlation 0.074 → 0.227) closed **21.5%**
of the gap and never crossed zero. p < 0.0001 at every λ. The condition, run as written, does not
trigger.

Then the mechanism column gave the real answer. Dog-avoidance *does* improve with λ — 0.0798 →
0.0624 — so the model was learning exactly what ADR-0008 said it could not. What never moved was
cost per contact: **₹1.43 against the baseline's ₹1.00, flat across the entire sweep.**

The oracle is the control that closes it. Same algorithm, same budget, same worlds, differing only
in prediction quality:

| Arm | uplift↔truth corr | ₹/contact |
|---|---:|---:|
| Baseline (blanket WhatsApp) | — | 1.000 |
| NetLift | 0.074 | **1.436** |
| Oracle | 1.000 | 1.088 |

Perfect predictions buy contacts at nearly the cheap-channel price; noisy ones pay 32% more under
the identical ranking rule. It is selection on noise — expensive channels carry larger value
magnitudes, so estimation error inflates their predicted value-per-rupee more, and a greedy
ratio-maximiser preferentially buys the pairs whose ratios were most overstated.

**So ADR-0008's verdict was right and its explanation was wrong.** "Unidentifiable by construction"
is a true statement about the DGP and an incomplete account of the failure. The binding constraint
is that a ₹1 channel already covers every order, so blanket contact is a brutally strong baseline
and targeting must beat it without paying more per contact.

**Lesson.** I had been grading myself on whether I *stated* a falsification condition, not on
whether it could ever come back and contradict me. The four defects in this day's audit are one
defect: **I checked that the artifact of rigour existed, never that it had teeth.** The test for a
reversal condition is not "is it written down" but "can I run it today, and would I be embarrassed
if I did?" I ran this one and it corrected me — which is the only evidence that any of the others
were worth writing.

### I committed a test I had never run

**What broke.** The default test run excludes anything marked `slow` (`addopts = "-q -m 'not
slow'"`). I ran the full fast suite — 283 green — and committed. Then I ran `-m slow` and got
`..F`: `test_measure_lambda_end_to_end` had never executed, and it failed immediately.

**What was actually wrong.** The test called `measure_lambda(..., n_live=3000)`. `measure_world`
splits the live frame 50/50 into train and test, and the pilot half is spread over five arms, so
n_live=3,000 leaves ~300 observations per arm against `MIN_ARM_OBSERVATIONS = 500`. The T-learner
raised `NotRandomised` and refused to fit.

**The code was right.** That guard is doing exactly what it should: a T-learner fitted on 300
observations per arm returns noise, and every number downstream — the gate, the boundary, the
correlation — would have looked completely plausible. It is the difference between a wrong answer
and no answer, which is the distinction this entire project is about.

**Then my fix was wrong too, and its own non-vacuity check caught it.** I added a test pinning that
guard, asserting the fixture was too thin to fit — and asserted the thinness first, as the
convention adopted earlier that day requires. It failed: at n_live=3,000 the *raw* pilot log holds
602 control rows, comfortably above the minimum. The thinness only appears after `measure_world`
halves the frame, which I had reasoned past. Measured properly, the threshold sits between 2,000
(381 rows) and 3,000 (602 rows), so the fixture moved to 2,000.

**Lesson.** Two in one failure. First: **a test excluded from the default run is a test you have not
run**, and I committed one on the strength of a green suite that never touched it. The slow marker
was for runtime, but the effect was the same as the vacuous test found earlier — a check that looks
like coverage and never executes. It is now named in the runbook, because `-m slow` also contains
the only assertion of F3's actual verdict.

Second, and more useful: **the non-vacuity convention paid for itself within hours of being
adopted.** I wrote a guard test on a premise that was simply false, and the assertion I had added
purely as a matter of discipline is what told me. Had I written the obvious version — just
`pytest.raises(NotRandomised)` — it would have failed and I would have concluded the guard was
broken, when the fixture was wrong.
