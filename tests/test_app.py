"""FastAPI endpoint integration tests."""

from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from nse_api.app import create_app
from nse_api.client import AsyncNSEClient
from nse_api.config import NSESettings


def _make_test_app(*, api_key: str = "") -> TestClient:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/":
            return httpx.Response(200, text="ok")
        if path == "/api/marketStatus":
            return httpx.Response(200, json={"marketState": [{"marketStatus": "Open"}]})
        if path == "/api/allIndices":
            return httpx.Response(200, json={"data": [{"index": "NIFTY 50", "last": 25500.0}]})
        if path == "/api/NextApi/globalSearch/all":
            return httpx.Response(200, json={"data": [{"symbol": "RELIANCE"}]})
        if path == "/api/NextApi/apiClient/GetQuoteApi":
            return httpx.Response(
                200, json={"equityResponse": [{"priceInfo": {"lastPrice": 1233.5}}]}
            )
        if path == "/api/option-chain-contract-info":
            return httpx.Response(
                200,
                json={"expiryDates": ["22-Dec-2026"], "strikePrice": ["25500"]},
            )
        if path == "/api/option-chain-v3":
            return httpx.Response(
                200,
                json={
                    "records": {
                        "data": [{"CE": {"openInterest": 100}, "PE": {"openInterest": 120}}]
                    }
                },
            )
        if path == "/api/corporates-corporateActions":
            return httpx.Response(200, json=[{"symbol": "INFY", "subject": "Dividend"}])
        return httpx.Response(404, json={"error": "unknown"})

    http_client = httpx.AsyncClient(
        base_url="https://www.nseindia.in",
        transport=httpx.MockTransport(handler),
    )
    settings = NSESettings(rate_limit_interval=0.0, cache_ttl=30.0, api_key=api_key)
    nse_client = AsyncNSEClient(settings=settings, http_client=http_client)
    app = create_app(settings=settings, client=nse_client)
    return TestClient(app)


def test_root_and_health_endpoints() -> None:
    with _make_test_app() as client:
        r_root = client.get("/")
        assert r_root.status_code == 200
        assert r_root.json()["rate_limit_interval_seconds"] == 0.0

        r_health = client.get("/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "healthy"


def test_market_equity_indices_derivatives_and_corporate_routes() -> None:
    with _make_test_app() as client:
        r1 = client.get("/api/v1/market/status")
        assert r1.status_code == 200
        assert r1.headers["X-Cache"] == "MISS"
        assert r1.json()["data"]["marketState"][0]["marketStatus"] == "Open"

        r1_cached = client.get("/api/v1/market/status")
        assert r1_cached.status_code == 200
        assert r1_cached.headers["X-Cache"] == "HIT"

        r_idx = client.get("/api/v1/indices")
        assert r_idx.status_code == 200
        assert r_idx.json()["data"]["data"][0]["index"] == "NIFTY 50"

        r_quote = client.get("/api/v1/equity/quote/RELIANCE")
        assert r_quote.status_code == 200
        assert r_quote.json()["data"]["equityResponse"][0]["priceInfo"]["lastPrice"] == 1233.5

        r_search = client.get("/api/v1/equity/search?q=reliance")
        assert r_search.status_code == 200
        assert r_search.json()["data"]["data"][0]["symbol"] == "RELIANCE"

        r_oc = client.get("/api/v1/derivatives/option-chain/NIFTY")
        assert r_oc.status_code == 200
        assert r_oc.json()["data"]["summary"]["pcr_oi"] == 1.2

        r_ca = client.get("/api/v1/corporate/actions")
        assert r_ca.status_code == 200
        assert r_ca.json()["data"][0]["symbol"] == "INFY"


def test_optional_api_key_auth_and_cache_clear() -> None:
    with _make_test_app(api_key="secret123") as client:
        unauth = client.get("/api/v1/market/status")
        assert unauth.status_code == 401

        auth = client.get("/api/v1/market/status", headers={"X-API-Key": "secret123"})
        assert auth.status_code == 200

        stats = client.get("/api/v1/cache/stats", headers={"X-API-Key": "secret123"})
        assert stats.status_code == 200
        assert stats.json()["stats"]["active_cached_keys"] >= 1

        cleared = client.post("/api/v1/cache/clear", headers={"X-API-Key": "secret123"})
        assert cleared.status_code == 200
        assert cleared.json()["cleared_entries"] >= 1
