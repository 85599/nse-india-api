"""Derivatives, Option Chain (with PCR), active contracts, and OI spurts endpoints."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from nse_api.routers import NSEClientDep, RefreshQuery, format_api_response
from nse_api.schemas import APIResponse

router = APIRouter(prefix="/derivatives", tags=["Derivatives & Option Chain"])


@router.get("/option-chain/{symbol}/contracts", summary="Available expiries & strikes")
async def option_chain_contracts(
    symbol: str,
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_option_chain_contracts(symbol, bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/option-chain/{symbol}", summary="Live Option Chain with PCR summary")
async def option_chain(
    symbol: str,
    response: Response,
    client: NSEClientDep,
    kind: Annotated[
        Literal["Indices", "Equity"],
        Query(
            description=(
                "Use 'Indices' for NIFTY/BANKNIFTY or 'Equity' for stock F&O like RELIANCE."
            )
        ),
    ] = "Indices",
    expiry: Annotated[
        str | None,
        Query(description="Optional expiry date (e.g. 22-Dec-2026). Defaults to nearest expiry."),
    ] = None,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_option_chain(
        symbol, kind=kind, expiry=expiry, bypass_cache=refresh
    )
    return format_api_response(data, meta, response)


@router.get("/active-contracts", summary="Most active calls, puts & futures")
async def active_contracts(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_active_contracts(bypass_cache=refresh)
    return format_api_response(data, meta, response)


@router.get("/oi-spurts", summary="Open Interest (OI) spurts across F&O underlyings")
async def oi_spurts(
    response: Response,
    client: NSEClientDep,
    refresh: RefreshQuery = False,
) -> APIResponse:
    data, meta = await client.get_oi_spurts(bypass_cache=refresh)
    return format_api_response(data, meta, response)
