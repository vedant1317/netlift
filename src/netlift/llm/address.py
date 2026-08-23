"""Scoring the deliverability of free-text Indian addresses.

The one place in this project where an LLM is genuinely the right tool: Indian addresses are
landmark-navigated prose with no reliable field structure, and regex fails on exactly the ones
that matter. Everything else here is tabular, where gradient boosting wins.

Contract and honesty gate: docs/02-architecture/lld/llm.md
Scope rationale: docs/02-architecture/adr/0002-llm-scope-address-parsing-only.md
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd

from netlift.config import PROJECT_ROOT  # also loads .env on import

#: Part of the cache key. Bump on ANY prompt edit -- a stale cache after a prompt change is a
#: silent correctness bug, and the kind nobody notices.
PROMPT_VERSION = "v1"

MODEL = "claude-opus-5"
CACHE_PATH = PROJECT_ROOT / "data" / "processed" / "address_cache.json"

DEFECT_TAGS: tuple[str, ...] = (
    "many_symbols",
    "gibberish",
    "no_commas",
    "missing_house_no",
    "landmark_only",
    "pin_locality_mismatch",
)

#: Numeric columns the risk model may consume. `address_text` itself never reaches a model.
ADDRESS_FEATURES: tuple[str, ...] = (
    "addr_deliverability",
    "addr_has_house_number",
    "addr_has_street",
    "addr_landmark_only",
    "addr_defect_count",
    "addr_symbol_ratio",
    "addr_token_count",
)

SYSTEM_PROMPT = """\
You assess whether an Indian delivery address is complete enough for a courier to find, \
first attempt, without phoning the customer.

Indian addresses are landmark-navigated prose rather than structured fields. Treat as NORMAL: \
landmark references ("opp Shiv Mandir", "nr Gupta General Store"), society and building names, \
abbreviations, and regional spelling variation. None of these are defects.

Judge only what would actually cause a failed delivery:
- no house, flat, or door number
- no street AND no usable landmark, so there is nothing to navigate by
- gibberish or filler text where a real component should be
- symbol runs that corrupt the readable text
- a PIN code inconsistent with the stated city
- so little detail that the address could match many buildings

