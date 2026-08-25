"""The causal simulator: a population of COD orders with every counterfactual visible.

This is the instrument the evaluation harness is validated against. You can only prove an
off-policy estimator unbiased in a world where the truth is observable, and no production
system records what a *blocked* order would have done.

Design contract: docs/02-architecture/lld/sim.md
Structural equations: docs/01-methodology/simulator-dgp.md
Rationale: docs/02-architecture/adr/0003-simulator-with-visible-counterfactuals.md
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import pandas as pd

from netlift.config import get_seed, load_priors

#: Geography is a fixed property of the world, not a per-sample draw. See `city_effects`.
_GEOGRAPHY_SEED = 4242

ACTIONS: tuple[str, ...] = ("block", "ship_cod", "whatsapp", "sms", "ivr", "prepaid_offer")
CONTACT_ACTIONS: tuple[str, ...] = ("whatsapp", "sms", "ivr")

CATEGORIES: tuple[str, ...] = ("apparel", "electronics", "beauty", "home", "accessories")
# Apparel RTO is structurally higher (sizing/fit refusals); electronics lower (considered purchase).
CATEGORY_LOGIT: dict[str, float] = {
    "apparel": 0.30,
    "electronics": -0.25,
    "beauty": 0.05,
    "home": -0.05,
    "accessories": 0.10,
}

ADDRESS_DEFECTS: tuple[str, ...] = (
    "many_symbols",       # documented by Razorpay
    "gibberish",          # documented by Razorpay
    "no_commas",          # documented by Razorpay
    "missing_house_no",   # modelled
    "landmark_only",      # modelled
    "pin_locality_mismatch",  # modelled
)

#: Columns a model must NEVER consume. The simulator knows the answer; handing it over
#: would make every downstream result meaningless. Enforced by test_no_latent_leakage.
LATENT_COLUMNS: frozenset[str] = frozenset(
    {
        "customer_reliability",
        "reachability",
        "address_quality",
        "courier_reliability",
        "is_sleeping_dog",
        "persuadability",
        "city_effect",
        "u_outcome",
        "u_convert",
        "converts_prepaid",
    }
    | {f"p_rto__{a}" for a in ACTIONS}
    | {f"y_rto__{a}" for a in ACTIONS}
)

OBSERVED_COLUMNS: tuple[str, ...] = (
    "city_tier",
    "courier_id",
    "order_value",
    "category",
    "is_new_customer",
    "prior_prepaid_orders",
    "prior_cod_orders",
    "address_defect_count",
    *(f"address_has_{d}" for d in ADDRESS_DEFECTS),
)


class CalibrationError(RuntimeError):
    """Raised when the DGP cannot be calibrated to the published base rates.

    Deliberately fatal. Silently settling for a rate that misses the published figure would
    invalidate the grounding claim the whole project rests on (ADR-0003).
    """


def sigmoid(x: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-x))


def logit(p: np.ndarray | float) -> np.ndarray | float:
    return np.log(p / (1.0 - p))


def _normal_quantile(q: np.ndarray) -> np.ndarray:
    """Inverse standard-normal CDF, via the error function. Avoids a scipy dependency."""
    from math import sqrt

    import numpy as _np

    return sqrt(2.0) * _np.vectorize(_erfinv)(2.0 * q - 1.0)


def _erfinv(x: float) -> float:
    """Winitzki approximation, refined by two Newton steps. Accurate to ~1e-12 here."""
    import math

    a = 0.147
    ln1 = math.log(1.0 - x * x)
    t1 = 2.0 / (math.pi * a) + ln1 / 2.0
    y = math.copysign(math.sqrt(math.sqrt(t1 * t1 - ln1 / a) - t1), x)
    for _ in range(2):
        err = math.erf(y) - x
        y -= err / (2.0 / math.sqrt(math.pi) * math.exp(-y * y))
    return y


def city_effects(cfg: WorldConfig) -> tuple[np.ndarray, np.ndarray]:
    """Per-city latent effect (z) and observable tier. Deterministic, independent of sample seed.

    Cities get evenly spaced normal quantiles rather than random draws. With only ~30 cities, a
    random draw is a 30-sample estimate of the geographic distribution -- calibration solved
    against one such draw does not transfer to the next one, which is exactly the bug this
    replaced (see docs/03-build/failures.md, 2026-08-24).

    Tier is correlated with the effect but deliberately not identical: real tier-3 cities have
    worse RTO on average, yet tier alone must not be a perfect proxy for the latent, or the
    model would be handed the answer.
    """
    n = cfg.n_cities
    q = (np.arange(n) + 0.5) / n
    z = _normal_quantile(q)

    rng = np.random.default_rng(_GEOGRAPHY_SEED)
    jittered = z + cfg.tier_noise * rng.standard_normal(n)
    tier = np.empty(n, dtype=int)
    tier[np.argsort(jittered)] = np.repeat([1, 2, 3], [n - 2 * (n // 3), n // 3, n // 3])
    return z, tier


@dataclass(frozen=True)
class WorldConfig:
    """Structural parameters of the simulated world.

    `beta0` and `city_sigma` are NOT set by hand -- they are solved numerically against the
    published base rates by `netlift.sim.ground.calibrate`. Everything else is either sourced
    from data/priors.yaml or an explicit modelling assumption documented in the DGP.
    """

    # --- solved by calibration ---
    beta0: float = 0.0
    city_sigma: float = 0.0

    # --- structural coefficients (ASSUMPTION; signs are the meaningful part) ---
    beta_cust: float = 2.60      # unreliable customer -> more RTO
    beta_addr: float = 1.70      # poor address -> more RTO
    beta_courier: float = 1.20   # poor courier -> more RTO
    beta_value: float = 0.20     # pricier COD parcel -> mildly more refusal
    beta_new: float = 0.35       # no history -> more RTO

    # --- treatment effects (ASSUMPTION; ordering matches cost ordering) ---
    gamma_whatsapp: float = 0.90
    gamma_sms: float = 1.10
    gamma_ivr: float = 1.80
    delta_sleeping_dog: float = 0.80   # contact INCREASES refusal for this segment
    sleeping_dog_rate: float = 0.08

    #: COUNTERFACTUAL SWEEP KNOB -- the shipped world is 0.0 and stays 0.0.
    #:
    #: At 0.0, sleeping-dog membership is `Bernoulli(sleeping_dog_rate)` drawn independently of
    #: every observable, which is the assumption ADR-0008 rests on and refuses to retune. Above
    #: 0.0 the segment correlates with observables (see `sleeping_dog_propensity`), tracing a
    #: family of ALTERNATIVE worlds for the sensitivity analysis in
    #: `netlift.eval.uplift_boundary`. Units are logits per standard deviation of the observable
    #: signal. Raising this does not overturn ADR-0008; it measures how far from today's world a
    #: merchant would have to be before uplift targeting pays.
    sleeping_dog_observability: float = 0.0

    # --- persuadability weights (ASSUMPTION) ---
    w_defect: float = 0.30
    w_bell: float = 0.35
    w_new: float = 0.15
    w_reach: float = 0.20
    bell_width: float = 0.18

    # --- prepaid conversion ---
    kappa0: float = -2.35
    kappa_reach: float = 1.80
    kappa_discount: float = 3.00
    discount: float = 0.10
    prepaid_rto_rate: float = 0.02   # sourced

    # --- population ---
    n_cities: int = 30
    n_couriers: int = 4
    tier_noise: float = 0.85   # how loosely observable tier tracks the latent city effect
    new_customer_fraction: float = 0.45
    address_defect_prevalence: float = 0.22
    courier_fail_low: float = 0.02
    courier_fail_high: float = 0.09

    # --- economics ---
    value_median: float = 899.0
    value_sigma: float = 0.75
    value_min: float = 199.0
    value_max: float = 14999.0
    margin_rate: float = 0.30
    rto_cost_low: float = 180.0
    rto_cost_high: float = 240.0
    contact_cost: tuple[float, float, float] = (1.0, 2.0, 8.0)  # whatsapp, sms, ivr

    # --- calibration targets (sourced) ---
    target_cod_rto_rate: float = 0.26
    target_city_rate_low: float = 0.18
    target_city_rate_high: float = 0.35

    @classmethod
    def from_priors(cls, priors: dict[str, Any] | None = None) -> WorldConfig:
        """Build a config from data/priors.yaml, so sourced values live in exactly one place."""
        p = priors or load_priors()
        rto = p["rto_rates"]
        econ = p["economics"]
        val = p["order_value"]
        return cls(
            target_cod_rto_rate=float(rto["cod_national_mean"]["value"]),
            target_city_rate_low=float(rto["cod_range"]["low"]),
            target_city_rate_high=float(rto["cod_range"]["high"]),
            prepaid_rto_rate=float(rto["prepaid_mean"]["value"]),
            rto_cost_low=float(econ["rto_cost_total"]["low"]),
            rto_cost_high=float(econ["rto_cost_total"]["high"]),
            margin_rate=float(econ["contribution_margin_rate"]["value"]),
            contact_cost=(
                float(econ["contact_cost"]["whatsapp"]),
                float(econ["contact_cost"]["sms"]),
                float(econ["contact_cost"]["ivr_call"]),
            ),
            value_median=float(val["median"]),
            value_sigma=float(val["sigma"]),
            value_min=float(val["min"]),
            value_max=float(val["max"]),
            new_customer_fraction=float(p["customer"]["new_customer_fraction"]["value"]),
            address_defect_prevalence=float(p["address_quality"]["prevalence_defective"]["value"]),
            courier_fail_low=float(p["courier"]["failed_attempt_rate"]["low"]),
            courier_fail_high=float(p["courier"]["failed_attempt_rate"]["high"]),
        )

    @property
    def gamma(self) -> dict[str, float]:
        return {
            "whatsapp": self.gamma_whatsapp,
            "sms": self.gamma_sms,
            "ivr": self.gamma_ivr,
        }

    @property
    def contact_cost_map(self) -> dict[str, float]:
        return dict(zip(CONTACT_ACTIONS, self.contact_cost, strict=True))

    def with_calibration(self, beta0: float, city_sigma: float) -> WorldConfig:
        return replace(self, beta0=beta0, city_sigma=city_sigma)


#: Observable signal that sleeping-dog membership loads on when
#: `WorldConfig.sleeping_dog_observability > 0`. UNUSED in the shipped world (which sets that to
#: 0.0); these weights only shape the *alternative* worlds swept by `eval/uplift_boundary.py`.
#:
#: The story, stated so it can be argued with: a sleeping dog is someone who has half-forgotten
#: they ordered and whom a confirmation call reminds to refuse. That is an impulse-purchase
#: profile -- new customer, no COD history to speak of, an above-median ticket, in a category
#: bought on impulse and regretted (apparel, beauty) rather than researched (electronics).
SLEEPING_DOG_SIGNAL_WEIGHTS: dict[str, float] = {
    "is_new_customer": 0.90,
    "log1p_prior_cod_orders": -0.70,
    "log_order_value": 0.50,
}
SLEEPING_DOG_CATEGORY_SIGNAL: dict[str, float] = {
    "apparel": 0.50,
    "electronics": -0.60,
    "beauty": 0.20,
    "home": -0.30,
    "accessories": 0.20,
}


def sleeping_dog_signal(
    cfg: WorldConfig,
    is_new: np.ndarray,
    category: np.ndarray,
    prior_cod: np.ndarray,
    value: np.ndarray,
) -> np.ndarray:
    """The standardised observable index sleeping-dog membership loads on at lambda > 0.

    Standardised *within the draw* so that `sleeping_dog_observability` means the same thing --
    logits per standard deviation of signal -- regardless of the population drawn.
    """
    cat_signal = np.array([SLEEPING_DOG_CATEGORY_SIGNAL[c] for c in category], dtype=float)
    w = SLEEPING_DOG_SIGNAL_WEIGHTS
    raw = (
        w["is_new_customer"] * is_new.astype(float)
        + cat_signal
        + w["log1p_prior_cod_orders"] * np.log1p(prior_cod.astype(float))
        + w["log_order_value"] * np.log(value / cfg.value_median)
    )
    sd = float(raw.std())
    if sd == 0.0:
        return np.zeros_like(raw)
    return (raw - raw.mean()) / sd


def _solve_dog_intercept(signal: np.ndarray, lam: float, rate: float) -> float:
    """Intercept `a` with `mean(sigmoid(a + lam * signal)) == rate`. Monotone, so bisection.

    Solving rather than fixing the intercept is the whole point: it holds the MARGINAL sleeping-dog
    rate at `sleeping_dog_rate` while `lam` moves only how *predictable* membership is. Letting the
    marginal drift would change two things at once and make the sweep uninterpretable.
    """
    lo, hi = -40.0, 40.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if float(np.mean(sigmoid(mid + lam * signal))) < rate:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def sleeping_dog_propensity(
    cfg: WorldConfig,
    is_new: np.ndarray,
    category: np.ndarray,
    prior_cod: np.ndarray,
    value: np.ndarray,
) -> np.ndarray:
    """Per-order p(sleeping dog). Constant `sleeping_dog_rate` in the shipped world.

    At `sleeping_dog_observability == 0.0` this is exactly `sleeping_dog_rate` for every order --
    returned as a literal constant, not as `sigmoid(logit(rate))`, so the shipped draw stays
    bit-identical rather than merely close.
    """
    lam = float(cfg.sleeping_dog_observability)
    if lam < 0.0:
        raise ValueError(f"sleeping_dog_observability must be >= 0, got {lam}")
    n = len(is_new)
    if lam == 0.0:
        return np.full(n, cfg.sleeping_dog_rate)
    signal = sleeping_dog_signal(cfg, is_new, category, prior_cod, value)
    a = _solve_dog_intercept(signal, lam, cfg.sleeping_dog_rate)
    return sigmoid(a + lam * signal)


def _draw_sleeping_dogs(
    rng: np.random.Generator,
    cfg: WorldConfig,
    is_new: np.ndarray,
    category: np.ndarray,
    prior_cod: np.ndarray,
    value: np.ndarray,
) -> np.ndarray:
    """Draw the segment, consuming exactly one `rng.random(n)` at every lambda.

    The uniform is drawn FIRST and unconditionally, so the generator's stream position after this
    call does not depend on `sleeping_dog_observability`. At lambda = 0 the comparison is the
    original `rng.random(n) < cfg.sleeping_dog_rate`, character for character in effect, so every
    downstream column of the shipped world is unchanged.
    """
    u = rng.random(len(is_new))
    if float(cfg.sleeping_dog_observability) == 0.0:
        return u < cfg.sleeping_dog_rate
    return u < sleeping_dog_propensity(cfg, is_new, category, prior_cod, value)


def draw_population(n: int, cfg: WorldConfig, rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Draw latents and observables, plus the linear predictor WITHOUT beta0 or the city term.

    Splitting the predictor this way lets `ground.calibrate` solve for beta0 and city_sigma on a
    single draw, rather than regenerating the population for every candidate value.
    """
    # --- customer ---
    reliability = rng.beta(5.0, 2.0, n)
    reachability = rng.beta(4.0, 2.0, n)
    is_new = rng.random(n) < cfg.new_customer_fraction
    # Razorpay documents "lower number of prepaid orders" as a risk reason, so prepaid history
    # must be a genuine observable proxy for the latent -- this is the model's legitimate signal.
    prior_prepaid = np.where(is_new, 0, rng.poisson(4.0 * reliability, n))
    prior_cod = np.where(is_new, 0, rng.poisson(3.0 * (1.2 - reliability), n))

    # --- address ---
    defective = rng.random(n) < cfg.address_defect_prevalence
    defect_count = np.where(defective, 1 + rng.poisson(0.6, n), 0).clip(0, len(ADDRESS_DEFECTS))
    defect_flags = np.zeros((n, len(ADDRESS_DEFECTS)), dtype=bool)
    for i in np.flatnonzero(defective):
        chosen = rng.choice(len(ADDRESS_DEFECTS), size=int(defect_count[i]), replace=False)
        defect_flags[i, chosen] = True
    address_quality = rng.beta(6.0, 2.0, n) * (0.85 ** defect_count)

    # --- courier ---
    courier_id = rng.integers(0, cfg.n_couriers, n)
    fail_rates = np.linspace(cfg.courier_fail_low, cfg.courier_fail_high, cfg.n_couriers)
    courier_reliability = 1.0 - fail_rates[courier_id]

    # --- geography ---
    city = rng.integers(0, cfg.n_cities, n)
    z_by_city, tier_by_city = city_effects(cfg)
    city_z = z_by_city[city]
    city_tier = tier_by_city[city]

    # --- order ---
    value = np.exp(np.log(cfg.value_median) + cfg.value_sigma * rng.standard_normal(n))
    value = value.clip(cfg.value_min, cfg.value_max)
    cat_idx = rng.integers(0, len(CATEGORIES), n)
    category = np.array(CATEGORIES)[cat_idx]
    cat_effect = np.array([CATEGORY_LOGIT[c] for c in CATEGORIES])[cat_idx]

    # --- linear predictor, minus beta0 and the city term ---
    eta_core = (
        cfg.beta_cust * (1.0 - reliability)
        + cfg.beta_addr * (1.0 - address_quality)
        + cfg.beta_courier * (1.0 - courier_reliability)
        + cfg.beta_value * np.log(value / cfg.value_median)
        + cfg.beta_new * is_new.astype(float)
        + cat_effect
    )

    # --- persuadability: peaks for customers genuinely in the balance ---
    bell = np.exp(-((reliability - 0.5) ** 2) / (2.0 * cfg.bell_width**2))
    w_sum = cfg.w_defect + cfg.w_bell + cfg.w_new + cfg.w_reach
    persuadability = (
        cfg.w_defect * defective.astype(float)
        + cfg.w_bell * bell
        + cfg.w_new * is_new.astype(float)
        + cfg.w_reach * reachability
    ) / w_sum

    return {
        "customer_reliability": reliability,
        "reachability": reachability,
        "address_quality": address_quality,
        "courier_reliability": courier_reliability,
        "is_new_customer": is_new,
        "prior_prepaid_orders": prior_prepaid,
        "prior_cod_orders": prior_cod,
        "address_defect_count": defect_count,
        "address_defect_flags": defect_flags,
        "courier_id": courier_id,
        "city": city,
        "city_tier": city_tier,
        "city_z": city_z,
        "order_value": value,
        "category": category,
        "persuadability": persuadability,
        "is_sleeping_dog": _draw_sleeping_dogs(rng, cfg, is_new, category, prior_cod, value),
        "eta_core": eta_core,
        "u_outcome": rng.random(n),
        "u_convert": rng.random(n),
        "rto_cost": rng.uniform(cfg.rto_cost_low, cfg.rto_cost_high, n),
    }


