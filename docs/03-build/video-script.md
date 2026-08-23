# 5-minute pitch video — shot list

**Every number here reproduces from a clean clone with no credentials.** Verified 2026-09-04.

## Before recording

```bash
uv sync
npm --prefix web install && npm --prefix web run build
uv run netlift build-artifacts          # ~17s
uv run netlift serve --port 8123 &      # dashboard on http://127.0.0.1:8123
```

Terminal at ~100 columns, dark theme. Have two things open: a terminal and the dashboard.

---

## 0:00–0:35 · The problem, as a number

**Say:**
> Indian COD e-commerce loses about a quarter of its orders to RTO — the parcel ships, comes back
> undelivered, and the merchant pays freight both ways. Every product in this market responds the
> same way: score the order, block the risky ones.
>
> The scoring isn't the problem. The measurement is.

**Show:** `uv run netlift bias-demo` — let section 1 land on screen.

> Razorpay's RTO Insights reports "Cost Saved by COD Intelligence", derived from the orders it
> blocked. But a blocked order never ships. Nobody ever learns what it would have done.

---

## 0:35–1:40 · The hook — the metric points the wrong way

**Show:** the block-rate sweep table from the same command.

**Say:**
> Here's the same policy blocking more and more, at a margin where blocking genuinely earns money.
>
> True value peaks at an 11% block rate — a hundred and four thousand rupees — then falls through
> zero. The reported number never stops rising.
>
> That's not a rounding error. `naive_saving` sums non-negative costs over the blocked set, so
> blocking one more order can only increase it. **Its maximum is "block everything." It has no
> interior optimum at all.**
>
> That follows from the metric's definition. It holds for any population, any base rate, any margin,
> any risk model. A merchant tuning against it is led from plus a hundred and four thousand to minus
> two hundred and seventy thousand — destroying ₹374,217 — while the dashboard congratulates them
> with a 4.1× improvement.
>
> It might also explain why every vendor converged on the same architecture. If your success metric
> is maximised by blocking more, the product drifts toward blocking more. Nobody has to decide that.

---

## 1:40–2:35 · Recovering the truth

**Show:** `uv run netlift estimators`.

**Say:**
> So can you measure it honestly? Yes — if you ship a small, randomised, logged fraction of the
> orders you'd block. Ten percent, costing about a tenth of what the policy earns.
>
> From that log alone, doubly-robust estimation recovers a false-positive rate of 63.8%, with an
> interval, against a true 62.7%. No counterfactuals — because nobody has those.
>
> Look at the direct method. Fit a model on shipped orders, predict on the blocked ones. That's what
> most engineers reach for first. Its interval is thirty times narrower and doesn't contain the
> truth. Confident, and wrong.

---

## 2:35–3:25 · Deciding in rupees

**Show:** `uv run netlift decide`, then the dashboard's **Live queue**.

**Say:**
> Second problem: risk alone can't tell you to block. A ₹399 order and a ₹5,000 order at the same
> risk are opposite decisions, because break-even scales with order value while RTO cost stays flat.
>
> Break-even varies 2.6× more than risk does. **A risk threshold is measuring along nearly the wrong
> axis** — which is why a well-tuned one is worth roughly nothing here.
>
> Per-order expected value beats it by ₹215,000 at thin margins. It ties at 30%, where almost
> nothing should be blocked. So this is worth most to thin-margin merchants, and I'd tell a
> fat-margin one not to run it.

Point at one blocked ₹398 order in the queue: 17% risk, 14% break-even.

---

## 3:25–4:25 · The part I'd lead with

**Show:** the dashboard's **Gates** tab.

**Say:**
> I gave every claim a gate before I built it. Five gates. **Two failed, and I kept both failures.**
>
> The LLM address scorer — the most demo-friendly thing here — added 0.0016 AUC and ₹508 of decision
> value. Noise. A one-line regex beat it. So it's out of the model and stays only as explainability.
>
> Uplift targeting lost to propensity targeting with a well-chosen channel. An oracle with the true
> effects wins, so the structure is real and my model can't reach it. I said that instead of shipping
> it.
>
> And building a fair baseline for that comparison produced the best finding in the project, which
> needs no machine learning at all: **switching confirmation calls from IVR to WhatsApp took the
> same budget from ₹128,000 to ₹355,000.** A merchant should do that before buying anything.

---

## 4:25–5:00 · What broke

**Say:**
> Ten days, ten entries in the failures log. The pattern that mattered: every bug that cost me real
> time was **silent and produced plausible numbers**.
>
> Day 2, I calibrated the simulator against a sample of thirty city effects and it didn't transfer —
> I'd built a miniature version of the exact problem this project criticises. Day 4, my estimator got
> *worse* with more data, because I was comparing it to a subtly different question. Day 8, my
> baseline already contained the answer. Day 12, decisions weren't idempotent, so a retried webhook
> would have corrupted the propensity log that everything else rests on.
>
> I only caught them because the numbers had to agree with each other. That's what the harness is
> for.

**Show:** `uv run netlift verify` starting.

> Everything reproduces from a clean clone. No API keys required.

---

## Notes

- **Do not claim live Razorpay or Claude calls** unless the keys are in `.env` at record time.
  Webhook signature verification is real HMAC either way, and worth saying.
- If time runs short, cut §2:35–3:25 to 30 seconds. Never cut the Gates section — it is the
  strongest evidence the harness is real.
