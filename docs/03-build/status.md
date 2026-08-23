# Build status — THE RESUME POINT

> **Rewrite this file at the end of every working session. Do not append to it.**
> History lives in [`decisions-log.md`](decisions-log.md) and [`failures.md`](failures.md).

- **Last updated:** 2026-08-29, end of Day 7
- **Days elapsed:** 7 of 14 · **Deadline:** 2026-09-05
- **Overall:** 🟢 on schedule. **All three falsification conditions now answered.**

## Where we are

The decision engine works and **F3 is answered** — the last open falsification condition, and the
one that could have gone against us.

Net rupees vs shipping everything, five worlds, held out, bucket threshold tuned on a validation
split with "never block" in its search space:

| Margin | Tuned bucket | NetLift EV | After exploration | Oracle EV | Verdict |
|---:|---:|---:|---:|---:|---|
| 10% | −₹20,699 | **+₹194,638** | +₹174,434 | +₹333,694 | **EV wins, 4.2σ** |
| 20% | −₹4,610 | **+₹29,639** | +₹25,474 | +₹108,815 | **EV wins, 4.3σ** |
| 30% | −₹2,178 | +₹4,833 | +₹3,919 | +₹43,135 | tie, 1.2σ |

**Read the narrow version, not the top row.** EV's advantage shrinks as margins rise — at a fat
margin almost nothing should be blocked and both policies converge on shipping everything. NetLift
is worth most to thin-margin merchants; a 30%-margin merchant should probably not run it at all.

**The mechanism is the better slide than the win.** Break-even spans 0.111–0.594 across orders while
the model's risk score spans only 0.154–0.342 — break-even varies **2.6× more than risk does**,
because it tracks order value while RTO cost stays flat. A threshold on risk cannot see the variable
that dominates the decision. That is why the bucket bar is worth roughly zero: not badly tuned,
measuring along nearly the wrong axis.

NetLift captures 58% / 27% / 11% of the oracle's available lift. The remainder is model quality, not
the decision rule.

## Falsification conditions — all answered

| | Condition | Status |
|---|---|---|
| **F1** | Naive metric roughly right in some regime | **Not falsified.** Minimum overstatement 6.9× at a 1% block rate |
| **F2** | Estimators cannot recover ground truth | **Not falsified.** IPS/SNIPS/DR cover at ε ∈ {2,5,10,20}% |
| **F3** | EV doesn't beat a tuned bucket threshold | **Not falsified at thin margins; tie at 30%** |

## Done and verified

| Item | Verified by |
|---|---|
| **Days 1–6** — simulator, incumbent, estimators, money slide, risk model, calibration | 72 tests |
| `decide/economics.py` — per-order break-even | 14 more tests |
| `decide/policy.py` — `EVPolicy`, `BucketPolicy`, `ShipAll`, `OracleEVPolicy` | — |
| `decide/tuning.py` — honest bucket bar (tail grid + never-block + validation split) | `test_tuner_selects_on_a_held_out_split` |
| `eval/compare.py` — the five-arm F3 comparison | `test_f3_ev_beats_a_tuned_bucket_threshold` |
| Identical risk → opposite decisions across order value | `test_identical_risk_gives_opposite_decisions` |
| Break-even varies more than risk | `test_breakeven_varies_more_than_risk` |
| Exploration cost charged, never netted out | `test_exploration_costs_real_money` |
| ADR-0006: ε=10%, costing 10.4–18.9% of the gain | measured |
| `netlift decide` CLI | manual run |
| **86 tests pass (~2 min), ruff clean** | `uv run pytest` |

## In flight

Nothing mid-edit. Day 7 closed cleanly. Phase B is effectively done a day early — Days 8–9 are the
LLM address scorer and the Razorpay adapter.

## Next — Day 8 (30 Aug): LLM address scorer (P1.5)

**Docs first:** `lld/llm.md` — prompt versioning, output schema, fallback behaviour.

Then `src/netlift/llm/address.py`:

1. Generate free-text Indian addresses in the simulator from the existing defect flags — the
   simulator currently has `address_defect_count` and flags but **no text**. That comes first.
2. LLM scores deliverability + tags specific defects, returning structured output.
3. Cache by address hash; **deterministic heuristic fallback** so the demo cannot fail on an API
   blip. The fallback must produce sensible scores on its own, not be a stub.
4. Feed the score into `RiskModel` as a feature and measure whether it actually helps.

**Honesty gate, decided in advance:** if the LLM feature does not improve held-out AUC or decision
value, it stays in the demo as an explainability component and is **dropped from the model's feature
set**, and the writeup says so ([ADR-0002 reversal condition](../02-architecture/adr/0002-llm-scope-address-parsing-only.md)).

## Known-broken / rough edges

- Model AUC **0.588** held-out on shipped orders vs the incumbent replica's 0.608 on the full
  population. Different evaluation sets (shipped-only is range-restricted) — reconcile before the
  pitch or drop the comparison.
- ₹5–10 contact cost and "one action per RTO risk type" remain **UNVERIFIED**, barred from the pitch.
- `netlift priors` still skips nested values without a `value`/`low` key.
- `block_rate_sweep` and `margin_sensitivity` hardcode rng seed 77.
- Contact/intervention actions exist in the simulator but no policy selects them — P2, Day 10.
- Test suite ~2 min; `-m slow` adds several more. Watch it.
- [Q9](../05-future/open-questions.md): does the no-recalibration result reverse for thin-margin
  merchants? Note this now interacts with F3 — thin margins are exactly where NetLift is worth most.

## Verify current state in one command

```bash
uv sync && uv run pytest && uv run netlift bias-demo && uv run netlift decide
```

Expect 86 passing tests.

## Schedule check

| Phase | Days | Status |
|---|---|---|
| A — Instrument before model | 23–27 Aug | ✅ complete |
| B — Decision engine | 28–31 Aug | 🟢 core done Day 7; 8–9 are LLM + Razorpay |
| C — Uplift + surface | 1–3 Sep | ⚪ not started |
| D — Ship | 4–5 Sep | ⚪ not started |

## Blocked on the human (not on code)

- [ ] `ANTHROPIC_API_KEY` → `.env`. **Needed tomorrow (Day 8)**; deterministic fallback exists, so
      not blocking, but the LLM path cannot be demonstrated without it.
- [ ] Razorpay **test-mode** API keys → `.env`. Needed Day 9.
- [ ] Kaggle logistics dataset → `data/raw/`. Optional; priors already calibrate.
- [ ] Create the public GitHub repo and push.
