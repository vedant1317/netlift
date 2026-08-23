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
