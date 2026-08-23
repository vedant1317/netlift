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


if __name__ == "__main__":
    app()