def baseline_p(pop: dict[str, np.ndarray], beta0: float, city_sigma: float) -> np.ndarray:
    """p(RTO | ship as COD) -- the control arm."""
    return sigmoid(beta0 + pop["eta_core"] + city_sigma * pop["city_z"])


def generate(n: int, cfg: WorldConfig | None = None, seed: int | None = None) -> pd.DataFrame:
    """Generate `n` COD orders with all potential outcomes attached.

    The returned frame contains latent columns and potential outcomes. Models must go through
    `feature_frame()`; reading the frame directly is for the evaluation harness only.
    """
    cfg = cfg or WorldConfig.from_priors()
    rng = np.random.default_rng(seed if seed is not None else get_seed())
    pop = draw_population(n, cfg, rng)

    p_ship = baseline_p(pop, cfg.beta0, cfg.city_sigma)
    eta_ship = logit(p_ship)
    u = pop["u_outcome"]

    frame: dict[str, Any] = {
        "order_id": np.arange(n),
        "customer_id": np.arange(n),  # one order per customer in v1; no repeat dynamics
        "city": pop["city"],
        "city_tier": pop["city_tier"],
        "courier_id": pop["courier_id"],
        "order_value": pop["order_value"].round(2),
        "category": pop["category"],
        "is_new_customer": pop["is_new_customer"],
        "prior_prepaid_orders": pop["prior_prepaid_orders"],
        "prior_cod_orders": pop["prior_cod_orders"],
        "address_defect_count": pop["address_defect_count"],
        "contribution_margin": (pop["order_value"] * cfg.margin_rate).round(2),
        "rto_cost": pop["rto_cost"].round(2),
        # latents
        "customer_reliability": pop["customer_reliability"],
        "reachability": pop["reachability"],
        "address_quality": pop["address_quality"],
        "courier_reliability": pop["courier_reliability"],
        "is_sleeping_dog": pop["is_sleeping_dog"],
        "persuadability": pop["persuadability"],
        "city_effect": cfg.city_sigma * pop["city_z"],
        "u_outcome": u,
        "u_convert": pop["u_convert"],
    }
    for i, d in enumerate(ADDRESS_DEFECTS):
        frame[f"address_has_{d}"] = pop["address_defect_flags"][:, i]

    # --- potential outcomes, coupled through the single shared uniform `u` ---
    # block: nothing ships, so no RTO can occur. y_rto__ship_cod stays recorded -- that column
    # is the quantity the incumbent "cost saved" metric assumes it knows and does not.
    frame["p_rto__block"] = np.zeros(n)
    frame["p_rto__ship_cod"] = p_ship

    # Sleeping dogs get no persuasion benefit at all -- being contacted only reminds them they
    # no longer want the parcel. The harm scales with how intrusive the channel is, so an IVR
    # call hurts more than a WhatsApp message. This segment is why uplift beats propensity
    # targeting: it is invisible to a model that only ranks risk.
    dog = pop["is_sleeping_dog"].astype(float)
    for action, gamma in cfg.gamma.items():
        intrusiveness = gamma / cfg.gamma_ivr
        eta_a = (
            eta_ship
            - gamma * pop["persuadability"] * (1.0 - dog)
            + cfg.delta_sleeping_dog * intrusiveness * dog
        )
        frame[f"p_rto__{action}"] = sigmoid(eta_a)

    p_convert = sigmoid(
        cfg.kappa0 + cfg.kappa_reach * pop["reachability"] + cfg.kappa_discount * cfg.discount
    )
    converts = pop["u_convert"] < p_convert
    frame["converts_prepaid"] = converts
    # Converted -> prepaid base rate. Not converted -> ships as COD, unchanged.
    frame["p_rto__prepaid_offer"] = np.where(converts, cfg.prepaid_rto_rate, p_ship)

    for action in ACTIONS:
        frame[f"y_rto__{action}"] = (u < frame[f"p_rto__{action}"]).astype(int)

    out = pd.DataFrame(frame)
    # Free-text addresses, generated FROM the defect flags so the LLM scorer can be graded
    # against what was actually wrong. Imported lazily to keep sim.address's dependency on
    # this module one-directional.
    from netlift.sim.address import add_address_text

    return add_address_text(out, seed=seed if seed is not None else get_seed())


def feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    """The ONLY sanctioned path from simulator output into a model.

    Returns observed columns only. Latents and potential outcomes are the answer key; a model
    that reads them is measuring nothing.
    """
    missing = [c for c in OBSERVED_COLUMNS if c not in df.columns]
    if missing:
        raise KeyError(f"frame is missing observed columns: {missing}")
    return df.loc[:, list(OBSERVED_COLUMNS)].copy()
