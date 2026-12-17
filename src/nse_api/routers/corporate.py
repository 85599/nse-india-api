"""Corporate actions, announcements, results, insider trading, circulars, and IPO endpoints."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from nse_api.routers import NSEClientDep, RefreshQuery, format_api_response
from nse_api.schemas import APIResponse

router = APIRouter(prefix="/corporate", tags=["Corporate & IPO"])


@router.get("/actions", summary="Dividends, splits, bonuses & rights")
async def corporate_actions(
    response: Response,
    client: NSEClientDep,
    segment: Annotated[Literal["equities", "sme", "debt", "mf"], Query()] = "equities",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_corporate_actions(segment=segment, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/announcements", summary="Official exchange announcements & filings")
async def corporate_announcements(
    response: Response,
    client: NSEClientDep,
    segment: Annotated[Literal["equities", "sme", "debt", "mf"], Query()] = "equities",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_corporate_announcements(
        segment=segment, bypass_cache=refresh
    )
    return format_api_response(data, meta, response)


@router.get("/board-meetings", summary="Upcoming corporate board meetings")
async def board_meetings(
    response: Response,
    client: NSEClientDep,
    segment: Annotated[Literal["equities", "sme", "debt", "mf"], Query()] = "equities",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_board_meetings(segment=segment, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/financial-results", summary="Corporate quarterly/half-yearly financial results")
async def financial_results(
    response: Response,
    client: NSEClientDep,
    segment: Annotated[Literal["equities", "sme", "debt"], Query()] = "equities",
    period: Annotated[Literal["Quarterly", "Half-Yearly", "Annual"], Query()] = "Quarterly",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_financial_results(
        segment=segment, period=period, bypass_cache=refresh
    )
    return format_api_response(data, meta, response)


@router.get("/insider-trading", summary="SEBI PIT insider trading disclosures")
async def insider_trading(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_insider_trading(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/event-calendar", summary="Corporate event calendar")
async def event_calendar(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_event_calendar(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/circulars", summary="Official NSE exchange circulars")
async def circulars(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_circulars(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/ipo", summary="Current & upcoming IPO issues")
async def current_ipos(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_current_ipos(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/ipo-tracker", summary="IPO performance tracker")
async def ipo_tracker(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_ipo_tracker(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/listings", summary="New NSE equity listings")
async def listings(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_listings(bypass_cache=refresh)
    return format_api_response(data, meta, response)
