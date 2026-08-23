# NetLift — Build Plan (Aug 23 → Sep 5, 2026)

## Context

Razorpay AI Buildathon, **Track 02 (Risk Manager)**. Solo, ~6 hrs/day, ~85 hrs total.
Submission requires: name · what it solves · public GitHub repo · 5-min pitch video · **"what broke and how I got out."**

**The thesis.** Every RTO product in the Indian COD market — Razorpay's Thirdwatch/Magic Checkout,
GoKwik, Delhivery, Pragma — ships the same shape: a risk score attached to a block button.
Razorpay's RTO Insights dashboard reports *"Cost Saved by COD Intelligence"*, computed from
**blocked** orders. But a blocked order never ships, so its outcome is never observed. That metric
counts every suppressed genuine customer as an averted RTO. It is inflated by exactly the number of
good customers you turned away, and any model retrained on shipped-only data compounds that bias —
it never sees the orders it wrongly blocked, so it grows more confident in blocking them.

This is the **selective labels** problem (Lakkaraju & Kleinberg et al., KDD 2017) — well-studied in
bail and lending, essentially unapplied in Indian COD.

Track 02's stated bar is *"honest metrics including false-positive cost."* That is precisely the
number the incumbent architecture cannot produce. The brief is pointing at the wound.

**What we build:** an RTO decision engine that outputs **rupee-denominated decisions** and can
**prove its own lift**.

> Pitch line: *"Everyone ships a risk score. I'm shipping the decision — and the only honest
> measurement of whether that decision made the merchant money."*

**Name:** `NetLift` (the thing nobody else measures). Alternates: `Contrafact`, `Sahi`. Lock it Day 1
and move on — it's a 5-minute decision.

---

## The four pillars, in strict priority order

| | Pillar | Why it wins | Cut? |
|---|---|---|---|
| **P0** | Counterfactual eval harness | The whole thesis. Built **before** any model, so every number is honest by construction rather than by assertion | **Never** |
| **P1** | Margin-aware decisioning + calibration | Converts a classifier into a product with a P&L | **Never** |
| **P1.5** | LLM address deliverability scorer | Only place an LLM is genuinely the right tool; also a real market gap | Degrade, don't cut |
| **P2** | Uplift-based intervention assignment | Contact *persuadables*, not high-risk | Cut if behind Aug 27 |
| **P3** | LLM root-cause attribution | Demo candy | First to go |

### Why P1.5 moved up
The original ordering put both LLM pieces last, which meant the first cut left an *AI* buildathon
entry with no LLM in it. The address scorer is also the strongest standalone gap: Indian addresses
are semi-structured prose (*"nr Shiv Mandir, opp Gupta General Store, bldg 4, 3rd flr"*), address
quality is a top-two RTO cause, and Magic Checkout's feature list contains **no** address
verification while both GoKwik and Pragma sell it.

### The decision that no competitor models
Risk alone cannot tell you to block. Blocking is correct only when:

```
p(RTO) × (forward + reverse freight + handling + damage)  >  (1 − p(RTO)) × contribution_margin
```

A ₹399 order at 25% risk and a ₹4,999 order at 25% risk are **opposite decisions**. Every product on
the market treats them identically because they bucket by risk, not by rupees. Corollary: EV maths
requires *calibrated* probabilities — red/green buckets are uncalibrated by construction, so
calibration is not a nicety here, it's load-bearing.

---

## Stack

Python 3.12 via `uv` (system Python is 3.9 — pin it). FastAPI + React/Vite/Tailwind. No Docker
installed; don't add it. SQLite for the order/decision store — Postgres buys nothing here.

