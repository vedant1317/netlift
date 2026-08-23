"""NetLift command line.

Commands are added as each pillar lands. See docs/04-operations/runbook.md for what each
one regenerates.
"""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from netlift import __version__
from netlift.config import get_seed, load_priors

app = typer.Typer(
    add_completion=False,
    help="RTO decisions in rupees, with an honest measurement of their lift.",
)
console = Console()


@app.command()
def version() -> None:
    """Print the version and the active seed."""
    console.print(f"netlift {__version__} (seed={get_seed()})")


@app.command()
def priors() -> None:
    """Show the sourced priors the simulator is calibrated to, with confidence levels."""
    data = load_priors()
    table = Table(title="Empirical priors", show_lines=False)
    table.add_column("Path", style="cyan", no_wrap=True)
    table.add_column("Value", style="white")
    table.add_column("Confidence", style="yellow")

    def walk(node: dict, prefix: str = "") -> None:
        for key, value in node.items():
            if key in {"note", "source", "meta"}:
                continue
            path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                if "value" in value or "low" in value:
                    shown = value.get("value", f"{value.get('low')}–{value.get('high')}")
                    table.add_row(path, str(shown), str(value.get("confidence", "—")))
                else:
                    walk(value, path)

    walk(data)
    console.print(table)
    console.print(
        "\n[dim]Values marked low confidence are ASSUMPTIONs, not sourced data. "
        "See docs/00-problem/market-research.md[/dim]"
    )


@app.command()
def simulate(
    n: int = typer.Option(50_000, help="Number of orders to generate."),
    seed: int | None = typer.Option(None, help="Override NETLIFT_SEED."),
    out: str | None = typer.Option(None, help="Write the population to a parquet file."),
) -> None:
    """Generate a simulated COD order population and validate it against published base rates."""
    from netlift.sim.ground import calibrated_config, validate
    from netlift.sim.world import generate

    with console.status("Calibrating the world to published base rates..."):
        cfg = calibrated_config(seed=seed)
    console.print(
        f"[dim]Solved numerically: beta0={cfg.beta0:.4f}  city_sigma={cfg.city_sigma:.4f}[/dim]"
    )

    with console.status(f"Generating {n:,} orders..."):
        df = generate(n, cfg, seed=seed)

    report = validate(df, cfg)
    table = Table(title=f"Simulated population, n={report.n:,}")
    table.add_column("Property", style="cyan")
    table.add_column("Realised", justify="right")
    table.add_column("Target", style="dim")
    table.add_column("", justify="center")

    all_ok = True
    for name, got, target, ok in report.as_rows(cfg):
        all_ok &= ok
        table.add_row(name, got, target, "[green]OK[/green]" if ok else "[red]FAIL[/red]")
    console.print(table)

    if not all_ok:
        console.print(
            "[red]Validation failed.[/red] The grounding claim does not hold; see ADR-0003."
        )
        raise typer.Exit(code=1)
    console.print("[green]All checks pass.[/green] Marginals match the sourced base rates.")

    if out:
        df.to_parquet(out)
        console.print(f"Wrote {out}")


@app.command()
def incumbent(
    n_live: int = typer.Option(60_000, help="Orders in the live period."),
    n_history: int = typer.Option(40_000, help="Orders in the fully observed history period."),
    block_rate: float = typer.Option(0.18, help="Fraction of orders the incumbent blocks."),
    seed: int | None = typer.Option(None, help="Override NETLIFT_SEED."),
) -> None:
    """Replay the incumbent policy and compare its dashboard metric against the truth."""
    from sklearn.metrics import roc_auc_score

    from netlift.eval.ledger import false_positive_floor, margin_sensitivity, oracle_ledger
    from netlift.eval.naive import all_naive_variants
    from netlift.scenario import build_scenario

    with console.status("Building scenario (history -> fit -> deploy)..."):
        s = build_scenario(
            n_history=n_history, n_live=n_live, block_rate=block_rate, seed=seed
        )
    log = s.log_incumbent
    led = oracle_ledger(log, s.live, s.cfg, "incumbent")

    y = s.live["y_rto__ship_cod"].to_numpy()
    auc = roc_auc_score(y, s.scorer.score(s.live))
    auc_oracle = roc_auc_score(y, s.live["p_rto__ship_cod"])
    console.print(
        f"[dim]Replica scorer AUC {auc:.3f} against an oracle ceiling of {auc_oracle:.3f} "
        f"-- the strawman is a fair one, not a weak one.[/dim]\n"
    )

    ledger = Table(title=f"The four-number ledger  (n={led.n_orders:,}, blocked {led.n_blocked:,})")
    ledger.add_column("", style="cyan")
    ledger.add_column("", justify="right")
    ledger.add_row("Returns genuinely averted", f"{led.returns_averted:,}")
    ledger.add_row("Genuine orders suppressed", f"[red]{led.orders_suppressed:,}[/red]")
    ledger.add_row("False-positive rate", f"[red]{led.false_positive_rate:.1%}[/red]")
    ledger.add_row("Contact spend", f"Rs {led.contact_spend:,.0f}")
    net_style = "green" if led.net_rupees >= 0 else "red"
    ledger.add_row(
        "Net vs shipping everything",
        f"[{net_style}]Rs {led.net_rupees:,.0f}[/{net_style}]",
    )
    console.print(ledger)

    cmp = Table(title="Dashboard metric vs reality")
    cmp.add_column("Metric", style="cyan")
    cmp.add_column("Rupees", justify="right")
    cmp.add_column("What it assumes", style="dim")
    for v in all_naive_variants(log):
        cmp.add_row(v.variant, f"{v.rupees:,.0f}", v.description)
    cmp.add_row(
        "[bold]truth (oracle)[/bold]",
        f"[bold]{led.net_rupees:,.0f}[/bold]",
        "counterfactuals, visible only in simulation",
    )
    console.print(cmp)

    sens = margin_sensitivity(s)
    st = Table(title="The dashboard is invariant to the thing that decides correctness")
    st.add_column("Margin", justify="right")
    st.add_column("Break-even p(RTO)", justify="right")
    st.add_column("True net", justify="right")
    st.add_column("Dashboard says", justify="right", style="yellow")
    for _, r in sens.iterrows():
        style = "green" if r.true_net_rupees >= 0 else "red"
        st.add_row(
            f"{r.margin_rate:.0%}",
            f"{r.breakeven_p_rto:.3f}",
            f"[{style}]{r.true_net_rupees:,.0f}[/{style}]",
            f"{r.dashboard_rupees:,.0f}",
        )
    console.print(st)

    floor = false_positive_floor(s.live)
    ft = Table(title="False positives under a PERFECT risk model (not a model-quality problem)")
    ft.add_column("Block rate", justify="right")
    ft.add_column("Mean p(RTO) of blocked", justify="right")
    ft.add_column("False-positive rate", justify="right", style="red")
    for _, r in floor.iterrows():
        ft.add_row(
            f"{r.block_rate:.0%}",
            f"{r.mean_p_rto_blocked:.3f}",
            f"{r.false_positive_rate:.1%}",
        )
    console.print(ft)
    console.print(
        "\n[dim]Blocking is correct only when p(RTO) exceeds the break-even above. A fixed "
        "risk-bucket rule cannot express that; a per-order EV rule can. That is P1.[/dim]"
    )


if __name__ == "__main__":
    app()
