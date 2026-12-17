"""Market-wide overview, breadth, holidays, FII/DII, and deal endpoints."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from nse_api.routers import NSEClientDep, RefreshQuery, format_api_response
from nse_api.schemas import APIResponse

router = APIRouter(prefix="/market", tags=["Market"])


@router.get("/status", summary="Live market status")
async def market_status(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_market_status(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/turnover", summary="Market turnover across segments")
async def market_turnover(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_market_turnover(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/turnover-summary", summary="Detailed market turnover summary")
async def market_turnover_summary(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_market_turnover_summary(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/statistics", summary="Advance/decline, 52W & circuit statistics")
async def market_statistics(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_market_statistics(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/gift-nifty", summary="GIFT Nifty & total market cap")
async def gift_nifty(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_gift_nifty(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/holidays", summary="NSE trading & clearing holiday calendar")
async def holidays(
    response: Response,
    client: NSEClientDep,
    type: Annotated[Literal["trading", "clearing"], Query()] = "trading",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_holidays(holiday_type=type, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/fii-dii", summary="FII/FPI and DII trading activity")
async def fii_dii(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_fii_dii(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/gainers-losers", summary="Top market gainers or losers")
async def gainers_losers(
    response: Response,
    client: NSEClientDep,
    side: Annotated[Literal["gainers", "losers"], Query()] = "gainers",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_gainers_losers(side=side, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/top-ten", summary="Top 10 gainers and losers")
async def top_ten(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_top_ten_stocks(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/most-active", summary="Most active equities by volume or value")
async def most_active(
    response: Response,
    client: NSEClientDep,
    by: Annotated[Literal["volume", "value"], Query()] = "volume",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_most_active(by=by, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/52-week", summary="52-week high or low stocks")
async def fifty_two_week(
    response: Response,
    client: NSEClientDep,
    kind: Annotated[Literal["high", "low"], Query()] = "high",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_52_week_high_low(kind=kind, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/pre-open", summary="Pre-open market status")
async def pre_open(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_pre_open_status(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/large-deals", summary="Bulk deals and short-selling snapshot")
async def large_deals(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_large_deals(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/block-deals", summary="Live block deals")
async def block_deals(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_block_deals(bypass_cache=refresh)
    return format_api_response(data, meta, response)