```
netlift/
├── pyproject.toml               # uv, py3.12
├── CLAUDE.md                    # cold-start pointer → docs/README.md + docs/03-build/status.md
├── README.md                    # the 10-minute version for judges
├── docs/                        # ← living design record; see "Documentation" below
├── data/priors.yaml             # RTO base rates from published sources, cited
├── src/netlift/
│   ├── sim/
│   │   ├── world.py             # causal DGP; every order carries its TRUE counterfactuals
│   │   ├── policies.py          # incumbent risk-bucket blocker + logged propensities
│   │   └── ground.py            # marginals fit to real logistics data
│   ├── eval/                    # ← BUILT FIRST, BEFORE ANY MODEL
│   │   ├── estimators.py        # IPS, SNIPS, doubly-robust, Lakkaraju contraction
│   │   ├── naive.py             # reproduces Razorpay's "Cost Saved" exactly
│   │   └── ledger.py            # 4 numbers: averted · suppressed · contact ₹ · net ₹
│   ├── models/
│   │   ├── features.py
│   │   ├── risk.py              # gradient boosting, p(RTO | ship)
│   │   └── calibration.py       # isotonic; reliability curve, ECE, Brier
│   ├── decide/
│   │   ├── economics.py         # merchant unit-economics config
│   │   └── policy.py            # per-order EV threshold + ε-exploration arm
│   ├── uplift/                  # P2
│   ├── llm/
│   │   ├── address.py           # P1.5 — structured output, cached, deterministic fallback
│   │   └── rootcause.py         # P3
│   └── adapters/razorpay.py     # test mode: Orders, Payments, Webhooks, Payment Links
├── api/                         # FastAPI
└── web/                         # React + Vite + Tailwind
```

---

## Documentation — a first-class deliverable, not a Sep 4 chore

**Requirement:** the project must be resumable end-to-end from any point, by any person or agent,
with **zero reliance on a prior conversation's context**. That means the *why* has to be written
down at the moment the decision is made — it is unrecoverable later.

```
docs/
├── README.md                       # index + cold-start reading order (read this first)
├── 00-problem/
│   ├── problem-statement.md        # Track 02 brief restated; the selective-labels thesis in full
│   ├── market-research.md          # Thirdwatch/Magic, GoKwik, Delhivery, Pragma — feature matrix,
│   │                               #   every claim carrying a URL + date + confidence level
│   └── gap-analysis.md             # the six gaps; evidence, confidence, and which we're attacking
├── 01-methodology/
│   ├── causal-framing.md           # potential outcomes; why selective labels breaks the incumbent
│   ├── estimators.md               # IPS / SNIPS / DR / contraction — derivation, assumptions,
│   │                               #   failure modes, and what each one CANNOT tell you
│   ├── simulator-dgp.md            # the full causal graph; every distribution with its real-world source
│   ├── economics.md                # the EV inequality; each unit-economics parameter and its sourcing
│   └── evaluation-protocol.md      # what we measure, how, and what result would falsify the thesis
├── 02-architecture/
│   ├── hld.md                      # context diagram, components, data flow, key sequences
│   ├── lld/                        # one per module: contracts, types, invariants, edge cases
│   │   ├── sim.md · eval.md · models.md · decide.md · uplift.md · llm.md · adapters.md
│   │   ├── api.md                  # every endpoint: schema, errors, auth, idempotency
│   │   └── web.md                  # screens, state shape, data contracts
│   ├── data-model.md               # SQLite schema — every column, and why it exists
│   └── adr/                        # numbered, dated, immutable once accepted
│       ├── 0001-build-eval-harness-before-model.md
│       ├── 0002-simulator-over-real-data.md
│       ├── 0003-isotonic-calibration.md
│       ├── 0004-llm-only-for-address-parsing.md
│       └── ...                     # one per real fork in the road
├── 03-build/
│   ├── plan.md                     # the day-by-day (this document, mirrored into the repo)
│   ├── status.md                   # ← THE RESUME POINT. Rewritten every single session
│   ├── decisions-log.md            # dated running log of small calls not worth an ADR
│   └── failures.md                 # the graded "what broke and how I got out" log
├── 04-operations/
│   ├── setup.md                    # clean clone → running, exact commands, no assumed state
│   ├── runbook.md                  # how to run each pipeline and regenerate every figure in the deck
│   └── razorpay-integration.md     # keys, webhooks, and exactly what test mode does and doesn't expose
└── 05-future/
    ├── roadmap.md                  # post-hackathon: real merchant pilot, online learning, NDR feedback
    ├── cut-log.md                  # what was cut, why, and how to add it back
    └── open-questions.md           # unresolved, with what evidence would resolve each
```

### The three files that actually make it resumable

1. **`docs/03-build/status.md`** — the single resume point. Rewritten at the end of every working
   session, never appended to. Fixed sections: *what is done and verified · what is in flight and
   exactly where it stopped · what is next and why · known-broken · how to verify the current state
   in one command*. If you get hit by a bus mid-estimator, this is the file that saves the project.
