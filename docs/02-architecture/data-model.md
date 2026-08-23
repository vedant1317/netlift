# Data model

> **DEFERRED to Day 11.** Scheduled for Day 6, but there is no persistence layer yet and there
> should not be one: everything is in-memory pandas, and the decision log's contract already lives
> in [`lld/sim.md`](lld/sim.md). Writing a schema doc for a database that does not exist would be
> fiction. SQLite arrives when the API needs it on Day 11. This stub exists so links resolve and so a cold reader
> is not misled into thinking content is missing by accident.

## Planned contents

- SQLite schema: orders, decisions, propensities, interventions, outcomes
- Every column and why it exists
- **Why propensity is stored at decision time and never recomputed** — recomputation would silently
  invalidate every off-policy estimate

---
See [build status](../03-build/status.md) for what currently exists.
