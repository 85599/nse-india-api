"""Shared router helpers for NSE India FastAPI endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Query, Request, Response

from nse_api.client import AsyncNSEClient
from nse_api.ratelimit import FetchMetadata
from nse_api.schemas import APIResponse, ResponseMeta


def get_nse_client(request: Request) -> AsyncNSEClient:
    """Retrieve the shared AsyncNSEClient instance from FastAPI app state."""
    return request.app.state.nse_client


NSEClientDep = Annotated[AsyncNSEClient, Depends(get_nse_client)]
RefreshQuery = Annotated[
    bool,
    Query(
        description="Bypass in-memory TTL cache (still respects the upstream rate-limit interval).",
    ),
]


def format_api_response(
    data: Any,
    meta: FetchMetadata,
    response: Response,
) -> APIResponse:
    """Attach rate-limit/cache headers and wrap payload in a consistent envelope."""
    response.headers["X-Cache"] = "HIT" if meta.cache_hit else "MISS"
    response.headers["X-Cache-Expires-In"] = f"{meta.expires_in:.2f}"
    response.headers["X-RateLimit-Interval"] = f"{meta.rate_limit_interval:.2f}"
    response.headers["X-RateLimit-Waited"] = f"{meta.waited_seconds:.3f}"

    return APIResponse(
        ok=True,
        meta=ResponseMeta(
            cache_hit=meta.cache_hit,
            expires_in=round(meta.expires_in, 2),
            waited_seconds=round(meta.waited_seconds, 3),
            rate_limit_interval=meta.rate_limit_interval,
        ),
        data=data,
    )