2. **`docs/02-architecture/adr/`** — one file per real decision: context, options considered, the
   choice, the consequences, and what would make you reverse it. ADRs are written **when the
   decision is made**, and are never edited afterwards — superseded ones get a new ADR pointing back.
   This is the *why* that no amount of reading the code recovers.
3. **`CLAUDE.md`** at repo root — a short pointer telling any fresh agent session to read
   `docs/README.md` then `docs/03-build/status.md` before touching anything. This is the mechanism
   that makes a cold agent productive instead of confidently wrong.

### Discipline that makes it actually happen

- **LLD before code.** A module's `lld/*.md` is written *before or alongside* its implementation.
  Written after, it degrades into a description of whatever you happened to build.
- **Daily doc pass, ~30 min, inside the day's budget.** Every day ends with: rewrite `status.md`,
  append to `decisions-log.md` and `failures.md`, and write any ADR the day produced. This is not
  optional and it is not "extra time" — it's part of each day below.
- **Every external claim carries a URL and a date.** Market research goes stale fast and judges will
  spot-check. An unsourced claim in `market-research.md` is a liability, not an asset.
- **Docs are judged too.** The repo URL is a submission field. A stranger opening `docs/README.md`
  and understanding the thesis in five minutes is worth real points on a track that asked for
  *honest* metrics.

**Cost:** ~8–10 hours of the 85. It comes out of P3 and dashboard polish — never out of P0.

### Razorpay integration — be honest about the boundary
Test mode gives real Orders, Payments, Webhooks and test cards that fire genuine error codes. It
does **not** expose any RTO-scoring API — Magic Checkout's RTO surface is dashboard-only, read-only,
no endpoints. So the adapter covers Orders/Payments/Webhooks/Payment Links on the live demo path,
with the logistics/NDR feed simulated. **Say this plainly in the README.** Implying you consume a
Thirdwatch API that isn't public is the one thing that would sink you with these judges.

---

## Schedule

### Phase A — Instrument before model (Aug 23 → 27)
Build the measuring device before the thing being measured. This is the entire differentiator and
it must be finished before you're tempted to start modelling.

*Every day below ends with the ~30-min doc pass: rewrite `status.md`, append `decisions-log.md` and
`failures.md`, write the day's ADRs. Doc deliverables are named per day.*

- **Day 1 · Aug 23 (partial).** Scaffold repo, `uv` + py3.12, lock the name. Generate Razorpay
  test-mode keys. Pull the Kaggle India multi-partner delivery logistics set; collect published COD
  RTO base rates (20–40%, tier-skewed) into `data/priors.yaml` **with citations**.
  → **Docs:** stand up the whole `docs/` tree with stubs. Write `00-problem/` in full (problem
  statement, market research, gap analysis) — you have this research *now*, and it's the one section
  that doesn't depend on code. Write `CLAUDE.md` and `docs/README.md`. ADR-0001.
