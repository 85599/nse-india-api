"""Command-line interface for running the NSE India API server or querying data."""

from __future__ import annotations

import json

import typer
import uvicorn

from nse_api.client import NSEClient
from nse_api.config import NSESettings

cli = typer.Typer(
    name="nse-api",
    help="NSE India API server and CLI powered by nseindia.in.",
    no_args_is_help=True,
)


@cli.command()
def serve(
    host: str | None = typer.Option(None, help="Bind host (default from NSE_HOST or 0.0.0.0)"),
    port: int | None = typer.Option(None, help="Bind port (default from NSE_PORT or 8000)"),
    interval: float | None = typer.Option(
        None, help="Minimum delay in seconds between live NSE upstream calls (default 20.0)"
    ),
    reload: bool = typer.Option(False, help="Enable auto-reload for local development"),
) -> None:
    """Start the FastAPI REST server."""
    settings = NSESettings()
    if interval is not None:
        import os

        os.environ["NSE_RATE_LIMIT_INTERVAL"] = str(interval)
    uvicorn.run(
        "nse_api.app:app",
        host=host or settings.host,
        port=port or settings.port,
        reload=reload,
    )


@cli.command()
def quote(symbol: str = typer.Argument(..., help="NSE equity symbol, e.g. RELIANCE")) -> None:
    """Fetch a live equity quote and print formatted JSON."""
    with NSEClient(rate_limit_interval=0.0) as client:
        data = client.get_quote(symbol)
    typer.echo(json.dumps(data, indent=2))


@cli.command("option-chain")
def option_chain(
    symbol: str = typer.Argument(..., help="Index or equity symbol, e.g. NIFTY or RELIANCE"),
    kind: str = typer.Option("Indices", help="'Indices' or 'Equity'"),
    expiry: str | None = typer.Option(None, help="Expiry date (e.g. 22-Dec-2026)"),
) -> None:
    """Fetch live option chain summary and PCR for a symbol."""
    with NSEClient(rate_limit_interval=0.0) as client:
        data = client.get_option_chain(symbol, kind=kind, expiry=expiry)
    summary = data.get("summary", {}) if isinstance(data, dict) else {}
    typer.echo(
        json.dumps(
            {
                "symbol": symbol.upper(),
                "expiry": data.get("resolved_expiry"),
                "summary": summary,
            },
            indent=2,
        )
    )


def main() -> None:
    """Entry point for the ``nse-api`` console script."""
    cli()


if __name__ == "__main__":
    main()
