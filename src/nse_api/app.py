"""FastAPI application factory for NSE India API."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from nse_api import __version__
from nse_api.client import AsyncNSEClient
from nse_api.config import NSESettings
from nse_api.exceptions import (
    NSERateLimitError,
    NSESymbolNotFoundError,
    NSEUpstreamError,
)
from nse_api.routers import corporate, derivatives, equity, indices, market
from nse_api.schemas import (
    CacheClearResponse,
    CacheStats,
    CacheStatsResponse,
    HealthResponse,
    RootResponse,
)


def create_app(
    settings: NSESettings | None = None,
    *,
    client: AsyncNSEClient | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or NSESettings()
    owns_client = client is None

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI) -> AsyncIterator[None]:
        fastapi_app.state.nse_client = client or AsyncNSEClient(cfg)
        try:
            yield
        finally:
            if owns_client:
                await fastapi_app.state.nse_client.close()

    app = FastAPI(
        title="NSE India API",
        version=__version__,
        description=(
            "Self-hosted REST API for live NSE India (nseindia.in) stock market data "
            "with built-in 20-second upstream rate-limit pacing and TTL caching."
        ),
        lifespan=lifespan,
    )

    # Pre-assign state for non-lifespan test contexts while keeping lifespan cleanup intact.
    app.state.settings = cfg
    if client is not None:
        app.state.nse_client = client

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    async def verify_api_key(
        x_api_key: Annotated[str | None, Header()] = None,
    ) -> None:
        if cfg.api_key and x_api_key != cfg.api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing X-API-Key header.",
            )

    @app.exception_handler(NSERateLimitError)
    async def rate_limit_handler(_: Request, exc: NSERateLimitError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"Retry-After": str(max(1, int(exc.retry_after) + 1))},
            content={
                "ok": False,
                "error": "rate_limit_exceeded",
                "detail": str(exc),
                "retry_after": round(exc.retry_after, 2),
            },
        )

    @app.exception_handler(NSESymbolNotFoundError)
    async def not_found_handler(_: Request, exc: NSESymbolNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"ok": False, "error": "not_found", "detail": str(exc)},
        )

    @app.exception_handler(NSEUpstreamError)
    async def upstream_handler(_: Request, exc: NSEUpstreamError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={
                "ok": False,
                "error": "upstream_error",
                "detail": str(exc),
                "upstream_status": exc.status_code,
            },
        )

    @app.get("/", tags=["System"], summary="API root & quick links")
    async def root() -> RootResponse:
        return RootResponse(
            name="NSE India API",
            version=__version__,
            source=cfg.base_url,
            docs="/docs",
            redoc="/redoc",
            health="/health",
            rate_limit_interval_seconds=cfg.rate_limit_interval,
        )

    @app.get("/health", tags=["System"], summary="Health & rate-limiter telemetry")
    async def health(request: Request) -> HealthResponse:
        nse_client: AsyncNSEClient = request.app.state.nse_client
        return HealthResponse(
            status="healthy",
            version=__version__,
            upstream=cfg.base_url,
            cache_and_rate_limit=CacheStats(**nse_client.cache.stats()),
        )

    @app.get(
        "/api/v1/cache/stats",
        tags=["System"],
        summary="Cache and rate-limit statistics",
        dependencies=[Depends(verify_api_key)],
    )
    async def cache_stats(request: Request) -> CacheStatsResponse:
        nse_client: AsyncNSEClient = request.app.state.nse_client
        return CacheStatsResponse(ok=True, stats=CacheStats(**nse_client.cache.stats()))

    @app.post(
        "/api/v1/cache/clear",
        tags=["System"],
        summary="Clear in-memory response cache",
        dependencies=[Depends(verify_api_key)],
    )
    async def cache_clear(request: Request) -> CacheClearResponse:
        nse_client: AsyncNSEClient = request.app.state.nse_client
        removed = nse_client.cache.clear()
        return CacheClearResponse(ok=True, cleared_entries=removed)

    api_deps = [Depends(verify_api_key)]
    for router in (
        market.router,
        equity.router,
        indices.router,
        derivatives.router,
        corporate.router,
    ):
        app.include_router(router, prefix="/api/v1", dependencies=api_deps)

    return app


app = create_app()