- **Day 2 · Aug 24.** Simulator core (`sim/world.py`). Causal DGP with explicit ground truth:
  latent customer intent, address quality, courier reliability, category, price. Every generated
  order carries its true outcome under *ship*, *block*, and each intervention. This is your
  instrument — you can only prove an estimator unbiased in a world where the counterfactual is
  visible.
  → **Docs:** `01-methodology/simulator-dgp.md` (the causal graph and every distribution's source)
  and `02-architecture/lld/sim.md` — **written before the code**. ADR-0002.
- **Day 3 · Aug 25.** Incumbent-policy replica: risk-bucket blocker with logged propensities, plus
  `eval/naive.py` computing "Cost Saved" exactly as the dashboard does. This is the strawman you beat.
  → **Docs:** `01-methodology/causal-framing.md`; `02-architecture/hld.md` first draft.
- **Day 4 · Aug 26.** Estimators: IPS, SNIPS, doubly-robust, contraction. Unit tests asserting each
  recovers known ground truth within tolerance. *If an estimator can't pass its own test, it can't
  go in the pitch.*
  → **Docs:** `01-methodology/estimators.md` — derivations, assumptions, and explicitly what each
  estimator *cannot* tell you. `lld/eval.md`.
- **Day 5 · Aug 27.** **The money slide.** A reproducible CLI that prints: naive metric says ₹X
  saved · truth is ₹Y · overstatement **N%** · DR estimate within **Z%** of truth. Freeze it.
  → **Docs:** `01-methodology/evaluation-protocol.md`, including what result would *falsify* the
  thesis. `04-operations/runbook.md` entry for regenerating this figure.

> **Checkpoint — Aug 27.** If the bias demo isn't producing a clean number by end of day, cut P2
> entirely and keep a fixed treatment set. Do not negotiate with this checkpoint.

### Phase B — Decision engine (Aug 28 → 31)
- **Day 6 · Aug 28.** Features + risk model trained on shipped-only data *deliberately*, so you can
  show the compounding bias. Isotonic calibration, reliability diagram, ECE/Brier reported.
  → **Docs:** `lld/models.md`, `02-architecture/data-model.md`. ADR-0003 (isotonic vs Platt).
- **Day 7 · Aug 29.** Economics config → per-order EV → per-order threshold. Output is an action
  with a rupee justification: *"shipping loses ₹142 in expectation; a ₹8 WhatsApp verify recovers
  ₹96 of it."* Add the randomised ε-exploration arm (ship a small logged % of high-risk orders
  anyway) — this is what makes tomorrow's data honest.
  → **Docs:** `01-methodology/economics.md` (every unit-econ parameter, sourced), `lld/decide.md`.
  ADR on the exploration rate — the ethics and cost of deliberately shipping known-risky orders is
  exactly the kind of decision a reader will question later.
- **Day 8 · Aug 30.** LLM address scorer. Free-text → deliverability score + specific defect tags,
  fed to the risk model as a feature. Structured output, aggressive caching, and a deterministic
  heuristic fallback so an API blip can never break the demo.
  → **Docs:** `lld/llm.md` — prompt versioning, output schema, fallback behaviour. ADR-0004.
- **Day 9 · Aug 31.** Razorpay test-mode adapter end-to-end: create orders, receive and verify
  webhooks, drive the demo path on genuine test-mode calls. Payment Links for the prepaid-conversion
  intervention.
  → **Docs:** `04-operations/razorpay-integration.md` and `lld/adapters.md` — state plainly what
  test mode does and does not expose.

> **Checkpoint — Aug 31.** Behind? Drop root-cause (P3) and replace the uplift knapsack with greedy
> assignment.

### Phase C — Uplift + surface (Sep 1 → 3)
- **Day 10 · Sep 1.** Uplift T-learner over `{WhatsApp nudge, IVR, prepaid discount, partial COD,
  do nothing}` + budget-constrained assignment (knapsack on expected uplift per rupee). Headline
  metric: **incremental conversions per ₹100 of contact spend**. Razorpay prices merchant
  confirmation at ₹5–10/contact — on a ₹350 order that can cost more than the RTO it prevents.
  → **Docs:** `lld/uplift.md`; extend `evaluation-protocol.md` with the uplift metric.
- **Day 11 · Sep 2.** FastAPI + React dashboard, four screens only:
  1. **Live queue** — per-order decision with its rupee justification
  2. **The Ledger** — the four counterfactual numbers no competitor can produce
  3. **Calibration** — reliability curve + ECE, and why EV depends on it
  4. **Bias demo** — naive vs DR vs truth
  → **Docs:** `lld/api.md` (every endpoint and error) and `lld/web.md`; finalise `hld.md`.
- **Day 12 · Sep 3.** Root-cause attribution if ahead (NDR remarks + courier scan events → cause
  class, fed back into P1). Otherwise: polish, seed the demo dataset, freeze the build.
  → **Docs:** `05-future/` in full — `roadmap.md`, `cut-log.md` (what was cut, why, how to restore
  it), `open-questions.md`. Write this *while the reasons are fresh*, not on Sep 4.

### Phase D — Ship (Sep 4 → 5)
- **Day 13 · Sep 4.** README + honest eval writeup. **Docs consistency pass**: every link resolves,
  every LLD matches the code that shipped, `04-operations/setup.md` works from a clean clone,
  `status.md` reflects the final state. Tidy `docs/03-build/failures.md`. Record the video.
- **Day 14 · Sep 5.** Buffer. Submit **early in the day**, not at the deadline.

