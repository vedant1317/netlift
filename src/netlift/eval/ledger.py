"""The four-number ledger, and the oracle that computes it exactly.

ORACLE ONLY. `oracle_ledger` reads potential outcomes, so it exists solely inside the simulator,
as the ground truth that off-policy estimators are scored against (ADR-0003). Nothing on the
product path may call it -- production has no counterfactuals, which is the entire problem.

The estimated version, computable from a decision log alone, lands Day 4 in estimators.py.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import pandas as pd

from netlift.sim.policies import realised_value
from netlift.sim.world import WorldConfig


@dataclass(frozen=True)
class Ledger:
    """What a policy actually did to the merchant's bank balance.

    `net_rupees` is measured against shipping everything -- the honest counterfactual for
    "did COD Intelligence earn its keep?".
    """

    policy: str
    n_orders: int
    n_blocked: int
    returns_averted: int
    orders_suppressed: int
    averted_cost_benefit: float
    suppressed_margin_loss: float
    contact_spend: float
    net_rupees: float
    baseline_value: float
    policy_value: float

    @property
    def false_positive_rate(self) -> float:
        """Share of blocked orders that would have been delivered and paid for.

        The number Track 02 asks for by name, and the one the incumbent architecture cannot
        produce at all.
        """
        return self.orders_suppressed / self.n_blocked if self.n_blocked else 0.0

    @property
    def net_per_order(self) -> float:
        return self.net_rupees / self.n_orders if self.n_orders else 0.0


def oracle_ledger(
    log: pd.DataFrame, population: pd.DataFrame, cfg: WorldConfig, policy_name: str
) -> Ledger:
    """Exact ledger, computed from the potential outcomes. Simulation only.

    The baseline is `ship_cod` for every order: what the merchant would have earned with no
    intervention at all.
    """
    pop = population.set_index("order_id").loc[log["order_id"]].reset_index()
    y_if_shipped = pop["y_rto__ship_cod"].to_numpy()
    margin = pop["contribution_margin"].to_numpy()
    rto_cost = pop["rto_cost"].to_numpy()

    baseline_value = float(((1 - y_if_shipped) * margin - y_if_shipped * rto_cost).sum())
    policy_value = float(log["value_realised"].sum())

    blocked = (log["action"] == "block").to_numpy()
    averted = blocked & (y_if_shipped == 1)
    suppressed = blocked & (y_if_shipped == 0)

    return Ledger(
        policy=policy_name,
        n_orders=len(log),
        n_blocked=int(blocked.sum()),
        returns_averted=int(averted.sum()),
        orders_suppressed=int(suppressed.sum()),
        averted_cost_benefit=float(rto_cost[averted].sum()),
        suppressed_margin_loss=float(margin[suppressed].sum()),
        contact_spend=float(log["contact_cost"].sum()),
        net_rupees=policy_value - baseline_value,
        baseline_value=baseline_value,
        policy_value=policy_value,
    )


def ship_all_baseline(population: pd.DataFrame, cfg: WorldConfig) -> float:
    """Value of shipping every order. The reference point for every net figure."""
    import numpy as np

    actions = np.full(len(population), "ship_cod")
    y = population["y_rto__ship_cod"].to_numpy()
    value, _ = realised_value(population, actions, y, cfg)
    return float(value.sum())


def margin_sensitivity(
    scenario, margin_rates: tuple[float, ...] = (0.10, 0.15, 0.20, 0.30, 0.40)
) -> pd.DataFrame:
    """How the true net value moves with contribution margin -- while the dashboard does not.

    This is the honest version of the headline. The *sign* of the incumbent's net value depends
    on the merchant's margin, which is an ASSUMPTION in our priors and varies hugely by catalogue.
    So the claim is not "COD Intelligence loses money". The claim is that the reported metric is
    **invariant to the quantity that decides whether blocking was correct** -- it returns the same
    rupee figure whether the policy earned or destroyed value.
    """
    import numpy as np

    from netlift.eval.naive import naive_blocked_count
    from netlift.sim.policies import log_decisions

    rows = []
    for rate in margin_rates:
        live = scenario.live.copy()
        live["contribution_margin"] = (live["order_value"] * rate).round(2)
        cfg = replace(scenario.cfg, margin_rate=rate)
        log = log_decisions(scenario.incumbent, live, cfg, np.random.default_rng(77))
        led = oracle_ledger(log, live, cfg, "incumbent")
        margin = float(live["contribution_margin"].mean())
        rto = float(live["rto_cost"].mean())
        rows.append(
            {
                "margin_rate": rate,
                "breakeven_p_rto": margin / (margin + rto),
                "true_net_rupees": led.net_rupees,
                "dashboard_rupees": naive_blocked_count(log).rupees,
                "false_positive_rate": led.false_positive_rate,
            }
        )
    return pd.DataFrame(rows)


def false_positive_floor(
    population: pd.DataFrame, block_rates: tuple[float, ...] = (0.05, 0.10, 0.18, 0.30)
) -> pd.DataFrame:
    """False-positive rate under a PERFECT risk model, as a function of how much you block.

    The point of this table: false positives are not a model-quality problem. Even an oracle that
    knows p(RTO) exactly still blocks a majority of good orders at realistic block rates, because
    p(RTO) simply is not close to 1 for most of the population. No amount of extra features or
    training data moves this floor -- only changing the *decision rule* does, which is P1.
    """
    import numpy as np

    y = population["y_rto__ship_cod"].to_numpy()
    p_true = population["p_rto__ship_cod"].to_numpy()
    rows = []
    for rate in block_rates:
        blocked = p_true >= np.quantile(p_true, 1.0 - rate)
        n_blocked = int(blocked.sum())
        rows.append(
            {
                "block_rate": rate,
                "n_blocked": n_blocked,
                "mean_p_rto_blocked": float(p_true[blocked].mean()),
                "false_positive_rate": float((blocked & (y == 0)).sum() / n_blocked),
            }
        )
    return pd.DataFrame(rows)


def block_rate_sweep(
    scenario,
    block_rates: tuple[float, ...] = (0.01, 0.05, 0.11, 0.18, 0.25, 0.35, 0.45),
    margin_rate: float | None = None,
) -> pd.DataFrame:
    """True net value vs the dashboard figure, as the policy blocks more.

    Demonstrates the central proposition: `naive_saving` is a sum of non-negative terms over the
    blocked set, so it is monotone non-decreasing in that set and its argmax is "block everything".
    True value, in contrast, has an interior optimum. A merchant optimising the reported number is
    therefore led past it, without bound.

    Pass `margin_rate` to evaluate in a regime where blocking genuinely earns money -- the
    proposition is most damaging exactly where the policy is otherwise working.
    """
    import numpy as np

    from netlift.eval.naive import naive_blocked_count
    from netlift.sim.policies import IncumbentPolicy, log_decisions

    live = scenario.live.copy()
    cfg = scenario.cfg
    if margin_rate is not None:
        live["contribution_margin"] = (live["order_value"] * margin_rate).round(2)
        cfg = replace(cfg, margin_rate=margin_rate)

    rows = []
    for rate in block_rates:
        policy = IncumbentPolicy.at_block_rate(scenario.scorer, live, float(rate))
        log = log_decisions(policy, live, cfg, np.random.default_rng(77))
        led = oracle_ledger(log, live, cfg, "incumbent")
        rows.append(
            {
                "block_rate": rate,
                "true_net_rupees": led.net_rupees,
                "dashboard_rupees": naive_blocked_count(log).rupees,
                "false_positive_rate": led.false_positive_rate,
            }
        )
    return pd.DataFrame(rows)
