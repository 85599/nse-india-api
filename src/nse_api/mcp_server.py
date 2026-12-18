"""Model Context Protocol (MCP) server exposing live NSE India market data tools."""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from typing import Any, Literal

from mcp.server.fastmcp import Context, FastMCP

from nse_api.client import AsyncNSEClient
from nse_api.config import NSESettings
from nse_api.ratelimit import FetchMetadata


def _mcp_payload(data: Any, meta: FetchMetadata) -> dict[str, Any]:
    """Attach freshness and rate-limit metadata so AI agents know exact quote age."""
    return {
        "_meta": {
            "cache_hit": meta.cache_hit,
            "cache_age_seconds": round(meta.cache_age_seconds, 2),
            "expires_in": round(meta.expires_in, 2),
            "waited_seconds": round(meta.waited_seconds, 3),
            "rate_limit_interval": meta.rate_limit_interval,
        },
        "data": data,
    }


@asynccontextmanager
async def _mcp_lifespan(_: FastMCP[dict[str, Any]]):
    settings = NSESettings()
    client = AsyncNSEClient(settings=settings)
    try:
        yield {"client": client}
    finally:
        await client.close()


def create_mcp_server(client: AsyncNSEClient | None = None) -> FastMCP[Any]:
    """Create a FastMCP server backed by AsyncNSEClient (20s rate-limit + TTL cache)."""
    mcp = FastMCP(
        name="nse-india-api",
        instructions=(
            "Live NSE India (nseindia.in) stock market data tools with built-in "
            "20-second upstream rate-limit pacing, TTL caching, and _meta freshness telemetry."
        ),
        lifespan=None if client is not None else _mcp_lifespan,
    )

    def _get_client(ctx: Context[Any, Any, Any]) -> AsyncNSEClient:
        if client is not None:
            return client
        return ctx.request_context.lifespan_context["client"]

    @mcp.tool()
    async def get_market_status(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        """Get live NSE market status across Capital, Currency, Commodity & Debt segments."""
        data, meta = await _get_client(ctx).get_market_status()
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_quote(
        symbol: str,
        ctx: Context[Any, Any, Any],
        series: str = "EQ",
    ) -> dict[str, Any]:
        """Get live NSE equity quote, price info, trade info, and order book for a symbol."""
        data, meta = await _get_client(ctx).get_quote(symbol, series=series)
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def search_symbol(
        query: str,
        ctx: Context[Any, Any, Any],
        category: Literal["all", "equity"] = "all",
    ) -> dict[str, Any]:
        """Search NSE symbols and company names (autocomplete)."""
        data, meta = await _get_client(ctx).search(query, category=category)
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_option_chain(
        symbol: str,
        ctx: Context[Any, Any, Any],
        kind: Literal["Indices", "Equity"] = "Indices",
        expiry: str | None = None,
    ) -> dict[str, Any]:
        """Get live NSE option chain with OI, IV, and computed PCR summary."""
        data, meta = await _get_client(ctx).get_option_chain(symbol, kind=kind, expiry=expiry)
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_indices(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        """Get live snapshot of all NSE indices (NIFTY 50, BANKNIFTY, sectoral indices)."""
        data, meta = await _get_client(ctx).get_all_indices()
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_index_constituents(
        ctx: Context[Any, Any, Any],
        index: str = "NIFTY 50",
    ) -> dict[str, Any]:
        """Get constituent stocks and live prices for an NSE index such as 'NIFTY 50'."""
        data, meta = await _get_client(ctx).get_index_constituents(index=index)
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_gainers_losers(
        ctx: Context[Any, Any, Any],
        side: Literal["gainers", "losers"] = "gainers",
    ) -> dict[str, Any]:
        """Get top NSE market gainers or losers."""
        data, meta = await _get_client(ctx).get_gainers_losers(side=side)
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_fii_dii(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        """Get latest FII/FPI and DII institutional trading activity."""
        data, meta = await _get_client(ctx).get_fii_dii()
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_oi_spurts(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        """Get live Open Interest (OI) spurts across F&O underlyings."""
        data, meta = await _get_client(ctx).get_oi_spurts()
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_market_statistics(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        """Get advance/decline counts, 52-week highs/lows, and circuit hit counts."""
        data, meta = await _get_client(ctx).get_market_statistics()
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_corporate_actions(
        ctx: Context[Any, Any, Any],
        segment: Literal["equities", "sme", "debt", "mf"] = "equities",
    ) -> dict[str, Any]:
        """Get corporate actions (dividends, stock splits, bonuses, rights issues)."""
        data, meta = await _get_client(ctx).get_corporate_actions(segment=segment)
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_current_ipos(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        """Get current and upcoming NSE IPO issues."""
        data, meta = await _get_client(ctx).get_current_ipos()
        return _mcp_payload(data, meta)

    @mcp.tool()
    async def get_holidays(
        ctx: Context[Any, Any, Any],
        holiday_type: Literal["trading", "clearing"] = "trading",
    ) -> dict[str, Any]:
        """Get NSE trading or clearing holiday calendar."""
        data, meta = await _get_client(ctx).get_holidays(holiday_type=holiday_type)
        return _mcp_payload(data, meta)

    return mcp


def run_mcp(
    transport: Literal["stdio", "sse", "streamable-http"] = "stdio",
    *,
    host: str = "127.0.0.1",
    port: int = 8001,
) -> None:
    """Start the NSE India MCP server over stdio, SSE, or streamable HTTP."""
    server = create_mcp_server()
    server.settings.host = host
    server.settings.port = port
    server.run(transport=transport)


def main() -> None:
    """Entry point for the ``nse-api-mcp`` console script."""
    parser = argparse.ArgumentParser(description="NSE India MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="MCP transport protocol (default: stdio)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP/SSE bind host")
    parser.add_argument("--port", type=int, default=8001, help="HTTP/SSE bind port")
    args = parser.parse_args()
    run_mcp(transport=args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
