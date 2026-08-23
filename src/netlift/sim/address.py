"""Synthesising free-text Indian addresses from the simulator's defect flags.

The simulator has always carried `address_defect_count` and per-defect booleans, but no text.
The LLM scorer needs prose, because prose is the whole reason an LLM is the right tool here:
Indian addresses are landmark-navigated natural language, not structured fields.

The defect flags are the ground truth. Text is generated FROM them, so the scorer can be graded
against what was actually wrong -- which is the only way to know whether it works.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from netlift.sim.world import ADDRESS_DEFECTS

# Deliberately generic components. No real businesses or residents.
BUILDINGS = (
    "Shanti Apartments", "Green View CHS", "Sai Residency", "Krishna Towers",
    "Ganga Nivas", "Sunrise Heights", "Om Sai Complex", "Silver Oak Society",
)
STREETS = (
    "MG Road", "Station Road", "Gandhi Marg", "Nehru Nagar Main Rd",
    "Link Road", "Church Street", "Market Road", "Ring Road",
)
LANDMARKS = (
    "opp Shiv Mandir", "nr Gupta General Store", "behind SBI ATM",
    "next to Sharma Medical", "opp bus depot", "nr water tank",
    "above Reliance Fresh", "beside municipal school",
)
#: Locality is paired to its real city and PIN prefix. Drawing them independently made EVERY
#: address internally inconsistent, which would have made the pin_locality_mismatch defect
#: indistinguishable from the baseline and quietly destroyed the label the scorer is graded on.
CITIES: tuple[tuple[str, int, tuple[str, ...]], ...] = (
    ("Mumbai", 400, ("Andheri East", "Bandra West", "Powai", "Chembur")),
    ("Delhi", 110, ("Vasant Kunj", "Rajouri Garden", "Dwarka Sector 12", "Saket")),
    ("Bengaluru", 560, ("Jayanagar", "Indiranagar", "Whitefield", "HSR Layout")),
    ("Pune", 411, ("Kothrud", "Viman Nagar", "Hadapsar", "Baner")),
    ("Kolkata", 700, ("Salt Lake", "Ballygunge", "Behala", "New Town")),
    ("Hyderabad", 500, ("Banjara Hills", "Gachibowli", "Kukatpally", "Begumpet")),
    ("Ahmedabad", 380, ("Navrangpura", "Satellite", "Maninagar", "Bopal")),
    ("Lucknow", 226, ("Gomti Nagar", "Aliganj", "Hazratganj", "Indira Nagar")),
)
GIBBERISH = ("asdf", "xyz", "qwerty", "test test", "ghghg", "aaaa", "nnn")
SYMBOL_RUNS = ("#", "//", "--", "**", "@@", "~", "&&")


def _pick(rng: np.random.Generator, options: tuple) -> str:
    return options[int(rng.integers(0, len(options)))]


def synthesise(row: pd.Series, rng: np.random.Generator) -> str:
    """One address string, consistent with that order's defect flags."""
    has = {d: bool(row.get(f"address_has_{d}", False)) for d in ADDRESS_DEFECTS}
    city, pin_prefix, localities = CITIES[int(rng.integers(0, len(CITIES)))]

    parts: list[str] = []

    if not has["missing_house_no"]:
        flat = int(rng.integers(1, 40))
        floor = int(rng.integers(1, 12))
        parts.append(f"Flat {flat}0{floor}" if rng.random() < 0.5 else f"{flat}/{floor}")
    parts.append(_pick(rng, BUILDINGS))

    # A landmark-only address gives no street at all -- geocoders fail on exactly these.
    if has["landmark_only"]:
        parts.append(_pick(rng, LANDMARKS))
    else:
        parts.append(_pick(rng, STREETS))
        if rng.random() < 0.45:
            parts.append(_pick(rng, LANDMARKS))

    parts.append(_pick(rng, localities))
    parts.append(city)

    if has["gibberish"]:
        parts.insert(int(rng.integers(0, len(parts))), _pick(rng, GIBBERISH))

    text = ", ".join(parts)

    if has["many_symbols"]:
        for _ in range(int(rng.integers(2, 5))):
            pos = int(rng.integers(0, len(text)))
            text = text[:pos] + _pick(rng, SYMBOL_RUNS) + text[pos:]

    # A mismatched PIN passes format validation and still misroutes the parcel.
    if has["pin_locality_mismatch"]:
        others = tuple(c for c in CITIES if c[1] != pin_prefix)
        pin_city = others[int(rng.integers(0, len(others)))][1]
    else:
        pin_city = pin_prefix
    text = f"{text} - {pin_city}{int(rng.integers(0, 100)):02d}{int(rng.integers(0, 10))}"

    if has["no_commas"]:
        text = text.replace(",", " ")

    return text


def add_address_text(df: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Attach `address_text` to a generated population, consistent with its defect flags."""
    rng = np.random.default_rng(seed + 8080)
    out = df.copy()
    out["address_text"] = [synthesise(row, rng) for _, row in out.iterrows()]
    return out
