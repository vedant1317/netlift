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


if __name__ == "__main__":
    app()
