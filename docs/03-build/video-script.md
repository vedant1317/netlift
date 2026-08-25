# 5-minute pitch video — shot list

**Every number below reproduces from a clean clone.** Re-verified 2026-08-25, after the
gate audit corrected several figures an earlier cut of this script quoted.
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

## 0:00 – 0:21 · The problem

**Show:** the landing page hero. Ten seconds, not thirty.

> Indian cash-on-delivery loses about a quarter of its orders to RTO — the parcel ships, comes back,
> and the merchant pays freight both ways.
>
> Every product in this market answers the same way: score the order, block the risky ones. Magic
> Checkout, GoKwik, Delhivery, Pragma. **The scoring isn't the problem. The measurement is.**

---

## 0:21 – 1:01 · The claim that depends on nothing

**Show:** `uv run netlift bias-demo` — let acts 1 and 4 land.

> Razorpay's RTO Insights reports "Cost Saved by COD Intelligence", derived from the orders it
> **blocked**. A blocked order never ships. Nobody ever learns what it would have done.
>
> Same policy, blocking more and more. True value peaks at an eleven percent block rate, then falls
> through zero. **The reported number never stops rising.**

**Point at the table.**

> That's not a rounding error. The metric sums non-negative costs over the blocked set, so blocking
> one more order can only increase it. **Its maximum is "block everything."** No interior optimum at
> all — and that follows from the definition, not from my simulator being right about anything.

---

## 1:01 – 1:45 · What that does to a merchant

**Show:** `uv run netlift feedback-loop`. Let the twelve-generation table scroll.

> Twelve retraining cycles, two operators. Same model, same data, same merchant — **the only
> difference is which number is on the screen.**
>
> The one watching the dashboard raises the block rate whenever the number improves. It always
> improves. Eighteen percent to seventy-eight, never once turning back. Reported savings up
> four-point-three times. True value down to minus four hundred and eight thousand.
>
> The one watching an honest ledger settles at two percent and ends up **fourteen times better off.**
>
> **Three hundred and fifty-one thousand rupees, destroyed by which number was on the screen.**

**Pause.**

> *[CUT-A · 10s]* And the honest operator's *reported* savings fall ninety percent. Following the
> industry's number and following the truth are **anti-correlated.**

---

## 1:45 – 2:19 · So measure it honestly

**Show:** `uv run netlift estimators`.

> Can you recover the truth? Yes — if you ship a small, randomised, logged fraction of what you'd
> block. Ten percent, costing about a tenth of what the policy earns.
>
> From that log alone, doubly-robust estimation recovers a false-positive rate of sixty-three point
> eight percent, with an interval, against a true sixty-two point seven.

**Point at the `dm` row.**

> And the direct method — fit on what you observed, predict on what you blocked, what most engineers
> reach for first. Thirty times narrower, and it **does not contain the truth.**

---

## 2:19 – 2:55 · Decide in rupees

**Show:** the dashboard's **Live queue**.

> Risk alone can't tell you to block. This ₹398 order gets blocked at seventeen percent risk; this
> ₹4,526 order ships at thirty.
>
> *[CUT-B · 12s]* Break-even scales with order value while RTO cost stays flat — so break-even
> varies **2.6× more than risk does.** A risk threshold measures along nearly the wrong axis.
>
> Per-order expected value beats a well-tuned threshold by a hundred and ninety-two thousand at thin
> margins. At thirty percent it wins by five thousand against a ceiling of forty-three — **so I'd
> tell a fat-margin merchant this is barely worth installing.**

---

## 2:55 – 3:58 · The part I'd lead with

**Show:** the dashboard's **Gates** tab.

> Every claim got a gate **before** I built it. Five gates. **Two failed, and I kept both.**
>
> The LLM address scorer — the most demo-friendly thing here — moved decision value by an interval
> running from minus four thousand to plus seventeen. **It spans zero.** So it's out of the model,
> and stays only as explainability.
>
> Uplift targeting lost to propensity targeting on a well-chosen channel. *[CUT-C · 9s]* An oracle
> with the true effects wins, so the structure is real and my model can't reach it. I said that
> instead of shipping it.

**Beat.**

> The plan marked two pillars "never cut" and two "cuttable" on day one. **The two cuttable ones are
> exactly the two that failed.**
>
> And a fair baseline there gave me the best finding in the project, which needs no machine learning
> at all: IVR to WhatsApp took the same budget from a hundred and sixteen thousand to three hundred
> and fifty-five. **Three times, for changing a channel.**

---

## 3:58 – 5:22 · What broke

**Show:** `docs/03-build/failures.md`, scrolling. Then the ADR list.

> Sixteen entries. **Every bug that cost me real time was silent and produced plausible numbers.**
> But the one worth your time is the last.

**Beat. Slow down — this is the close.**

> Two failed gates were the thing I was proudest of. So I finally asked whether they'd failed for the
> **right** reason — a gate can fail from a bug as easily as from a real null.
>
> Five defects. **Four weren't in the findings. They were in the machinery that recorded my
> successes.** The statistic deciding four gates wasn't a significance test. A decision I'd published
> and cited as evidence of method was never implemented in the code. The table behind it was
> hardcoded text. And the test enforcing it **could never fail** — it guarded a prefix one character
> off.

**Beat.**

> But here's the one. That ADR ended with a falsification condition, and beside it I'd written:
> *"nothing in the current simulated world can trigger that."* I wrote that as a mark of rigour. It's
> the opposite — a condition nothing can satisfy costs nothing.
>
> So I made it triggerable. **It told me my own diagnosis was wrong.** The verdict held. The reason
> I'd given for it didn't.
>
> I'd been grading myself on whether the *artifact* of rigour existed — never on whether it had
> **teeth.**

---

## 5:22 – 5:31 · Close

**Show:** `uv run netlift verify` starting.

> Nine steps, no API keys, from a clean clone. Every number you've seen — including the ones that
> proved me wrong.

---

## Notes

- **Never cut the Gates section or the audit.** Together they are the only part a competitor cannot
  copy by shipping a nicer chart.
- **Read the timing note before you record.** Full script is **5:31 at 150 wpm** — over the limit.
  Two ways to land it, pick one *before* you start, not halfway through:
  - **Speak at ~165 wpm** (a normal confident pitch pace) → **5:02**. Nothing is cut.
  - **Take CUT-A, CUT-B and CUT-C**, marked inline → removes 31s → **5:00 at 150 wpm.**

  CUT-B is the one to take first: the ₹398-vs-₹4,526 contrast already makes the point visually, so
  the sentence explaining it is the most redundant thing in the script.
- An earlier cut of this script ran **7:26**. If you ad-lib, you will go over. Read it as written.
- Time a dry run of §3:58 before recording — it is the longest single block and the one you will
  most want to slow down for.
- Don't read numbers off the screen twice. Say them once, let the terminal show them.
- Numbers here were re-verified after the gate audit. If you are reading an older cut, it quotes
  figures computed with leaked oracle features — check against the README before trusting any of it.
