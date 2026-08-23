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