Score deliverability from 0 (undeliverable without a call) to 1 (unambiguous). Be strict about \
missing navigation, and tolerant of informal phrasing -- most real Indian addresses are informal \
and perfectly deliverable."""


@dataclass(frozen=True)
class AddressAssessment:
    deliverability: float
    defects: tuple[str, ...]
    has_house_number: bool
    has_street: bool
    landmark_only: bool
    source: Literal["llm", "heuristic"]

    def as_features(self, text: str) -> dict[str, float]:
        symbols = sum(1 for c in text if c in "#/*@~&-") / max(len(text), 1)
        return {
            "addr_deliverability": self.deliverability,
            "addr_has_house_number": float(self.has_house_number),
            "addr_has_street": float(self.has_street),
            "addr_landmark_only": float(self.landmark_only),
            "addr_defect_count": float(len(self.defects)),
            "addr_symbol_ratio": symbols,
            "addr_token_count": float(len(text.split())),
        }


# --- the deterministic fallback -------------------------------------------------------------

HOUSE_RE = re.compile(r"\b(flat|plot|door|h\.?no|shop)\b|\b\d+\s*/\s*\d+\b|\b\d{1,4}[a-z]?\b", re.I)
STREET_RE = re.compile(r"\b(road|rd|marg|street|st|lane|gali|cross|highway|path)\b", re.I)
LANDMARK_RE = re.compile(r"\b(opp|opposite|nr|near|behind|beside|next to|above|below)\b", re.I)
PIN_RE = re.compile(r"\b(\d{6})\b")
GIBBERISH_RE = re.compile(r"\b(asdf|qwerty|xyz|test\s+test|(\w)\2{2,})\b", re.I)

#: First three PIN digits by city, for the mismatch check. Same source as the generator, which is
#: precisely why detection accuracy against it is a plumbing check and not evidence of quality.
CITY_PIN_PREFIX = {
    "mumbai": "400", "delhi": "110", "bengaluru": "560", "pune": "411",
    "kolkata": "700", "hyderabad": "500", "ahmedabad": "380", "lucknow": "226",
}


def heuristic_assess(text: str) -> AddressAssessment:
    """A real scorer, not a stub.

    This runs whenever the API is unavailable, which in a live demo is the moment that matters.
    It has to produce sensible values on its own.
    """
    if not text or not text.strip():
        return AddressAssessment(0.0, ("missing_house_no",), False, False, False, "heuristic")

    defects: list[str] = []
    has_house = bool(HOUSE_RE.search(text.split(",")[0] if "," in text else text[:40]))
    has_street = bool(STREET_RE.search(text))
    has_landmark = bool(LANDMARK_RE.search(text))

    if not has_house:
        defects.append("missing_house_no")
    if not has_street and has_landmark:
        defects.append("landmark_only")
    if GIBBERISH_RE.search(text):
        defects.append("gibberish")

    symbol_ratio = sum(1 for c in text if c in "#/*@~&") / max(len(text), 1)
    if symbol_ratio > 0.03:
        defects.append("many_symbols")
    if "," not in text:
        defects.append("no_commas")

    pin = PIN_RE.search(text)
    if pin:
        lowered = text.lower()
        for city, prefix in CITY_PIN_PREFIX.items():
            if city in lowered and not pin.group(1).startswith(prefix):
                defects.append("pin_locality_mismatch")
                break

    # Weighted because the defects are not equally fatal: no house number or nothing to navigate
    # by means a phone call, while a missing comma is cosmetic.
    penalty = (
        0.35 * ("missing_house_no" in defects)
        + 0.25 * ("landmark_only" in defects)
        + 0.20 * ("gibberish" in defects)
        + 0.15 * ("many_symbols" in defects)
        + 0.15 * ("pin_locality_mismatch" in defects)
        + 0.03 * ("no_commas" in defects)
    )
    return AddressAssessment(
        deliverability=round(max(0.0, 1.0 - penalty), 4),
        defects=tuple(defects),
        has_house_number=has_house,
        has_street=has_street,
        landmark_only=not has_street and has_landmark,
        source="heuristic",
    )


# --- the LLM path ---------------------------------------------------------------------------


def _cache_key(text: str) -> str:
    return hashlib.sha256(f"{PROMPT_VERSION}|{MODEL}|{text}".encode()).hexdigest()[:24]


class LLMAddressScorer:
    """Claude-backed scorer with a disk cache and a hard fallback guarantee.

    Any failure -- missing key, timeout, malformed output, import error -- degrades to
    `heuristic_assess` for that address. The demo cannot break on an API blip.
    """

    def __init__(self, cache_path: Path | None = None, enabled: bool | None = None) -> None:
        self.cache_path = cache_path or CACHE_PATH
        self.cache: dict[str, dict] = self._load_cache()
        self._client = None
        self.enabled = self._detect_availability() if enabled is None else enabled
        self.llm_calls = 0
        self.fallbacks = 0

    def _load_cache(self) -> dict[str, dict]:
        try:
            return json.loads(self.cache_path.read_text())
        except (OSError, json.JSONDecodeError):
            return {}  # a corrupt cache is rebuilt, never fatal

    def save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self.cache, indent=0, sort_keys=True))

    def _detect_availability(self) -> bool:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            return False
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return False
        return True

    def _get_client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic()
        return self._client

    def assess(self, text: str) -> AddressAssessment:
        key = _cache_key(text)
        if key in self.cache:
            cached = self.cache[key]
            return AddressAssessment(
                deliverability=cached["deliverability"],
                defects=tuple(cached["defects"]),
                has_house_number=cached["has_house_number"],
                has_street=cached["has_street"],
                landmark_only=cached["landmark_only"],
                source="llm",
            )
        if not self.enabled:
            self.fallbacks += 1
            return heuristic_assess(text)

        try:
            from pydantic import BaseModel

            class Assessment(BaseModel):
                deliverability: float
                defects: list[str]
                has_house_number: bool
                has_street: bool
                landmark_only: bool

            response = self._get_client().messages.parse(
                model=MODEL,
                max_tokens=1024,
                system=[
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        # The system prompt is identical for every address; cache the prefix.
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": f"Address:\n{text}"}],
                output_format=Assessment,
            )
            parsed = response.parsed_output
            result = AddressAssessment(
                deliverability=float(min(max(parsed.deliverability, 0.0), 1.0)),
                defects=tuple(d for d in parsed.defects if d in DEFECT_TAGS),
                has_house_number=bool(parsed.has_house_number),
                has_street=bool(parsed.has_street),
                landmark_only=bool(parsed.landmark_only),
                source="llm",
            )
        except Exception:
            # Deliberately broad: no API failure mode may reach the decision path.
            self.fallbacks += 1
            return heuristic_assess(text)

        self.llm_calls += 1
        self.cache[key] = {
            "deliverability": result.deliverability,
            "defects": list(result.defects),
            "has_house_number": result.has_house_number,
            "has_street": result.has_street,
            "landmark_only": result.landmark_only,
        }
        return result


def score_addresses(
    texts: pd.Series | list[str], use_llm: bool = True, scorer: LLMAddressScorer | None = None
) -> pd.DataFrame:
    """Numeric address features for a batch of addresses."""
    items = list(texts)
    engine = scorer or LLMAddressScorer(enabled=None if use_llm else False)
    rows = [engine.assess(t).as_features(t) for t in items]
    if engine.llm_calls:
        engine.save_cache()
    return pd.DataFrame(rows, columns=list(ADDRESS_FEATURES))
