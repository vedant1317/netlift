# Decisions log

Dated running log of small calls that shape the build but don't warrant a full ADR. Append only.
Real forks in the road go in [`../02-architecture/adr/`](../02-architecture/adr/) instead.

---

## 2026-08-23 — Day 1

- **Repo location:** `~/Developer/netlift`. No existing projects directory on this machine; created
  `Developer/` as the convention.
- **Name: NetLift.** It names the differentiator — net incremental lift in rupees is the thing
  nobody else measures. Alternates considered: `Contrafact` (too academic), `Sahi` (unclear in
  English-language judging). Locked; not revisiting.
- **`uv` over pip/poetry.** Already installed; system Python is 3.9 and the project needs 3.12.
  `uv sync` from a clean clone is the reproducibility story.
- **scikit-learn `HistGradientBoosting` rather than LightGBM/XGBoost.** Avoids a compiled `libomp`
  dependency on Apple Silicon, which is a classic clean-clone failure. Performance difference is
  irrelevant at this data scale, and the clean-clone test on 4 Sep matters more.
- **SQLite, not Postgres.** Single-user demo; Postgres would add a service to the setup instructions
  and buy nothing.
- **ADRs numbered by creation order, not by plan order.** The build plan pre-named some ADRs with
  numbers; ignoring those in favour of sequential numbering as decisions are actually made. Updated
  the forward reference in `gap-analysis.md` accordingly.
- **Corrected a factual error inherited from earlier research:** Razorpay acquired Thirdwatch in
  **August 2019**, not 2020. Verified against Razorpay's own announcement. Worth catching — an
  incorrect date about the judges' own company is a cheap way to lose credibility.
- **Labelled every un-sourced number in `priors.yaml` as `ASSUMPTION`.** The pitch claims the
  simulator is grounded in real data; that claim is only defensible if the un-grounded parts are
  visibly marked. Roughly half the file is assumption, and saying so is the point.
- **Deferred the Kaggle dataset download.** It needs an account, and Day 2 consumes `priors.yaml`
  (published base rates from named sources), not the raw file. Moved to the human-blocked list
  rather than blocking the schedule.
- **Contact-cost numbers demoted to a sensitivity range.** The ₹5–10 figure could not be verified
  against a primary source, so the uplift analysis will report a curve over contact cost instead of
  a single number. Weaker headline, stronger argument.

---

## 2026-08-24 — Day 2

