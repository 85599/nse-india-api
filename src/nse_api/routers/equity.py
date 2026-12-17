"""Equity quotes, symbol search, charts, ETFs, SGBs, and SME endpoints."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from nse_api.routers import NSEClientDep, RefreshQuery, format_api_response
from nse_api.schemas import APIResponse

router = APIRouter(prefix="/equity", tags=["Equities"])


@router.get("/symbols", summary="List all NSE equity symbols")
async def all_symbols(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_all_symbols(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/search", summary="Autocomplete symbol and company search")
async def search_symbols(
    response: Response,
    client: NSEClientDep,
    q: Annotated[str, Query(min_length=1, description="Symbol or company name fragment")],
    category: Annotated[Literal["all", "equity"], Query()] = "all",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.search(q, category=category, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/quote/{symbol}", summary="Full live equity quote & order book")
async def equity_quote(
    symbol: str,
    response: Response,
    client: NSEClientDep,
    series: Annotated[str, Query(description="Trading series (e.g. EQ, BE, SM)")] = "EQ",
    market_type: Annotated[str, Query(description="NSE market type (default N)")] = "N",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_quote(
        symbol, series=series, market_type=market_type, bypass_cache=refresh
    )
    return format_api_response(data, meta, response)


@router.get("/meta/{symbol}", summary="Company metadata & F&O eligibility")
async def equity_meta(
    symbol: str,
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_equity_meta(symbol, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/chart/{symbol}", summary="Intraday or historical equity price chart")
async def equity_chart(
    symbol: str,
    response: Response,
    client: NSEClientDep,
    period: Annotated[Literal["1D", "1W", "1M", "3M", "6M", "1Y"], Query()] = "1D",
    series: Annotated[str, Query()] = "EQ",
    market_type: Annotated[str, Query()] = "N",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_equity_chart(
        symbol,
        series=series,
        market_type=market_type,
        period=period,
        bypass_cache=refresh,
    )
    return format_api_response(data, meta, response)


@router.get("/etfs", summary="Live Exchange Traded Funds (ETFs)")
async def etfs(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_etfs(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/sgb", summary="Sovereign Gold Bonds (SGB)")
async def sgb(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_sgb(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/sme", summary="NSE Emerge SME stocks")
async def sme(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_sme(bypass_cache=refresh)
    return format_api_response(data, meta, response)
