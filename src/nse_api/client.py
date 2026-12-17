"""Async and sync Python clients for live NSE India (nseindia.in) data."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlencode

import httpx

from nse_api.config import NSESettings
from nse_api.exceptions import NSESymbolNotFoundError, NSEUpstreamError
from nse_api.ratelimit import FetchMetadata, RateLimitedCache

DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.in/",
}


def _normalize_symbol(symbol: str) -> str:
    cleaned = symbol.strip().upper()
    if not cleaned:
        raise NSESymbolNotFoundError("Symbol cannot be empty.")
    return cleaned


def _compute_option_chain_summary(payload: dict[str, Any]) -> dict[str, Any]:
    """Derive Put-Call Ratio and aggregate Open Interest from an option-chain payload."""
    records = payload.get("records") if isinstance(payload, dict) else None
    rows = records.get("data", []) if isinstance(records, dict) else []
    total_ce_oi = 0
    total_pe_oi = 0
    total_ce_vol = 0
    total_pe_vol = 0

    for row in rows:
        if not isinstance(row, dict):
            continue
        ce = row.get("CE") or {}
        pe = row.get("PE") or {}
        total_ce_oi += int(ce.get("openInterest") or 0)
        total_pe_oi += int(pe.get("openInterest") or 0)
        total_ce_vol += int(ce.get("totalTradedVolume") or 0)
        total_pe_vol += int(pe.get("totalTradedVolume") or 0)

    pcr_oi = round(total_pe_oi / total_ce_oi, 4) if total_ce_oi > 0 else None
    pcr_vol = round(total_pe_vol / total_ce_vol, 4) if total_ce_vol > 0 else None
    return {
        "total_ce_oi": total_ce_oi,
        "total_pe_oi": total_pe_oi,
        "total_ce_volume": total_ce_vol,
        "total_pe_volume": total_pe_vol,
        "pcr_oi": pcr_oi,
        "pcr_volume": pcr_vol,
        "strikes_count": len(rows),
    }


class AsyncNSEClient:
    """Asynchronous client for NSE India (nseindia.in) with 20s rate limiting and caching."""

    def __init__(
        self,
        settings: NSESettings | None = None,
        *,
        rate_limit_interval: float | None = None,
        cache_ttl: float | None = None,
        static_cache_ttl: float | None = None,
        queue_requests: bool | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings or NSESettings()
        self.base_url = self.settings.base_url.rstrip("/")
        self.static_cache_ttl = (
            float(static_cache_ttl)
            if static_cache_ttl is not None
            else self.settings.static_cache_ttl
        )
        interval = (
            float(rate_limit_interval)
            if rate_limit_interval is not None
            else self.settings.rate_limit_interval
        )
        ttl = float(cache_ttl) if cache_ttl is not None else self.settings.cache_ttl
        queue = (
            queue_requests if queue_requests is not None else self.settings.queue_requests
        )

        self.cache = RateLimitedCache(
            min_interval=interval,
            default_ttl=ttl,
            queue_requests=queue,
        )
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(
            base_url=self.base_url,
            headers=DEFAULT_HEADERS,
            follow_redirects=True,
            timeout=self.settings.request_timeout,
        )
        self._session_warmed_at: float | None = None
        self._session_lock = asyncio.Lock()

    async def __aenter__(self) -> AsyncNSEClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the underlying HTTP client if owned by this instance."""
        if self._owns_client:
            await self._client.aclose()

    async def _ensure_session(self, *, force: bool = False) -> None:
        """Warm up cookies from nseindia.in homepage when needed."""
        now = time.monotonic()
        if (
            not force
            and self._session_warmed_at is not None
            and (now - self._session_warmed_at) < 300.0
        ):
            return

        async with self._session_lock:
            now = time.monotonic()
            if (
                not force
                and self._session_warmed_at is not None
                and (now - self._session_warmed_at) < 300.0
            ):
                return
            try:
                await self._client.get("/")
                self._session_warmed_at = time.monotonic()
            except httpx.HTTPError:
                # Proceed to actual endpoint call; retry logic handles hard failures.
                pass

    @staticmethod
    def _build_cache_key(path: str, params: Mapping[str, Any] | None = None) -> str:
        if not params:
            return path
        ordered = sorted((str(k), str(v)) for k, v in params.items() if v is not None)
        return f"{path}?{urlencode(ordered)}"

    async def _fetch_raw(
        self,
        path: str,
        params: Mapping[str, Any] | None = None,
    ) -> Any:
        await self._ensure_session()
        last_error: Exception | None = None

        for attempt in range(self.settings.max_retries + 1):
            try:
                response = await self._client.get(path, params=params)
                if response.status_code in (401, 403) and attempt < self.settings.max_retries:
                    await self._ensure_session(force=True)
                    continue
                if response.status_code >= 400:
                    raise NSEUpstreamError(
                        f"Upstream NSE error {response.status_code} for {path}",
                        status_code=response.status_code,
                        endpoint=path,
                    )
                try:
                    return response.json()
                except ValueError as exc:
                    raise NSEUpstreamError(
                        f"Upstream NSE returned non-JSON response for {path}",
                        status_code=response.status_code,
                        endpoint=path,
                    ) from exc
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt >= self.settings.max_retries:
                    break
                await asyncio.sleep(0.5 * (attempt + 1))

        raise NSEUpstreamError(
            f"Failed to fetch {path}: {last_error}",
            endpoint=path,
        ) from last_error

    async def request(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        ttl: float | None = None,
        bypass_cache: bool = False,
    ) -> tuple[Any, FetchMetadata]:
        """Fetch an NSE endpoint with rate-limit pacing and TTL caching."""
        clean_params = (
            {k: v for k, v in params.items() if v is not None} if params else None
        )
        key = self._build_cache_key(path, clean_params)
        return await self.cache.get_or_fetch(
            key,
            lambda: self._fetch_raw(path, clean_params),
            ttl=ttl,
            bypass_cache=bypass_cache,
        )

    # ------------------------------------------------------------------
    # Market Overview & Breadth
    # ------------------------------------------------------------------

    async def get_market_status(self, *, bypass_cache: bool = False) -> tuple[Any, FetchMetadata]:
        """Return live market status across Capital, Currency, Commodity & Debt segments."""
        return await self.request("/api/marketStatus", bypass_cache=bypass_cache)

    async def get_market_turnover(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return market turnover across segments."""
        return await self.request("/api/market-turnover", bypass_cache=bypass_cache)

    async def get_market_turnover_summary(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return NextApi market turnover summary."""
        return await self.request(
            "/api/NextApi/apiClient",
            params={"functionName": "getMarketTurnoverSummary"},
            bypass_cache=bypass_cache,
        )

    async def get_market_statistics(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return 52-week high/low counts, circuit hits, and market advance/decline stats."""
        return await self.request(
            "/api/NextApi/apiClient",
            params={"functionName": "getMarketStatistics"},
            bypass_cache=bypass_cache,
        )

    async def get_gift_nifty(self, *, bypass_cache: bool = False) -> tuple[Any, FetchMetadata]:
        """Return GIFT Nifty snapshot and total NSE market capitalization."""
        return await self.request(
            "/api/NextApi/apiClient",
            params={"functionName": "getGiftNifty"},
            bypass_cache=bypass_cache,
        )

    async def get_holidays(
        self, holiday_type: str = "trading", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return NSE trading or clearing holiday calendar."""
        return await self.request(
            "/api/holiday-master",
            params={"type": holiday_type},
            ttl=self.static_cache_ttl,
            bypass_cache=bypass_cache,
        )

    async def get_fii_dii(self, *, bypass_cache: bool = False) -> tuple[Any, FetchMetadata]:
        """Return latest FII/FPI and DII trading activity."""
        return await self.request("/api/fiidiiTradeReact", bypass_cache=bypass_cache)

    async def get_gainers_losers(
        self, side: str = "gainers", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return top gainers or losers ('gainers' or 'loosers')."""
        nse_side = "loosers" if side.lower() in ("losers", "loosers") else "gainers"
        return await self.request(
            "/api/live-analysis-variations",
            params={"index": nse_side},
            bypass_cache=bypass_cache,
        )

    async def get_top_ten_stocks(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return top 10 gainers and losers summary."""
        return await self.request(
            "/api/NextApi/apiClient/GetQuoteApi",
            params={"functionName": "getTopTenStock"},
            bypass_cache=bypass_cache,
        )

    async def get_most_active(
        self, by: str = "volume", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return most active securities by 'volume' or 'value'."""
        metric = "value" if by.lower() == "value" else "volume"
        return await self.request(
            "/api/live-analysis-most-active-securities",
            params={"index": metric},
            bypass_cache=bypass_cache,
        )

    async def get_52_week_high_low(
        self, kind: str = "high", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return stocks hitting 52-week 'high' or 'low'."""
        direction = "low" if kind.lower() == "low" else "high"
        return await self.request(
            "/api/live-analysis-52Week",
            params={"index": direction},
            bypass_cache=bypass_cache,
        )

    async def get_pre_open_status(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return pre-open session status."""
        return await self.request(
            "/api/NextApi/apiClient/GetQuoteApi",
            params={"functionName": "getPreOpenMarketStatus"},
            bypass_cache=bypass_cache,
        )

    async def get_large_deals(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return bulk, block, and short-selling deal snapshots."""
        return await self.request(
            "/api/snapshot-capital-market-largedeal", bypass_cache=bypass_cache
        )

    async def get_block_deals(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return live block deals session data."""
        return await self.request(
            "/api/NextApi/apiClient/marketWatchApi",
            params={"functionName": "getBlockDealsData"},
            bypass_cache=bypass_cache,
        )

    # ------------------------------------------------------------------
    # Equities, Search, ETFs, SGBs & SME
    # ------------------------------------------------------------------

    async def get_all_symbols(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return all NSE equity symbols."""
        return await self.request(
            "/api/master-quote", ttl=self.static_cache_ttl, bypass_cache=bypass_cache
        )

    async def search(
        self, query: str, category: str = "all", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Autocomplete search for equities, indices, and derivatives."""
        cleaned = query.strip().lower()
        if not cleaned:
            raise NSESymbolNotFoundError("Search query cannot be empty.")
        safe_category = category.strip().lower() or "all"
        return await self.request(
            f"/api/NextApi/globalSearch/{safe_category}",
            params={"symbol": cleaned},
            bypass_cache=bypass_cache,
        )

    async def get_quote(
        self,
        symbol: str,
        series: str = "EQ",
        market_type: str = "N",
        *,
        bypass_cache: bool = False,
    ) -> tuple[Any, FetchMetadata]:
        """Return complete live quote (orderBook, priceInfo, tradeInfo, metaData, secInfo)."""
        sym = _normalize_symbol(symbol)
        return await self.request(
            "/api/NextApi/apiClient/GetQuoteApi",
            params={
                "functionName": "getSymbolData",
                "marketType": market_type.upper(),
                "series": series.upper(),
                "symbol": sym,
            },
            bypass_cache=bypass_cache,
        )

    async def get_equity_meta(
        self, symbol: str, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return company metadata, active series, ISIN, and F&O eligibility."""
        sym = _normalize_symbol(symbol)
        return await self.request(
            "/api/NextApi/apiClient/GetQuoteApi",
            params={"functionName": "getMetaData", "symbol": sym},
            ttl=self.static_cache_ttl,
            bypass_cache=bypass_cache,
        )

    async def get_equity_chart(
        self,
        symbol: str,
        *,
        series: str = "EQ",
        market_type: str = "N",
        period: str = "1D",
        bypass_cache: bool = False,
    ) -> tuple[Any, FetchMetadata]:
        """Return intraday or multi-period chart data for an equity symbol."""
        sym = _normalize_symbol(symbol)
        identifier = f"{sym}{series.upper()}{market_type.upper()}"
        return await self.request(
            "/api/NextApi/apiClient/marketWatchApi",
            params={
                "functionName": "getSymbolgraphData",
                "identifier": identifier,
                "flag": period.upper(),
            },
            bypass_cache=bypass_cache,
        )

    async def get_etfs(self, *, bypass_cache: bool = False) -> tuple[Any, FetchMetadata]:
        """Return live Exchange Traded Funds (ETF) market data."""
        return await self.request("/api/etf", bypass_cache=bypass_cache)

    async def get_sgb(self, *, bypass_cache: bool = False) -> tuple[Any, FetchMetadata]:
        """Return Sovereign Gold Bonds (SGB) live market data."""
        return await self.request(
            "/api/NextApi/apiClient/marketWatchApi",
            params={"functionName": "getSGBData"},
            bypass_cache=bypass_cache,
        )

    async def get_sme(self, *, bypass_cache: bool = False) -> tuple[Any, FetchMetadata]:
        """Return NSE Emerge SME market data."""
        return await self.request(
            "/api/NextApi/apiClient/marketWatchApi",
            params={"functionName": "getSmeData"},
            bypass_cache=bypass_cache,
        )

    # ------------------------------------------------------------------
    # Indices
    # ------------------------------------------------------------------

    async def get_all_indices(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return live prices and advances/declines for all NSE indices."""
        return await self.request("/api/allIndices", bypass_cache=bypass_cache)

    async def get_index_list(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return categorized directory of NSE index names."""
        return await self.request(
            "/api/NextApi/apiClient/marketWatchApi",
            params={"functionName": "getIndexList"},
            ttl=self.static_cache_ttl,
            bypass_cache=bypass_cache,
        )

    async def get_index_constituents(
        self, index: str = "NIFTY 50", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return constituent stocks and live quotes for a given NSE index."""
        return await self.request(
            "/api/equity-stock-indices",
            params={"index": index.strip().upper()},
            bypass_cache=bypass_cache,
        )

    async def get_index_advance_decline(
        self, index: str = "NIFTY 50", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return advances, declines, and unchanged count for an index."""
        return await self.request(
            "/api/equity-stockIndices-adu",
            params={"index": index.strip().upper()},
            bypass_cache=bypass_cache,
        )

    async def get_index_chart(
        self, index: str = "NIFTY 50", period: str = "1D", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return intraday or historical chart series for an NSE index."""
        return await self.request(
            "/api/NextApi/apiClient/indexTrackerApi",
            params={
                "functionName": "getIndexChart",
                "index": index.strip().upper(),
                "flag": period.upper(),
            },
            bypass_cache=bypass_cache,
        )

    # ------------------------------------------------------------------
    # Derivatives & Option Chain
    # ------------------------------------------------------------------

    async def get_option_chain_contracts(
        self, symbol: str, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return available expiry dates and strike prices for an F&O symbol."""
        sym = _normalize_symbol(symbol)
        return await self.request(
            "/api/option-chain-contract-info",
            params={"symbol": sym},
            ttl=self.static_cache_ttl,
            bypass_cache=bypass_cache,
        )

    async def get_option_chain(
        self,
        symbol: str,
        *,
        kind: str = "Indices",
        expiry: str | None = None,
        bypass_cache: bool = False,
    ) -> tuple[dict[str, Any], FetchMetadata]:
        """Return full option chain with OI, IV, Greeks-ready prices, and PCR summary.

        Automatically resolves the nearest expiry date when ``expiry`` is omitted.
        """
        sym = _normalize_symbol(symbol)
        resolved_kind = "Equity" if kind.lower().startswith("eq") else "Indices"
        resolved_expiry = expiry

        if not resolved_expiry:
            contracts, _ = await self.get_option_chain_contracts(
                sym, bypass_cache=bypass_cache
            )
            expiry_dates = (
                contracts.get("expiryDates", []) if isinstance(contracts, dict) else []
            )
            if not expiry_dates:
                raise NSESymbolNotFoundError(
                    f"No option chain expiries found for symbol '{sym}'."
                )
            resolved_expiry = expiry_dates[0]

        data, meta = await self.request(
            "/api/option-chain-v3",
            params={"type": resolved_kind, "symbol": sym, "expiry": resolved_expiry},
            bypass_cache=bypass_cache,
        )
        if isinstance(data, dict):
            enriched = dict(data)
            enriched["summary"] = _compute_option_chain_summary(data)
            enriched["resolved_expiry"] = resolved_expiry
            return enriched, meta
        return {"data": data, "resolved_expiry": resolved_expiry}, meta

    async def get_active_contracts(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return most active call, put, and futures contracts."""
        return await self.request(
            "/api/NextApi/apiClient",
            params={"functionName": "getActiveContracts"},
            bypass_cache=bypass_cache,
        )

    async def get_oi_spurts(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return live Open Interest (OI) spurts across F&O underlyings."""
        return await self.request(
            "/api/live-analysis-oi-spurts-underlyings", bypass_cache=bypass_cache
        )

    # ------------------------------------------------------------------
    # Corporate Actions, Filings, IPOs & Circulars
    # ------------------------------------------------------------------

    async def get_corporate_actions(
        self, segment: str = "equities", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return dividends, splits, bonuses, and rights corporate actions."""
        return await self.request(
            "/api/corporates-corporateActions",
            params={"index": segment.lower()},
            bypass_cache=bypass_cache,
        )

    async def get_corporate_announcements(
        self, segment: str = "equities", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return latest exchange corporate filings and announcements."""
        return await self.request(
            "/api/corporate-announcements",
            params={"index": segment.lower()},
            bypass_cache=bypass_cache,
        )

    async def get_board_meetings(
        self, segment: str = "equities", *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return scheduled corporate board meetings."""
        return await self.request(
            "/api/corporate-board-meetings",
            params={"index": segment.lower()},
            bypass_cache=bypass_cache,
        )

    async def get_financial_results(
        self,
        segment: str = "equities",
        period: str = "Quarterly",
        *,
        bypass_cache: bool = False,
    ) -> tuple[Any, FetchMetadata]:
        """Return corporate financial results."""
        return await self.request(
            "/api/corporates-financial-results",
            params={"index": segment.lower(), "period": period},
            bypass_cache=bypass_cache,
        )

    async def get_insider_trading(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return SEBI PIT (Prohibition of Insider Trading) disclosures."""
        return await self.request("/api/corporates-pit", bypass_cache=bypass_cache)

    async def get_event_calendar(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return upcoming corporate event calendar."""
        return await self.request("/api/event-calendar", bypass_cache=bypass_cache)

    async def get_circulars(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return official NSE exchange circulars."""
        return await self.request("/api/circulars", bypass_cache=bypass_cache)

    async def get_current_ipos(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return current and upcoming IPO issues."""
        return await self.request("/api/ipo-current-issue", bypass_cache=bypass_cache)

    async def get_ipo_tracker(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return IPO performance tracker summary."""
        return await self.request(
            "/api/NextApi/apiClient",
            params={"functionName": "getIpoTracker"},
            bypass_cache=bypass_cache,
        )

    async def get_listings(
        self, *, bypass_cache: bool = False
    ) -> tuple[Any, FetchMetadata]:
        """Return recent NSE equity listings."""
        return await self.request(
            "/api/NextApi/apiClient",
            params={"functionName": "getListingData"},
            bypass_cache=bypass_cache,
        )


class NSEClient:
    """Synchronous convenience wrapper over :class:`AsyncNSEClient`."""

    def __init__(self, **kwargs: Any) -> None:
        self._async_client = AsyncNSEClient(**kwargs)
        self._loop = asyncio.new_event_loop()

    def __enter__(self) -> NSEClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        """Close underlying async HTTP resources and event loop."""
        if not self._loop.is_closed():
            self._loop.run_until_complete(self._async_client.close())
            self._loop.close()

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._async_client, name)
        if not callable(attr):
            return attr

        def _sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            result = attr(*args, **kwargs)
            if asyncio.iscoroutine(result):
                val = self._loop.run_until_complete(result)
                if isinstance(val, tuple) and len(val) == 2 and isinstance(val[1], FetchMetadata):
                    return val[0]
                return val
            return result

        return _sync_wrapper
