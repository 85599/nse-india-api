"""Unit tests for AsyncNSEClient using httpx.MockTransport."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from nse_api.client import AsyncNSEClient
from nse_api.exceptions import NSESymbolNotFoundError, NSEUpstreamError


def _mock_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url="https://www.nseindia.in",
        transport=httpx.MockTransport(handler),
    )


def test_client_fetches_quote_and_caches() -> None:
    requests_seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request.url.path)
        if request.url.path == "/":
            return httpx.Response(200, text="ok")
        if request.url.path == "/api/NextApi/apiClient/GetQuoteApi":
            assert request.url.params["symbol"] == "RELIANCE"
            assert request.url.params["functionName"] == "getSymbolData"
            return httpx.Response(
                200,
                json={"equityResponse": [{"priceInfo": {"lastPrice": 1234.5}}]},
            )
        return httpx.Response(404, json={"error": "not found"})

    async def run() -> None:
        async with AsyncNSEClient(
            rate_limit_interval=0.0,
            cache_ttl=60.0,
            http_client=_mock_client(handler),
        ) as client:
            data1, meta1 = await client.get_quote("reliance")
            data2, meta2 = await client.get_quote("RELIANCE")
            assert data1["equityResponse"][0]["priceInfo"]["lastPrice"] == 1234.5
            assert data2 == data1
            assert meta1.cache_hit is False
            assert meta2.cache_hit is True
            assert requests_seen.count("/api/NextApi/apiClient/GetQuoteApi") == 1

    asyncio.run(run())


def test_option_chain_auto_resolves_expiry_and_computes_pcr() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return httpx.Response(200, text="ok")
        if request.url.path == "/api/option-chain-contract-info":
            return httpx.Response(
                200,
                json={"expiryDates": ["22-Dec-2026", "29-Dec-2026"], "strikePrice": ["25500"]},
            )
        if request.url.path == "/api/option-chain-v3":
            assert request.url.params["expiry"] == "22-Dec-2026"
            assert request.url.params["type"] == "Indices"
            return httpx.Response(
                200,
                json={
                    "records": {
                        "data": [
                            {
                                "strikePrice": 25500,
                                "CE": {"openInterest": 1000, "totalTradedVolume": 200},
                                "PE": {"openInterest": 1500, "totalTradedVolume": 400},
                            }
                        ]
                    }
                },
            )
        return httpx.Response(404)

    async def run() -> None:
        async with AsyncNSEClient(
            rate_limit_interval=0.0,
            http_client=_mock_client(handler),
        ) as client:
            data, _ = await client.get_option_chain("nifty")
            assert data["resolved_expiry"] == "22-Dec-2026"
            assert data["summary"]["pcr_oi"] == 1.5
            assert data["summary"]["pcr_volume"] == 2.0
            assert data["summary"]["strikes_count"] == 1

    asyncio.run(run())


def test_empty_symbol_raises_not_found() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="ok")

    async def run() -> None:
        async with AsyncNSEClient(
            rate_limit_interval=0.0,
            http_client=_mock_client(handler),
        ) as client:
            with pytest.raises(NSESymbolNotFoundError):
                await client.get_quote("   ")

    asyncio.run(run())


def test_upstream_500_raises_upstream_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return httpx.Response(200, text="ok")
        return httpx.Response(503, text="service unavailable")

    async def run() -> None:
        async with AsyncNSEClient(
            rate_limit_interval=0.0,
            http_client=_mock_client(handler),
        ) as client:
            with pytest.raises(NSEUpstreamError) as exc:
                await client.get_market_status()
            assert exc.value.status_code == 503

    asyncio.run(run())
