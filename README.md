# NetLift

> **Everyone in this market ships a risk score. NetLift ships the *decision* — and the only honest
> measurement of whether that decision made the merchant money.**

Razorpay AI Buildathon · **Track 02 (Risk Manager)** · solo build, 23 Aug – 5 Sep 2026

```bash
uv sync && uv run netlift verify     # re-derives every claim below. ~8 min. No API keys needed.
```

---

## What it solves

Indian COD e-commerce loses **~26% of COD orders** to RTO: the parcel ships, comes back undelivered,
and the merchant eats freight both ways at roughly **₹180–240** an order.

Every product in this market responds identically — Razorpay's Thirdwatch/Magic Checkout, GoKwik,
Delhivery, Pragma — score the order, block the risky ones.

**The scoring isn't the problem. The measurement is.**

Razorpay's RTO Insights dashboard reports **"Cost Saved by COD Intelligence"**, derived from the
orders it *blocked*. A blocked order never ships, so nobody ever learns what it would have done.

## The finding

At a margin where blocking genuinely earns money, as the policy blocks more:

| Block rate | True net value | Dashboard reports |
|---:|---:|---:|
| 1% | +₹38,819 | ₹268,796 |
| **11%** | **+₹103,991** ← true optimum | ₹1,385,399 |
| 25% | −₹6,041 | ₹3,244,596 |
| 45% | **−₹270,226** | ₹5,719,020 |

The reported figure never stops rising. `naive_saving` sums non-negative costs over the blocked set,
so blocking one more order can only increase it — **its maximum is "block everything", and it has no
interior optimum at all.**

That follows from the metric's *definition*. It holds for any population, base rate, margin, or risk
model — it does not depend on this simulator being realistic.

So a merchant tuning against it isn't getting a noisy signal. They're getting one that points away
from the optimum without bound: **+₹103,991 → −₹270,226**, destroying ₹374,217, while the dashboard
reports a **4.1× improvement**.

It may also explain why every vendor converged on the same architecture. If your success metric is
maximised by blocking more, the product drifts toward blocking more. Nobody has to decide that.

## And it gets worse over time

That was a *static* result: at any fixed block rate, the reported number is wrong in a predictable
direction. Here is what it does to a merchant who **acts** on it.

Twelve retraining generations. Two operators. Same model, same data, same merchant — the only
difference is which number is on their screen (`uv run netlift feedback-loop`):

| | Watching the dashboard | Watching an honest ledger |
|---|---:|---:|
| Block rate | 18% → **78%**, never once reverses | 18% → **2%** |
| Reported savings | ₹681,568 → ₹2,948,519 (**4.3×**) | ₹681,568 → ₹75,734 (**0.1×**) |
| True net, final generations | **−₹377,723** | **−₹26,450** |
| False-positive rate | 70.5% | 53.9% |

**₹351,273 destroyed by which number was on the screen.**

Read the second row again. The honest operator's *reported* savings fall by **90%** while it ends up
**14× better off**. Following the reported number and following the truth are **anti-correlated** —
a merchant judging the two by the metric the industry ships would conclude the honest approach was a
catastrophe.

This also explains the market structure better than anything else here. If every vendor's success
metric is maximised by blocking more, every vendor's product drifts toward blocking more. Nobody has
to decide that.

> **We got the mechanism wrong at first.** The problem statement claimed since Day 1 that the
> *model* compounds its own bias over retraining cycles. We finally simulated it — and it doesn't
> (±0.01 AUC over eight generations). A weak model cannot hurt itself much because it cannot select
> sharply. The damage is done by the operator, not the model. The claim carries a dated correction
> rather than being quietly edited.

## What NetLift does

**1 · Measures honestly.** A counterfactual harness — built *before* any model — with a randomised,
logged exploration arm and off-policy estimators. From a decision log alone it recovers a
false-positive rate of **63.8% [61.2%, 66.7%]** against a true 62.7%. The obvious approach (fit on
shipped orders, predict on blocked ones) returns an interval **30× narrower** that does not contain
the truth.

**2 · Decides in rupees, not risk tiers.** Break-even scales with order value while RTO cost stays
flat, so break-even varies **2.6× more than risk does** — a risk threshold measures along nearly the
wrong axis. Per-order expected value beats a *well-tuned* threshold by **₹192,562** at a 10%
margin (95% CI [+175,615, +209,508], p<0.0001), and by ₹5,195 at 30% — a small edge against a
₹43k ceiling. NetLift is worth most to thin-margin merchants; we say so.

**3 · Reads the address.** An LLM scores free-text Indian addresses — *"nr Shiv Mandir, opp Gupta
General Store, bldg 4, 3rd flr"* — where regex fails.

**4 · Targets persuadables, not high-risk customers.** Uplift modelling over the intervention set,
assigned under a contact budget.

## Two of those failed their gates, and we kept the failures

Every claim got a gate **before** the code existed. Five gates. **Two failed.**

| Gate | Claim | Outcome |
|---|---|---|
| F1 | The naive metric is roughly right somewhere | not falsified — min overstatement 6.9× |
| F2 | The estimators can't recover truth | not falsified — IPS/SNIPS/DR all cover |
| F3 | EV doesn't beat a tuned threshold | not falsified at any margin |
| **ADR-0002** | The address scorer improves the model | **FAILED** — +₹6,522, 95% CI [−3,806, +16,850], p=0.154 |
| **ADR-0008** | Uplift beats propensity targeting | **FAILED** — 4.36 vs 5.58 per ₹100, p<0.0001 |

