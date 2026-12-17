"""Pydantic response schemas for OpenAPI / Swagger documentation."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ResponseMeta(BaseModel):
    """Cache and upstream rate-limit metadata included on every API response."""

    cache_hit: bool = Field(..., description="True when served from in-memory TTL cache.")
    expires_in: float = Field(..., description="Seconds remaining before cached entry expires.")
    waited_seconds: float = Field(
        ..., description="Seconds waited to respect the upstream rate-limit interval."
    )
    rate_limit_interval: float = Field(
        ..., description="Configured minimum delay (seconds) between live NSE requests."
    )


class APIResponse(BaseModel):
    """Standard success envelope returned by all /api/v1 data endpoints."""

    ok: bool = True
    meta: ResponseMeta
    data: Any


class ErrorResponse(BaseModel):
    """Standard error envelope returned for 4xx/5xx responses."""

    ok: bool = False
    error: str
    detail: str


class RootResponse(BaseModel):
    """API root metadata response."""

    name: str
    version: str
    source: str
    docs: str
    redoc: str
    health: str
    rate_limit_interval_seconds: float


class CacheStats(BaseModel):
    """Live cache and upstream pacing telemetry."""

    rate_limit_interval_seconds: float
    default_cache_ttl_seconds: float
    queue_requests: bool
    active_cached_keys: int
    cache_hits: int
    cache_misses: int
    total_waited_seconds: float
    next_upstream_slot_in_seconds: float


class HealthResponse(BaseModel):
    """Server health and rate-limiter telemetry."""

    status: str
    version: str
    upstream: str
    cache_and_rate_limit: CacheStats


class CacheStatsResponse(BaseModel):
    """Response for /api/v1/cache/stats."""

    ok: bool = True
    stats: CacheStats


class CacheClearResponse(BaseModel):
    """Response for /api/v1/cache/clear."""

    ok: bool = True
    cleared_entries: int