- **City effects are deterministic quantiles, not random draws.** Forced by a bug (see
  [failures.md](failures.md#2026-08-24--day-2)). With ~30 cities, a random draw is a 30-sample
  estimate of the geographic distribution and calibration fitted to it doesn't transfer.
- **Wrote an inverse normal CDF by hand rather than adding scipy.** Winitzki approximation plus two
  Newton steps on `math.erf`, accurate to ~1e-12 in the range used. scipy is already a dependency
  via scikit-learn, so this was arguably unnecessary — but the function is 10 lines, has no import
  cost, and keeps `sim/` dependency-light. Reversible if it ever becomes awkward.
- **Sleeping dogs get no persuasion benefit at all**, and the harm scales with how intrusive the
  channel is (IVR > SMS > WhatsApp). The first implementation gave them the persuasion term *and* a
  penalty, which cancelled to roughly zero effect and made the segment invisible. The textbook
  definition is cleaner and gives P2 something real to find.
- **Prepaid conversion lowered from 57% to ~30%** by dropping `kappa0` to −2.35. 57% conversion on a
  discount nudge is not plausible for Indian COD, and an implausible number in the demo invites the
  judge to distrust the plausible ones.
- **Contact effectiveness is ordered to match contact cost** (IVR most effective and most expensive).
  If the cheapest channel were also the best, budget allocation would be trivial and P2 pointless.
- **Calibration is cached against a fingerprint of every input**, so editing `priors.yaml` or any
  structural coefficient invalidates it automatically. A stale calibration would silently break the
  grounding claim, which is exactly the class of error that must not be possible to make quietly.
- **Category has a real structural effect** (apparel +0.30 logit for sizing refusals, electronics
  −0.25), rather than being an inert label. A feature with no signal teaches the model nothing and
  makes the demo's feature-importance chart a lie.
- **Tier correlates with the latent city effect but is not identical to it** (`tier_noise = 0.85`).
  A perfect proxy would hand the model the answer; no correlation at all would be unrealistic.

---

## 2026-08-25 — Day 3

- **The headline is the metric's invariance, not its sign.** True net value changes sign across a
  plausible margin range; the dashboard figure does not move. This replaced a stronger-sounding but
  indefensible claim — see [failures.md](failures.md#2026-08-25--day-3).
- **Implemented two readings of the dashboard metric, not one.** `naive_blocked_count` is the
  literal reading; `naive_risk_weighted` is what a competent vendor would actually ship. Beating
  only the dumb version would be a strawman, and the charitable version is biased for the same
  structural reason — no term for forgone margin.
- **The incumbent's initial model is trained on fully observed history.** Before COD Intelligence
  existed, everything shipped. This matters for fairness: the incumbent is not born corrupted by
  selective labels, the bias enters on *retraining*. Modelling it otherwise would be rigging.
- **The exploration arm only randomises block → ship.** Orders the policy already ships need no
  exploration (outcome observed), and `V(block) = 0` is known analytically. The estimation problem
  is one unknown on one subset, which is why `DecisionLog` is as thin as it is.
- **`V(block) = 0` exactly, not approximately.** No goodwill penalty, no customer-lifetime effect.
  Both are real and both are unmeasurable here; assuming zero is the conservative choice *against*
  our own argument, since it makes blocking look better than it probably is.
- **`false_positive_floor` uses the true `p(RTO)` as an oracle policy.** Shows the floor is a
  property of the population, not of the model. This became the day's strongest finding.
- **`LOG_COLUMNS` is an allowlist, not a denylist.** A new simulator column cannot accidentally
  reach the estimators; it has to be added deliberately.
- **Kept `margin_sensitivity` in `ledger.py` rather than a new module.** It is an oracle analysis
  and belongs behind the same boundary. Revisit if `ledger.py` grows past ~200 lines.

---

## 2026-08-26 — Day 4

- **Did not implement Lakkaraju's contraction technique**, despite the build plan naming it.
  Contraction substitutes for randomisation when none is available: it needs multiple
  decision-makers, quasi-random case assignment, and leniency variation. A merchant running one COD
  policy has none of the three — and this project *built* the randomisation contraction exists to
  replace. Implementing it anyway would have been name-dropping. Reasoned out in
  [estimators.md §5](../01-methodology/estimators.md).
- **Implemented the direct method specifically so the demo can show it failing.** DM is what a
  competent engineer reaches for first, and it is wrong in the most dangerous way — confidently.
  A comparison against only good estimators would not teach anyone anything.
- **The outcome model inside DR is fitted on shipped orders only, deliberately.** That is exactly
  the selectively-labelled sample the project criticises. DR must be shown working *despite* a
  biased outcome model, because a biased outcome model is what any real deployment would have.
- **Extended the decision log with observed order features.** Production logs what it decided on,
  and DR needs them. `LOG_COLUMNS` remains an allowlist (`LOG_CORE_COLUMNS + OBSERVED_COLUMNS`), so
  a new simulator column still cannot reach an estimator without a deliberate edit.
- **`risk_score` is excluded from `OUTCOME_MODEL_FEATURES`.** It is a decision artefact, not an
  order attribute; including it would tie the estimator to one deployed policy.
- **Leakage is checked at the source level, not behaviourally.** A leak that only fires on some code
  path would pass a behavioural test and still invalidate every number. The test greps
  `estimators.py` for latent column names and forbidden imports.
- **Created `netlift/features.py` at the top level** rather than under `models/`. Both `eval/` and
  the product path need a design matrix, and `eval/` must not depend on `models/` — the estimators
  are meant to be independent of whichever risk model is deployed.
- **Bootstrap intervals rather than analytic standard errors.** IPS weights make the sampling
  distribution visibly non-normal at small ε; a symmetric interval would misrepresent it.
- **Report effective sample size beside every estimate.** It is the number that distinguishes
  evidence from arithmetic, and `is_trustworthy` flags anything under 30 explored orders.

---

## 2026-08-27 — Day 5

- **Central claim reframed from "overstates" to "has no interior optimum".** A metric that
  overstates by a constant is still usable for ranking policies; one that is monotone in the blocked
  set is not. The new claim follows from the metric's definition, so it is parameter-free — it
  survives any argument about our `ASSUMPTION`-tagged priors. See
  [failures.md](failures.md#2026-08-27--day-5).
- **The demo runs at a 10% margin, not 30%.** The proposition is *most* damaging in a regime where
  blocking genuinely earns money — showing it where the policy is already losing would look like
  stacking the deck. Choosing the setting that flatters the opponent is the stronger move.
- **`block_rate_sweep` lives in `ledger.py`** alongside `margin_sensitivity` and
  `false_positive_floor`. All three are oracle analyses and belong behind the same boundary.
  `ledger.py` is now ~230 lines; split if it passes 300.
- **Wrote the falsification section by actually running the falsification.** F1 was a genuine
  attempt to find a regime where the criticism fails. It found the monotonicity result instead.
  Front-load this next time rather than treating it as a write-up step.
- **F3 recorded as explicitly untested** rather than quietly deferred. A well-tuned 11% block rate
  earns money, so Day 7's bar is a *well-tuned* incumbent, not a badly-tuned one. If EV decisioning
  can't beat that, the pitch has to say so.
- **README now leads with the finding table**, not with the architecture. A judge opening the repo
  should hit the argument in the first screen.
- **Manual line breaks in the `bias-demo` output** rather than letting rich wrap. Rich wraps to
  terminal width, which broke sentences mid-phrase in the recording. Cosmetic, but the demo is
  going in a video.

---

## 2026-08-28 — Day 6

- **The deployed score is not recalibrated** ([ADR-0005](../02-architecture/adr/0005-do-not-recalibrate-report-the-decision-band.md),
  superseding ADR-0004 the same day). Every recalibration method reduces bias on blocked orders and
  increases decision regret. Wrote it up as a supersession rather than editing ADR-0004, because the
  record of what I believed at 11am is the point of keeping ADRs.
- **Added `ece_decision_band`** — calibration error restricted to orders near their *own* break-even.
  Break-even is per-order (it depends on margin and RTO cost), so this is not a global band. It is
  the metric that predicts decision quality, and no vendor reports it.
- **`CalibrationReport` deliberately has no scalar `ece` field**, with a test asserting it. A single
  quotable number would hide a 0.104 blocked-region failure behind a 0.018 population figure.
- **`fit_and_evaluate` makes the train/test split non-optional.** Isotonic is exactly calibrated on
  its own weighted training sample, so reporting ECE there returns ~0.0000 and means nothing. I hit
  that trap first try; the API now prevents it.
- **`Calibrator` retained but off by default**, rather than deleted. It is the evidence for
  ADR-0005 and the mechanism for its reversal condition (thin-margin merchants).
- **`HistGradientBoostingClassifier` over LightGBM/XGBoost** for the same reason as Day 1: no
  compiled libomp dependency, and the clean-clone test on 4 Sep matters more than a marginal AUC.
- **Deferred `data-model.md` to Day 11.** There is no persistence layer and there should not be one
  yet — everything is in-memory pandas. Writing a schema doc for a database that does not exist
  would be fiction. Recorded in the stub rather than silently skipped.
- **Opened [Q9](../05-future/open-questions.md)** rather than claiming ADR-0005 generalises: the
  result was measured with break-even at p≈0.30. Thin-margin merchants have break-even in the tail,
  where calibration is expected to win.

---

## 2026-08-29 — Day 7

- **F3's comparison design was written into [economics.md](../01-methodology/economics.md) before
  measuring** — five arms including the null, the bucket bar tuned with the same information NetLift
  gets, exploration charged to NetLift, five worlds with a standard deviation. Day 6's lesson
  applied deliberately.
- **The bucket bar is tuned on a held-out validation split, with `NEVER_BLOCK` in the search
  space.** Both were added after the bar came out spuriously negative
  ([failures.md](failures.md#2026-08-29--day-7)). A baseline that scores worse than doing nothing is
  a bug, never a finding.
- **Reported F3 as "wins at thin margins, ties at 30%"** rather than quoting the 4.2σ headline
  alone. The honest version is the narrower one, and it gives the product a target customer.
- **The mechanism goes in the pitch ahead of the win**: break-even varies 2.6× more than risk does,
  so a risk threshold measures along nearly the wrong axis. That explains *why* rather than just
  *that*, and it does not depend on our model being any good.
- **ε = 10%** ([ADR-0006](../02-architecture/adr/0006-exploration-rate.md)), costing 10.4–18.9% of
  the gain depending on margin. Displayed to the merchant as a line item, never hidden.
- **`OracleEVPolicy` is in the comparison as an upper bound**, to separate "is the decision rule
  right" from "is the model good enough". Answer: rule right, model captures 58% of it.
- **Added a `slow` pytest marker** rather than weakening the margin-comparison assertion until it
  passed at small n. The claim is about adequately-sampled tuning, so it runs at the scale it was
  measured at.
- **All decision policies implement the simulator's `action_probabilities` contract**, so they flow
  through the same `log_decisions` seam. The evaluation harness cannot tell which code path produced
  a log, which is what makes the comparison trustworthy.

---

## 2026-08-30 — Day 8

- **Honoured the ADR-0002 gate and dropped address features from the risk model**
  ([ADR-0007](../02-architecture/adr/0007-drop-address-features-from-the-model.md)). +0.0016 AUC,
  +₹508 ± 1,931 decision value. A one-line regex counting defects beat the full scorer.
- **Enforced the drop with a test** (`test_address_features_are_not_in_the_risk_model`) rather than
  a comment. Adding the features back now requires superseding an ADR, not editing a tuple.
- **Rebuilt the comparison baseline.** The first run measured against a model that already had
  `address_defect_count` and six `address_has_*` flags — features no merchant has, and precisely
  what the scorer exists to produce. See [failures.md](failures.md#2026-08-30--day-8).
- **Did not retune the 0.85 defect penalty** to rescue the feature, and recorded that the temptation
  was real. Reported the sensitivity as a condition ("pays for itself at r ≳ 0.10") instead.
- **Locality, city and PIN are now paired.** Drawing them independently made every address
  internally inconsistent and destroyed the `pin_locality_mismatch` label entirely.
- **`address_text` is logged but is not in `OBSERVED_COLUMNS`.** Free text cannot go through
  `design_matrix`; the scorer converts it to numeric features instead.
- **The deterministic fallback is a real scorer**, asserted by a test that it returns more than 8
  distinct values and correlates < −0.7 with defect count. A stub returning 0.5 would have passed a
  weaker test and failed the live demo.
- **`PROMPT_VERSION` is part of the cache key.** A stale cache after a prompt edit is a silent
  correctness bug and the kind nobody notices.
- **Used `client.messages.parse(output_format=…)`** for structured output, per the documented SDK
  surface, with `cache_control` on the system prompt since it is identical for every address.

---

## 2026-08-31 — Day 9

- **Live Razorpay keys are refused at construction**, with no override flag. This code creates
  orders and payment links; a config mistake would create real ones. The prefix check is one line
  and the failure mode it prevents is not recoverable.
- **Fixtures put the `payment` entity before `order` deliberately.** Only the order carries
  `receipt`, so this ordering breaks a naive "take the first entity" reader — which is exactly what
  I had written. A fixture in the natural order would have passed every test and shipped the bug.
- **Order ids are normalised to `str` at the boundary**, once, rather than at call sites. They are
  `np.int64` internally and text in Razorpay's `receipt`; the mismatch produced no decision and no
  error ([failures.md](failures.md#2026-08-31--day-9)).
- **Amount conversion happens only at the adapter boundary.** Rupees inside, paise outside, rounded
  half-up once. Converting in more than one place is how amounts drift.
- **The adapter decides nothing.** It normalises payloads and hands them to `decide/`. Business
  logic on an integration boundary is how integrations become unreplaceable.
- **`pipeline.py` is a new top-level module**, not part of `adapters/` or `decide/`. It assembles
  the product from both plus `models/`, and both of those must stay ignorant of it.
- **`handle_webhook` takes an optional rng** so the demo is reproducible. The pitch video needs the
  same three orders every run.
- **Wrote `test_reserialising_the_body_breaks_the_signature` for a bug I did not hit.** It is the
  most common way this integration fails in production, and the test documents the constraint for
  whoever touches the verification path next.

---

## 2026-09-01 — Day 10

- **P2 failed its gate and is not deployed**
  ([ADR-0008](../02-architecture/adr/0008-uplift-fails-its-gate.md)). Second pre-registered gate to
  fail in three days, second one honoured.
- **Built `propensity_baseline_best_channel` after the first run flattered me.** The original
  baseline was locked to IVR while uplift could choose any channel, so a 17σ "win" was mostly
  channel arbitrage ([failures.md](failures.md#2026-09-01--day-10)).
- **Assignment ranks (order, channel) pairs, not each order's best channel.** Choosing per order
  first and ranking afterwards spends the budget on expensive channels. Caught because the *oracle*
  also lost, which localised the fault away from the model.
- **Did not change `is_sleeping_dog` to be observable**, despite it being the direct cause of the
  failure and probably unrealistic. Retuning a DGP parameter after seeing which way it decides a
  gate is the failure this project criticises.
- **Kept the channel-selection finding as a first-class result.** ₹128,425 → ₹355,139 from switching
  IVR to WhatsApp, no model involved. It is the most actionable output of the whole project.
- **`TLearner.fit` raises on a non-randomised log** rather than returning a confounded effect.
  Uplift needs randomisation for structurally the same reason the ledger does.
- **The prepaid offer's cost is the discount, not a contact fee.** Modelling it as a flat ₹8 would
  have made it look free on high-value orders, which is exactly backwards.
- **Reported both metrics.** RTOs per ₹100 is the pre-registered gate but rewards underspending;
  net rupees is the honest secondary. Uplift lost on both, so the distinction did not rescue
  anything — but it would have mattered and is worth stating.

---

## 2026-09-02 — Day 11

- **No database** ([data-model.md](../02-architecture/data-model.md)), resolving a Day 6 deferral.
  Everything regenerates from a seed; a database adds a service and a second source of truth.
- **Dashboard numbers are precomputed, not live.** Computing them per request would be slow and
  non-deterministic across reloads — a judge refreshing the page would watch the numbers move,
  which for a demo about honest measurement would be an unfortunate irony.
- **A missing artifact returns 503 with the build command**, never a number computed a second way.
- **The Gates screen exists to show the two failures.** Burying them would undercut the rest.
- **Error boundary renders the stack**, because a blank panel is the worst failure mode for a
  dashboard about honest measurement.

## 2026-09-03 — Day 12

- **Decisions are idempotent per order**, seeded from `sha256(seed:order_id)`. Razorpay retries
  webhooks; re-rolling exploration would log a propensity describing neither action
  ([failures.md](failures.md#2026-09-03--day-12)).
- **Cut P3 (root-cause attribution) as planned.** It needs a logistics feed that does not exist, and
  a third half-built pillar adds noise rather than evidence after two honest negatives.
- **Added `netlift verify`** — one command that re-derives every claim rather than reading any from
  a file. This is the command to hand a judge, and it is what surfaced the idempotency bug.
- **Dropping the AUC comparison** between our model (0.588, shipped-only) and the incumbent replica
  (0.608, full population) from the pitch. Different evaluation sets; reconciling it late is worse
  than not claiming it.
- **Build frozen after Day 12.** Days 13–14 are writeup and submission, deliberately, so the last
  48 hours are not spent debugging.

---

## 2026-09-05 — the UI rebuild

- **Sampled Razorpay's real palette and type from their computed styles** rather than guessing at
  "fintech blue". The load-bearing detail is that their headings are weight 500 with tight tracking,
  not bold — getting that wrong is what makes a lookalike read as not-quite-right.
- **Dropped both `motion` and `recharts`.** Not for size alone: each had the same defect, which is
  that content depended on frames arriving. Bundle went 765 kB → 234 kB as a side effect.
- **One rule now shapes every component: animation may only enhance.** It must never be what makes
  content visible or navigation happen. Four separate violations found and fixed
  ([failures.md](failures.md#2026-09-05--the-ui-rebuild)).
- **Keyframes animate transform only, never opacity.** An animation applies its from-state the
  instant it starts; transform-only degrades to "visible, in the right place".
- **No exit animations on routes or tabs.** `AnimatePresence mode="wait"` left navigation dead when
  the exit animation never got a frame.
- **Hand-rolled `LineChart` on a viewBox.** Needs no measurement, renders at any container width
  including zero, and matches the hero chart's style.
- **The landing page leads with the feedback loop**, not the architecture. It is the most visceral
  thing in the project and the only one that lands in three seconds.
- **The footer states plainly that this is not a Razorpay product.** Borrowing a visual language to
  fit an ecosystem is fine; implying endorsement is not.

---

## 2026-09-05 — dashboard rebuild (second pass)

- **Loaded the `dataviz` and `react-frontend` skills before writing any of it**, rather than
  designing by taste. Both changed the outcome materially.
- **The block-rate sweep is now two stacked plots sharing an x-axis**, not two series on one. The
  reported and true figures differ by ~15×, so a shared scale flattened the truth line into a
  straight edge — the exact misreading this project exists to criticise, reproduced in our own chart.
- **Series colours are validated by script, not chosen.** The first attempt used the brand amber
  `#B26A00` as a series colour, which is a *status* colour used for a series, and it failed the
  dark-surface lightness band. Final pairs pass in both modes.
- **shadcn/ui for the component layer**, copied in over Radix primitives. They carry the
  accessibility semantics; the tokens stay NetLift's.
- **`useApi` renders four states and aborts in-flight requests.** The old fetches had neither, so
  switching tabs quickly could paint the previous screen's numbers under the current heading.
- **Metrics have no cards, borders or icons.** On a dense dashboard a box around every figure is
  noise; whitespace and the type scale already group them.
- **The hero shows the product's own output** — two orders at similar risk with opposite verdicts —
  rather than an abstract illustration. It is the argument, and it reads in two seconds.
- **Fixed the off-centre layout.** The sidebar previously sat inside a `max-w-7xl` wrapper, pushing
  content left of true centre. Now a full-bleed shell with a fixed rail and the content column
  centred in the remaining space.

## 2026-08-25 — auditing the two failed gates

Context: the project's most-quoted evidence of method is "two pre-registered gates failed and I
honoured them." I had never audited *whether they failed for the right reason*. A gate can fail
because of a bug as easily as because of a null result — and a bug producing the expected answer is
the one nobody goes looking for. Four defects came out of that audit, three of them in the same
family.

- **One statistic, in one place** ([ADR-0009](../02-architecture/adr/0009-paired-t-test-not-sigma.md)).
  `eval/stats.py` now owns the paired t-test every gate is decided by. It knows nothing about
  rupees or orders — it takes per-world differences and returns a test. Four gates previously used
  `mean/np.std(diff)` thresholded at 2.0 as if it were significance.
- **Retired the name `sigma`** rather than fixing its formula. The formula was wrong three
  different ways, but the *name* is what let an effect size be read as a p-value for twelve days.
  Fixing the arithmetic and keeping the label would have preserved the actual defect.
- **Degenerate input raises instead of returning `inf`.** Zero variance across worlds used to pass
  any threshold. It now names the likely cause (non-independent seeds), because "every world agreed
  exactly" is a seeding bug ~100% of the time and overwhelming evidence ~0% of it.
- **A gate passes only when significant AND favourable.** The old check would have passed a
  significant *loss*, and was correct only by accident of sign on the results we happened to get.
- **Gates report intervals, not scalars** — in the CLI, the artifacts, and the dashboard. n=5 is a
  small sample and a point estimate hides that. F3 at a 30% margin is the case that makes the
  argument: "tie" under both statistics, but only `[−1,271, +15,290]` shows it is *underpowered*
  rather than *equal*.
- **Made the address gate executable** ([ADR-0010](../02-architecture/adr/0010-executable-address-gate.md))
  rather than correcting the literals in `cli.py`. Numbers that cannot be regenerated do not belong
  in the pitch, and the correction would have had the same defect as the original.
- **Kept ADR-0007 and ADR-0008 exactly as written.** Both now have numbers that do not reproduce
  and, in ADR-0007's case, a claim that is wrong. ADRs are not edited after acceptance; the
  correction lives in ADR-0010. A corrected trail is more honest than a tidy one.
- **Did not retune a single DGP parameter.** Both nulls remain conditional on assumptions I chose
  and cannot source. The response is ADR-0008's reversal condition made *executable* as a
  sensitivity sweep over explicitly-labelled alternative worlds — not a nudge to the shipped one.
- **Every absence-assertion now needs a non-vacuity companion.**
  `test_address_features_are_not_in_the_risk_model` passed for twelve days while asserting the
  disjointness of two sets that were disjoint by construction — `addr_*` versus `address_*`. A
  green test is evidence of nothing until you have seen it go red.
