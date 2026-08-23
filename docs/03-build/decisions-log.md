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
