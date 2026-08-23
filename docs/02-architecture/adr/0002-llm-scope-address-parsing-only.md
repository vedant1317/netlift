# ADR-0002 — Scope the LLM to address deliverability, and promote it above uplift

- **Date:** 2026-08-23
- **Status:** Accepted
- **Deciders:** Vedant (solo)

## Context

This is an **AI buildathon**. The core of NetLift is causal inference and gradient boosting — which
is legitimately ML, and Track 02 explicitly invites "risk and ML minded builders". But the original
priority ordering placed both LLM components (address scoring, root-cause attribution) last, as P3.

Combined with the cut lines, that produced a specific failure mode: the *first* thing cut under
schedule pressure would leave an AI buildathon entry containing no LLM at all.

Separately, LLMs are frequently bolted onto risk products as decoration — a chat interface over a
dashboard, or a "summarise this order" button. That is worse than no LLM: it signals the builder
reached for the technology rather than the problem.

The question is therefore not *whether* to use an LLM but *where an LLM is actually the right tool*.

## Options considered

1. **No LLM.** Defensible on the merits — the thesis stands without one. Risky at an AI buildathon,
   and forfeits a real gap.
2. **LLM as an explanation layer** over decisions ("why was this order blocked?"). Cheap, demos
   well, and is exactly the decoration described above. The EV output already produces a rupee
   justification deterministically; an LLM would only make it less trustworthy.
3. **LLM as the risk model.** Wrong tool. Tabular gradient boosting beats an LLM on this, is
   calibratable, and is orders of magnitude cheaper per order.
4. **LLM confined to free-text address understanding** (deliverability scoring + defect tagging),
   promoted to P1.5 so it survives the first round of cuts.

## Decision

**Option 4.** The LLM handles free-text Indian address parsing, deliverability scoring, and defect
tagging, producing structured features consumed by the risk model. It is priority **P1.5** — above
uplift (P2), below the decision engine (P1). Root-cause attribution stays P3 and remains the first
component cut.

Rationale for this being genuinely the right tool: Indian addresses are semi-structured natural
language prose (*"nr Shiv Mandir, opp Gupta General Store, bldg 4, 3rd flr"*) with landmark-based
navigation, inconsistent transliteration, and no reliable field structure. Regex and postal-code
lookups fail on exactly the addresses that matter. This is natural-language understanding of messy
human text — the thing LLMs are for. It is also a documented market gap
([gap 5](../../00-problem/gap-analysis.md)): Razorpay's own risk reasons cite address defects, while
no address verification appears in the Magic Checkout feature set.

## Consequences

**Positive**
- The LLM earns its place on the merits; the "why is there an LLM here?" question has a real answer.
- Survives the first cut, so the entry always contains an LLM component.
- Attacks a genuine gap rather than adding a surface.

**Negative**
- Adds an external API dependency to the demo path. **Mitigated:** aggressive caching keyed by
  address hash, plus a deterministic heuristic fallback (symbol density, token count, landmark
  markers, PIN validity) so the demo cannot fail on an API blip. The fallback is not a stub — it
  must produce sensible scores on its own.
- Cost per order is non-trivial at scale. Out of scope for a demo; noted in the roadmap as a batch/
  distil-to-small-model problem.
- Pushes uplift (P2) later, increasing the chance it gets cut. Accepted — uplift is the more
  expensive component and the harder one to demonstrate in a five-minute video.

## Reversal condition

If the address scorer does not measurably improve the risk model on held-out data, it stays in the
demo as a *feature-extraction and explainability* component but is dropped from the model's feature
set, and we say so openly in the evaluation writeup. A feature that does not help is not smuggled in.