Both failures were honoured: address features are out of the model
([ADR-0007](docs/02-architecture/adr/0007-drop-address-features-from-the-model.md)), uplift is not
deployed ([ADR-0008](docs/02-architecture/adr/0008-uplift-fails-its-gate.md)). Both are enforced by
tests, so restoring them requires superseding an ADR rather than editing a tuple.

The plan marked P0 and P1 "never cut" and P1.5 and P2 "cuttable" on day one. **The two cuttable ones
are exactly the two that failed.**

### Then we audited whether they failed for the *right* reason

A gate can fail from a bug as easily as from a null result, and a bug that produces the expected
answer is the one nobody checks. On 25 Aug we audited the two failures and found five defects — the
worst of them in the machinery that recorded the successes:

- The statistic deciding **four gates** was an effect size thresholded as if it were significance.
  At n=5 that threshold bought **p = 0.116** ([ADR-0009](docs/02-architecture/adr/0009-paired-t-test-not-sigma.md)).
- **ADR-0007's decision was never implemented.** The model kept training on seven address columns —
  six of them the simulator's own ground-truth flags, which that ADR itself calls *"unavailable in
  reality"* ([ADR-0010](docs/02-architecture/adr/0010-executable-address-gate.md)).
- That gate's published table was **string literals**; no code computed it. Recomputed, it disagrees.
- The test cited as enforcing all this **could not fail** — it guarded `addr_*` while the real
  columns were `address_*`.
- **ADR-0008's reversal condition could not be triggered.** Made runnable, it contradicted the ADR
  that set it: observability is *not* what binds
  ([ADR-0011](docs/02-architecture/adr/0011-uplift-observability-is-not-the-binding-constraint.md)).

Fixing the leak flipped one verdict — F3 at a 30% margin went from *tie* to *EV wins*, the effect
getting **smaller** while its interval got 4× tighter. ADRs 0007 and 0008 are left exactly as
written; the corrections live in the newer ones, because a corrected trail is more honest than a
tidy one.

### And the best finding needs no machine learning

Building a *fair* baseline for the uplift comparison produced this: switching confirmation contacts
from **IVR to WhatsApp** at the same budget took propensity targeting from **₹115,571 to ₹355,108**
— **3.1×**. A merchant should do that before buying anything.

## Honest scope

This project makes claims about measurement validity, so it had better be straight about its own.

- **Razorpay is live in test mode; the LLM path is not.** Orders and Payment Links are genuine
  test-mode API calls, verified against a real account. **Inbound webhooks are still fixture-signed**
  — receiving a real one needs a public URL — but signature verification is real HMAC-SHA256 either
  way and is exercised by six tests. The address scorer has no `ANTHROPIC_API_KEY` and runs on its
  deterministic fallback; that path is implemented and unit-tested but unproven against Claude.
  It changes no conclusion: the scorer failed its gate on *value*, which stands either way.
- **Evaluation runs on a simulator, deliberately.** You can only prove an estimator unbiased where
  the counterfactual is visible, and no production system anywhere records it. The simulator's
  marginals are calibrated *numerically* to published Indian logistics data — realised COD RTO rate
  **0.2604** against a published 0.26, city spread 0.185–0.349 against 0.18–0.35 — and every
  un-sourced parameter is labelled `ASSUMPTION` in [`data/priors.yaml`](data/priors.yaml). The full
  causal structure is published in [the DGP doc](docs/01-methodology/simulator-dgp.md).
- **Both null results are conditional.** They say "we cannot settle this", not "this doesn't work".
  Each names the number a merchant should measure on their own returns to decide.
- **Some competitive claims are arguments from absence** — a capability isn't in the docs, so we
  infer it isn't there. Labelled as such in the research and phrased that way in the pitch.
- **Two claims are marked UNVERIFIED and barred from the pitch**: the ₹5–10 per-contact cost, and
  "one action per RTO risk type".

## Run it

```bash
uv sync
uv run netlift verify        # every claim, re-derived. ~8 min, no credentials.
```

Individual pieces:

| Command | Shows |
|---|---|
| `netlift bias-demo` | The headline, in four acts |
| `netlift estimators` | Recovering the ledger from a log alone |
| `netlift decide` | F3: per-order EV vs a tuned risk threshold |
| `netlift calibration` | Well calibrated where trained, badly where it decides |
| `netlift address` | The address scorer and the gate it failed |
| `netlift uplift` | Uplift vs propensity targeting, and the channel finding |
| `netlift demo` | Signed webhook → verified → decision → Razorpay action |

Dashboard:

```bash
npm --prefix web install && npm --prefix web run build
uv run netlift build-artifacts && uv run netlift serve --port 8123
```

## Documentation

Full design record in [`docs/`](docs/README.md) — problem analysis with sourced claims, methodology,
HLD/LLD, eight ADRs, runbook, roadmap.

**Start here:** [the problem statement](docs/00-problem/problem-statement.md) ·
[evaluation protocol](docs/01-methodology/evaluation-protocol.md) ·
**[what broke and how I got out](docs/03-build/failures.md)** — one entry per build day.

The pattern across those ten entries: **every bug that cost real time was silent and produced
plausible numbers.** Day 2 calibrated against a 30-sample draw that didn't transfer — a miniature
version of the exact problem this project criticises. Day 4's estimator got *worse* with more data,
because it was being compared to a subtly different question. Day 8's baseline already contained the
answer. Day 12's decisions weren't idempotent, so a retried webhook would have corrupted the
propensity log everything else rests on. None of them raised an exception.
