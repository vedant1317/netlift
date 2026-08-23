# Low-level design index

One document per module. **Written before or alongside the code** — an LLD written afterwards just
describes whatever happened to get built ([ADR-0001](../adr/0001-build-eval-harness-before-model.md)
sets the discipline).

| Module | Doc | Lands |
|---|---|---|
| `sim/` — causal simulator with visible counterfactuals | [sim.md](sim.md) | Day 2 |
| `eval/` — off-policy estimators and the ledger | [eval.md](eval.md) | Day 4 |
| `models/` — risk model and calibration | [models.md](models.md) | Day 6 |
| `decide/` — economics and the EV policy | [decide.md](decide.md) | Day 7 |
| `llm/` — address deliverability scorer | [llm.md](llm.md) | Day 8 |
| `adapters/` — Razorpay test-mode integration | [adapters.md](adapters.md) | Day 9 |
| `uplift/` — T-learner and budget assignment | [uplift.md](uplift.md) | Day 10 |
| `api/` — FastAPI surface | [api.md](api.md) | Day 11 |
| `web/` — dashboard | [web.md](web.md) | Day 11 |
