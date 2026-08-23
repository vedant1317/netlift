# What still needs you

Everything else is done or in progress. Nothing here blocks the build — the whole project runs,
tests, and demos with no credentials at all. These are the things I cannot do for you.

Last updated: Day 11 (2026-09-02)

---

## 🔴 Must happen before submission

### 1. Create the public GitHub repo and push
The repo URL is a **submission field**. Currently local-only at `~/Developer/netlift`, 11 commits.

```bash
cd ~/Developer/netlift
gh repo create netlift --public --source=. --remote=origin --push
```

### 2. Record the 5-minute pitch video
I'll have a shot-by-shot script with exact commands and timings ready by Day 13
(`docs/03-build/video-script.md`). Every number in it is reproducible from a clean clone.

### 3. Submit the form
Fields: name (**NetLift**) · what it solves · repo URL · 5-min video · "what broke and how I got
out" (draw from `docs/03-build/failures.md` — 10 entries, one per build day).

---

## 🟡 Would materially improve the submission

### 4. Razorpay **test-mode** API keys → `.env`
Dashboard → Account & Settings → API Keys, with the mode toggle on **Test**. The `rzp_test_`
prefix is the check — live keys are refused in code, deliberately.

```
RAZORPAY_KEY_ID=rzp_test_xxxxxxxx
RAZORPAY_KEY_SECRET=xxxxxxxx
RAZORPAY_WEBHOOK_SECRET=xxxxxxxx
```

The adapter is finished and would light up immediately. Right now the README honestly says the
live path has never been called. **~5 minutes of your time removes that caveat.**

### 5. `ANTHROPIC_API_KEY` → `.env`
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