---

## Cut lines (decide these now, not at 2am on Sep 3)

- **Never cut:** the eval harness, the bias demo, calibration, and `status.md` + ADRs. They are the
  thesis and the thing that makes the thesis survivable.
- **Cut first:** root-cause attribution → uplift knapsack → uplift entirely → dashboard polish.
- **Docs degrade, never vanish.** Under pressure an LLD can drop to a bullet list of contracts and
  an ADR to five lines — but the decision still gets recorded the day it's made. A missing ADR is
  unrecoverable; a terse one is fine.
- **If everything slips:** a working bias demo + EV policy with an ugly UI still beats a beautiful
  dashboard reporting a metric you can't defend. Judges on a risk track will know the difference.

## `docs/03-build/failures.md` — write it daily

"What broke and how I got out" is a graded field and it **cannot be reconstructed on Sep 4**. One
day-stamped entry per real failure: what broke, what you thought was wrong, what was actually wrong,
how you found it. The bugs in the estimators will be the best material you have — a wrong IPS
weighting that silently produces plausible numbers is exactly the story this track wants to hear.

## 5-minute video script

| Time | Beat |
|---|---|
| 0:00–0:30 | The problem, stated as a number |
| 0:30–1:15 | **Lead with the bias demo** — naive vs truth. This is the hook |
| 1:15–2:30 | Live queue: per-order decisions in rupees |
| 2:30–3:15 | Calibration, and why EV collapses without it |
| 3:15–4:00 | Uplift: contacting persuadables, not high-risk |
| 4:00–4:30 | Razorpay test-mode integration, running live |
| 4:30–5:00 | What broke and how I got out |

## Pre-empting the three questions you will get

1. **"Doesn't Thirdwatch already do this?"** — Thirdwatch *scores*. This *decides*, and *measures*.
   Show their risk-bucket dropdown beside your per-order EV output.
2. **"Is this offence-capable?"** — No. Merchant-side, defensive, and it makes the system *less*
   likely to wrongly deny genuine customers. That is the honest reading of "false-positive cost."
3. **"Why should we believe your numbers?"** — The eval harness predates the model, exploration was
   randomised and logged, and the estimator is validated against known ground truth.

## Risks

- **Unverified claim.** *"You can only assign one action to each specific Type of RTO risk"* was not
  on the RTO Insights, Risk Report, or Features pages. **Confirm it on the COD-review-workflow /
  automated-actions docs before it enters the deck.** Cite the URL or drop the slide.
- **Synthetic data.** Don't apologise for it — invert it. Ground the marginals in real logistics
  data, publish the DGP, and demonstrate the estimator against known truth *first*. Then run it on
  real-derived data where the counterfactual is hidden, and report confidence intervals. That
  sequencing turns "you made up your data" into your strongest slide.
- **Invisible work.** A counterfactual harness is worth nothing in a demo unless it's *visualised*
  well. That is why the Ledger and Bias screens are P0-adjacent, not decoration.
- **LLM cost/latency.** Cache by address hash; deterministic fallback; never let the demo path
  depend on a live model call completing.

## Verification

- `pytest` — estimator unbiasedness against simulator ground truth; EV policy sign-flip tests
  (same risk, different margin → opposite decisions); calibration monotonicity.
- `uv run netlift bias-demo` — prints the naive-vs-DR-vs-truth table. Must be reproducible from a
  clean clone with a fixed seed.
- `uv run netlift replay --policy incumbent --policy netlift` — the four-number ledger for both.
- Razorpay: create a test-mode order, trigger a webhook, confirm the decision path fires end to end
  against live test credentials.
- **Clean-clone test on Sep 4**: fresh directory, `uv sync`, follow `docs/04-operations/setup.md`
  literally, run the demo. If it doesn't work from scratch, the repo URL you submit is worthless.
- **Cold-start docs test (run it around Sep 1, while there's still time to fix it):** open a fresh
  session or hand the repo to a friend with *no context whatsoever* and only `CLAUDE.md` +
  `docs/`. Ask them to state the thesis, name the next task, and run the bias demo. Whatever they
  can't do is a documentation bug — fix it the same day. This is the only real test of the
  resumability requirement; assuming the docs are sufficient because you wrote them is exactly the
  failure mode they exist to prevent.
