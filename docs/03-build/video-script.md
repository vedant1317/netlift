# 5-minute pitch video — shot list

**Every number below reproduces from a clean clone.** Verified 2026-09-05.
Timings are cumulative and total 5:00 with ~10s of slack.

---

## Setup, before recording

```bash
cd ~/Developer/netlift
uv sync
npm --prefix web install && npm --prefix web run build
uv run netlift build-artifacts          # ~17s
uv run netlift serve --port 8123 &      # http://127.0.0.1:8123
```

Terminal at ~100 columns, dark theme, font large enough to read at 720p. Have three things open
and pre-warmed: the terminal, the landing page, and the dashboard's **Gates** tab.

**Pre-run every command once** before recording. `bias-demo`, `decide` and `uplift` each take
30–90 seconds; you want the caches warm so nothing stalls on camera.

**Honesty check before you hit record.** Say only what is true at record time:

| Claim | Only if… |
|---|---|
| "live Razorpay test-mode calls" | `.env` has `RAZORPAY_KEY_ID` — currently **yes** |
| "Claude scores the address" | `.env` has `ANTHROPIC_API_KEY` — currently **no**, so don't |

The header badge on the dashboard states both. If it says "Fallback scorer", don't claim Claude.

---

## 0:00 – 0:25 · The problem

**Show:** the landing page hero, scrolling slowly. The warehouse photo and the illustration.

> Indian cash-on-delivery loses about a quarter of its orders to RTO — the parcel ships, comes back
> undelivered, and the merchant pays freight both ways, roughly ₹200 an order.
>
> Every product in this market responds the same way. Score the order, block the risky ones.
> Razorpay's own Magic Checkout, GoKwik, Delhivery, Pragma — same architecture.
>
> The scoring isn't the problem. **The measurement is.**

---

## 0:25 – 1:20 · The claim that doesn't depend on anything

**Show:** `uv run netlift bias-demo` — let acts 1 and 4 land.

> Razorpay's RTO Insights reports "Cost Saved by COD Intelligence", derived from the orders it
> **blocked**. But a blocked order never ships. Nobody ever learns what it would have done.
>
> Here's the same policy blocking more and more, at a margin where blocking genuinely earns money.
> True value peaks at an 11% block rate — a hundred and four thousand rupees — then falls through
> zero. The reported number never stops rising.

**Point at the table.**

> That isn't a rounding error. The metric sums non-negative costs over the blocked set, so blocking
> one more order can only increase it. **Its maximum is "block everything." It has no interior
> optimum at all.**
>
> That follows from the metric's definition. Any population, any base rate, any margin, any risk
> model. It doesn't depend on my simulator being right about anything.

---

## 1:20 – 2:15 · What that does to a real merchant

**Show:** `uv run netlift feedback-loop`. Let the twelve-generation table scroll.

> So what happens to a merchant who actually uses it?
>
> Twelve retraining cycles. Two operators. Same model, same data, same merchant — **the only
> difference is which number is on their screen.**
>
> The one watching the dashboard raises the block rate whenever the number improves. It always
> improves. Eighteen percent to seventy-eight, and it never once turns back. Reported savings up
> four-point-three times. True value down to minus four hundred and eight thousand.
>
> The one watching an honest ledger settles at two percent and ends up fourteen times better off.
>
> **Three hundred and fifty-one thousand rupees, destroyed by which number was on the screen.**

**Pause on the last line.**

> And look at what it costs to be right: the honest operator's *reported* savings fall by ninety
> percent. Following the number the industry ships and following the truth are **anti-correlated**.

---

## 2:15 – 2:55 · So measure it honestly

**Show:** `uv run netlift estimators`.

> Can you recover the truth? Yes — if you ship a small, randomised, logged fraction of the orders
> you'd block. Ten percent, costing about a tenth of what the policy earns.
>
> From that log alone, doubly-robust estimation recovers a false-positive rate of sixty-three point
> eight percent, with an interval, against a true sixty-two point seven. No counterfactuals —
> because nobody has those.

**Point at the `dm` row.**

> And look at the direct method. Fit a model on the orders you observed, predict on the ones you
> blocked. That's what most engineers reach for first. Its interval is thirty times narrower, and
> it does not contain the truth. **Confident, and wrong.**

---

## 2:55 – 3:30 · Decide in rupees

**Show:** the dashboard's **Live queue**, or `uv run netlift demo`.

> Second problem: risk alone can't tell you to block.
>
> This ₹398 order gets blocked at seventeen percent risk. This ₹4,526 order ships at thirty. Break-even
> scales with order value while RTO cost stays flat — so break-even varies **2.6× more than risk
> does**. A risk threshold is measuring along nearly the wrong axis.
>
> Per-order expected value beats a well-tuned threshold by two hundred and fifteen thousand at thin
> margins. It ties at thirty percent, where almost nothing should be blocked — so I'd tell a
> fat-margin merchant not to run this.

*(If Razorpay keys are live, add: "and that's a real test-mode order being created.")*

---

## 3:30 – 4:20 · The part I'd lead with

**Show:** the dashboard's **Gates** tab.

> I gave every claim a gate **before** I built it. Five gates. **Two failed, and I kept both
> failures.**
>
> The LLM address scorer — the most demo-friendly thing here — added 0.0016 AUC and five hundred
> rupees of decision value. Noise. A one-line regex beat it. So it's out of the model, enforced by
> a test, and it stays only as explainability.
>
> Uplift targeting lost to propensity targeting with a well-chosen channel. An oracle with the true
> effects wins, so the structure is real and my model can't reach it. I said that instead of
> shipping it.

**Beat.**

> The plan marked two pillars "never cut" and two "cuttable" on day one. **The two cuttable ones are
> exactly the two that failed.**
>
> And building a fair baseline for that uplift comparison produced the best finding in the project,
> which needs no machine learning at all: switching confirmation calls from IVR to WhatsApp took the
> same budget from a hundred and twenty-eight thousand to three hundred and fifty-five thousand.

---

## 4:20 – 4:55 · What broke

> Eleven entries in the failure log, one per build day. The pattern that mattered: **every bug that
> cost me real time was silent and produced plausible numbers.**
>
> Day two, I calibrated the simulator against a thirty-sample draw and it didn't transfer — I'd
> built a miniature version of the exact problem this project criticises.
>
> Day eight, my baseline already contained the answer I was testing for.
>
> Day twelve, decisions weren't idempotent, so a retried webhook would have corrupted the propensity
> log that everything else rests on.
>
> **None of them raised an exception.** I only caught them because the numbers had to agree with
> each other. That's what the harness is for.

---

## 4:55 – 5:00 · Close

**Show:** `uv run netlift verify` starting.

> Nine steps, no API keys, from a clean clone. Every number you've seen.

---

## Notes

- **Never cut the Gates section.** It is the strongest evidence the harness is real, and it is the
  only part a competitor cannot copy by shipping a nicer chart.
- If you run long, cut §2:55–3:30 to twenty seconds — the two-order contrast survives as one
  sentence over the queue.
- Don't read the numbers off the screen twice. Say them once, let the terminal show them.
- The landing page is worth ten seconds, not thirty. The results are the pitch.
