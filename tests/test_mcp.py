"""Unit tests for the NSE India MCP server tools."""

from __future__ import annotations

import asyncio
import json

import httpx

from nse_api.client import AsyncNSEClient
from nse_api.mcp_server import create_mcp_server


def _mock_client() -> AsyncNSEClient:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/":
            return httpx.Response(200, text="ok")
        if path == "/api/marketStatus":
            return httpx.Response(200, json={"marketState": [{"marketStatus": "Open"}]})
        if path == "/api/NextApi/apiClient/GetQuoteApi":
            return httpx.Response(
                200, json={"equityResponse": [{"priceInfo": {"lastPrice": 1234.5}}]}
            )
        if path == "/api/option-chain-contract-info":
            return httpx.Response(200, json={"expiryDates": ["22-Dec-2026"]})
        if path == "/api/option-chain-v3":
            return httpx.Response(
                200,
                json={
                    "records": {
                        "data": [{"CE": {"openInterest": 100}, "PE": {"openInterest": 150}}]
                    }
                },
            )
        return httpx.Response(404)

    http_client = httpx.AsyncClient(
        base_url="https://www.nseindia.in",
        transport=httpx.MockTransport(handler),
    )
    return AsyncNSEClient(rate_limit_interval=0.0, http_client=http_client)


def test_mcp_lists_expected_tools_and_executes_calls() -> None:
    async def run() -> None:
        client = _mock_client()
        try:
            mcp = create_mcp_server(client=client)
            tools = await mcp.list_tools()
            tool_names = {tool.name for tool in tools}
            assert {
                "get_market_status",
                "get_quote",
                "search_symbol",
                "get_option_chain",
                "get_indices",
                "get_fii_dii",
                "get_corporate_actions",
            }.issubset(tool_names)

            quote_res = await mcp.call_tool("get_quote", {"symbol": "RELIANCE"})
            quote_blocks = quote_res[0] if isinstance(quote_res, tuple) else quote_res
            quote_payload = json.loads(quote_blocks[0].text)
            assert quote_payload["_meta"]["cache_hit"] is False
            assert quote_payload["_meta"]["cache_age_seconds"] == 0.0
            assert quote_payload["data"]["equityResponse"][0]["priceInfo"]["lastPrice"] == 1234.5

            quote_res2 = await mcp.call_tool("get_quote", {"symbol": "RELIANCE"})
            quote_blocks2 = quote_res2[0] if isinstance(quote_res2, tuple) else quote_res2
            quote_payload2 = json.loads(quote_blocks2[0].text)
            assert quote_payload2["_meta"]["cache_hit"] is True
            assert quote_payload2["_meta"]["cache_age_seconds"] >= 0.0

            oc_res = await mcp.call_tool("get_option_chain", {"symbol": "NIFTY"})
            oc_blocks = oc_res[0] if isinstance(oc_res, tuple) else oc_res
            payload = json.loads(oc_blocks[0].text)
            assert payload["data"]["summary"]["pcr_oi"] == 1.5
        finally:
            await client.close()

    asyncio.run(run())
