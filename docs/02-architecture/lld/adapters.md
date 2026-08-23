# LLD — `adapters/`

**Status:** implemented Day 9 · **Research:** [razorpay-integration.md](../../04-operations/razorpay-integration.md)

The boundary between NetLift and Razorpay. Deliberately thin, and deliberately honest about where
it stops.

## What is real and what is not

| Real test-mode calls | Simulated |
|---|---|
| Orders API (`client.order.create`) | Logistics events (dispatch, attempt, delivery, RTO) |
| Payments API | NDR remarks and courier scans |
| Webhooks + HMAC signature verification | Historical outcomes at volume |
| Payment Links (prepaid conversion) | The incumbent risk policy we benchmark against |

**There is no RTO-scoring API to consume.** Razorpay's RTO surface is dashboard-only and read-only
— confirmed by absence across every RTO analytics page. NetLift computes its own score and does not
claim otherwise.

## Files

| File | Responsibility |
|---|---|
| `razorpay.py` | Config, signature verification, order creation, payment links, the webhook path |
| `fixtures.py` | Recorded payloads so the whole path runs and tests without credentials |

## Public contract

```python
@dataclass(frozen=True)
class RazorpayConfig:
    key_id: str; key_secret: str; webhook_secret: str
    @classmethod from_env() -> RazorpayConfig | None      # None when unconfigured
    @property is_test_mode -> bool                        # rzp_test_ prefix

def verify_webhook_signature(raw_body: bytes, signature: str, secret: str) -> bool
def rupees_to_paise(rupees: float) -> int
def paise_to_rupees(paise: int) -> float

@dataclass
class RazorpayAdapter:
    config: RazorpayConfig | None
    @property live -> bool                                # False -> fixtures
    def create_order(order_id, order_value, notes) -> dict
    def create_payment_link(order_id, amount, discount_pct, description) -> dict
    def handle_webhook(raw_body, signature) -> WebhookEvent
```

## Invariants

1. **Live keys are refused, loudly.** A `key_id` not starting with `rzp_test_` raises
   `LiveKeyRefused` at construction. This project creates orders and payment links; pointing it at
   a live account would create real ones. There is no flag to override this.
2. **Signature verification is constant-time** (`hmac.compare_digest`). A naive `==` on an HMAC
   comparison is a timing oracle, and it is one line to avoid.
3. **The raw body is hashed, never a re-serialised dict.** `json.dumps(json.loads(body))` changes
   whitespace and key order, and the signature will not match. The bytes that arrived are the bytes
   that get hashed.
4. **Amounts cross the boundary in paise.** Razorpay takes currency subunits; `order_value` is in
   rupees everywhere inside NetLift. Conversion happens only at this boundary, with explicit
   rounding.
5. **Unverified webhooks are never processed.** Signature failure returns an event with
   `verified=False` and no decision is made. There is no "log a warning and continue" path.
6. **The adapter never decides anything.** It normalises payloads and hands them to `decide/`.
   Business logic on the integration boundary is how integrations become unreplaceable.

## The demo path

```
Razorpay test-mode Order created
        ↓  webhook, signature verified (HMAC-SHA256, X-Razorpay-Signature)
normalise → order_value, customer history, address_text
        ↓
llm/address.py       → deliverability (explainability only, ADR-0007)
models/risk.py       → p(RTO | ship)
decide/policy.py     → per-order EV, action + rupee justification
        ↓              ε-exploration arm, propensity logged HERE
ship | block | Razorpay Payment Link (prepaid conversion)
```

Genuine Razorpay calls at both ends, simulated logistics in the middle. Said exactly this way in the
README and the pitch.

## Working without credentials

`fixtures.py` carries recorded payloads with signatures computed from a fixture secret, so the whole
path — verification included — runs offline. Same discipline as the address scorer's deterministic
fallback, and for the same reason: a demo that depends on a network call is a demo that fails live.

`RazorpayAdapter.live` is `False` when no config is present; `create_order` then returns a
fixture-shaped response instead of calling out.

## Edge cases

| Case | Behaviour |
|---|---|
| No credentials in env | `from_env()` returns `None`; adapter runs on fixtures |
| Live key supplied | `LiveKeyRefused` at construction |
| Signature mismatch | `WebhookEvent(verified=False)`, nothing processed |
| Unknown webhook event type | Normalised with `handled=False`; not an error |
| Amount with sub-paise precision | Rounded half-up at the boundary, once |
| `razorpay` package not installed | Adapter reports not-live rather than raising on import |
