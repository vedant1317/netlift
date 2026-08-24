# What still needs you

Everything else is done or in progress. Nothing here blocks the build — the whole project runs,
tests, and demos with no credentials at all. These are the things I cannot do for you.

Last updated: 2026-09-05 — UI rebuilt, video script current, build complete

---

## 🔴 Must happen before submission

### 1. ✅ ~~Create the public GitHub repo~~ — DONE
[github.com/vedant1317/netlift](https://github.com/vedant1317/netlift)

**Push the latest work** — several commits have landed since:

```bash
cd ~/Developer/netlift && git push
```

### 2. Record the 5-minute pitch video
**Script is ready and current:** [`docs/03-build/video-script.md`](docs/03-build/video-script.md) —
shot by shot, with exact commands, timings and the words to say. Rewritten 2026-09-05 to cover the
landing page, the rebuilt dashboard, and the feedback-loop result (which is now the strongest thing
in the pitch and did not exist when the first script was written).

It includes an honesty table: say "live Razorpay test-mode calls" only because the keys are in
`.env` — and do **not** claim Claude scores the address, because that key is not.

Setup before recording:
```bash
uv sync
npm --prefix web install && npm --prefix web run build
uv run netlift build-artifacts
uv run netlift serve --port 8123 &
```
If you record without the API keys below, **do not claim live Razorpay or Claude calls.** Webhook
signature verification is real HMAC either way and is worth saying.

### 3. Submit the form
- **Name:** NetLift
- **What it solves:** first two sections of the README — the incumbent metric has no interior
  optimum, so optimising it destroys value while reporting improvement.
- **Repo URL:** from step 1.
- **Video:** from step 2.
- **"What broke and how I got out":** [`docs/03-build/failures.md`](docs/03-build/failures.md) has
  11 entries, one per build day. The through-line, if you want one sentence: *every bug that cost
  real time was silent and produced plausible numbers.* Strongest three are Day 2 (calibrated
  against a 30-sample draw that didn't transfer — a miniature version of the problem this project
  criticises), Day 8 (the baseline already contained the answer), Day 12 (decisions weren't
  idempotent, so a retried webhook would have corrupted the propensity log everything rests on).

---

## 🟡 Would materially improve the submission

### 4. ✅ ~~Razorpay test-mode API keys~~ — DONE 2026-09-05
Live and verified. `create_order` and `create_payment_link` make genuine test-mode calls.

**Key rotated 2026-09-05** and verified — the new pair authenticates and the exposed one is out of
`.env`. Worth a glance in the dashboard that only one test key is listed.

*(The original leak was mine: `RazorpayConfig` used the default dataclass repr, which printed the
secret in full. Fixed — secrets now render as `<set>`, with two tests enforcing it.)*

### 5. ~~`ANTHROPIC_API_KEY`~~ — **decided against, 2026-09-05**
You chose not to add one. Nothing is blocked by this:

- The README states plainly that the address scorer ran on its deterministic fallback.
- The Claude *integration* is now tested with a stubbed client — parsing, clamping, tag filtering,
  caching and disk round-trip — so the success path is no longer unexecuted code.
- It changes no conclusion. The scorer failed its gate on **value**, and that stands either way.

If you ever change your mind: add the key and run `uv run netlift score-addresses --n 300`. It adds
a Claude column beside the heuristic and populates the cache.
Then run `uv run netlift address` once. It populates the address cache, so the LLM path becomes
demonstrable *and* reproducible from the committed cache. Same caveat removal as above.

> Note: this does **not** change the project's conclusion. The address scorer failed its
> pre-registered gate on value, and that stands either way — the LLM would just be doing the
> scoring instead of the deterministic fallback.

---

## ⚪ Optional

### 6. Kaggle India logistics dataset → `data/raw/`
Not needed. `data/priors.yaml` already carries the published base rates the simulator calibrates
to, and Day 2 proved they calibrate. This would only let us cross-check the distributions.

---

## Decisions you may want to overrule

- **Two pillars are reported as negative results** (address scorer, uplift targeting). Both failed
  gates I set before building them. I think this is the strongest thing in the submission, but it
  means the demo has less to show. See
  [ADR-0007](docs/02-architecture/adr/0007-drop-address-features-from-the-model.md) and
  [ADR-0008](docs/02-architecture/adr/0008-uplift-fails-its-gate.md).
- **The name is NetLift.** Locked on Day 1; trivially changeable if you dislike it.
- **Target customer is thin-margin merchants.** F3 shows the advantage largely disappears at a 30%
  contribution margin. Stated openly rather than hidden.
