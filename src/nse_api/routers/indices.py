"""NSE indices, constituents, advance/decline, and chart endpoints."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from nse_api.routers import NSEClientDep, RefreshQuery, format_api_response
from nse_api.schemas import APIResponse

router = APIRouter(prefix="/indices", tags=["Indices"])


@router.get("", summary="All NSE indices live snapshot")
async def all_indices(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_all_indices(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/list", summary="Categorized index directory")
async def index_list(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_index_list(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/constituents", summary="Constituent stocks for an NSE index")
async def index_constituents(
    response: Response,
    client: NSEClientDep,
    index: Annotated[
        str, Query(description="Index name, e.g. 'NIFTY 50', 'NIFTY BANK'")
    ] = "NIFTY 50",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_index_constituents(index=index, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/advance-decline", summary="Advance/decline ratio for an index")
async def index_advance_decline(
    response: Response,
    client: NSEClientDep,
    index: Annotated[str, Query()] = "NIFTY 50",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_index_advance_decline(index=index, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/chart", summary="Intraday or historical chart for an index")
async def index_chart(
    response: Response,
    client: NSEClientDep,
    index: Annotated[str, Query()] = "NIFTY 50",
    period: Annotated[Literal["1D", "1M", "3M", "6M", "1Y"], Query()] = "1D",
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_index_chart(index=index, period=period, bypass_cache=refresh)
    return format_api_response(data, meta, response)
