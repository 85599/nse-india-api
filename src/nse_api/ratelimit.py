"""Async-safe upstream rate limiter and TTL response cache."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from nse_api.exceptions import NSERateLimitError


@dataclass(slots=True)
class FetchMetadata:
    """Metadata describing how a response was served (cache vs live upstream)."""

    cache_hit: bool
    expires_in: float
    waited_seconds: float
    rate_limit_interval: float
    cache_age_seconds: float = 0.0


@dataclass(slots=True)
class _CacheEntry:
    value: Any
    created_at: float
    expires_at: float


class RateLimitedCache:
    """Coalescing TTL cache paired with a strict minimum interval between live upstream calls.

    - Repeated calls for the same key inside ``ttl`` return immediately from memory.
    - Uncached calls are globally paced so live requests to NSE never happen more
      frequently than ``min_interval`` seconds (default: 20s).
    - Concurrent calls for the same uncached key share a single upstream request.
    """

    def __init__(
        self,
        *,
        min_interval: float = 20.0,
        default_ttl: float = 20.0,
        queue_requests: bool = True,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if min_interval < 0:
            raise ValueError("min_interval must be >= 0")
        if default_ttl < 0:
            raise ValueError("default_ttl must be >= 0")

        self.min_interval = float(min_interval)
        self.default_ttl = float(default_ttl)
        self.queue_requests = queue_requests
        self._clock = clock
        self._sleeper = sleeper

        self._cache: dict[str, _CacheEntry] = {}
        self._inflight: dict[str, asyncio.Task[tuple[Any, float]]] = {}
        self._pace_lock = asyncio.Lock()
        self._last_upstream_at: float | None = None

        self._hits = 0
        self._misses = 0
        self._total_waited = 0.0

    def _get_valid_entry(self, key: str, now: float) -> _CacheEntry | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        if now >= entry.expires_at:
            self._cache.pop(key, None)
            return None
        return entry

    async def get_or_fetch(
        self,
        key: str,
        fetcher: Callable[[], Awaitable[Any]],
        *,
        ttl: float | None = None,
        bypass_cache: bool = False,
    ) -> tuple[Any, FetchMetadata]:
        """Return cached data if fresh; otherwise pace upstream call by ``min_interval``."""
        effective_ttl = self.default_ttl if ttl is None else float(ttl)
        now = self._clock()

        if not bypass_cache:
            entry = self._get_valid_entry(key, now)
            if entry is not None:
                self._hits += 1
                return entry.value, FetchMetadata(
                    cache_hit=True,
                    expires_in=max(0.0, entry.expires_at - now),
                    waited_seconds=0.0,
                    rate_limit_interval=self.min_interval,
                    cache_age_seconds=max(0.0, now - entry.created_at),
                )

        # Single-flight coalescing so concurrent callers for the same key share one fetch.
        existing = self._inflight.get(key)
        if existing is not None:
            value, waited = await asyncio.shield(existing)
            now_after = self._clock()
            entry = self._cache.get(key)
            expires_in = max(0.0, entry.expires_at - now_after) if entry else 0.0
            age = max(0.0, now_after - entry.created_at) if entry else 0.0
            return value, FetchMetadata(
                cache_hit=True,
                expires_in=expires_in,
                waited_seconds=waited,
                rate_limit_interval=self.min_interval,
                cache_age_seconds=age,
            )

        async def _run_paced_fetch() -> tuple[Any, float]:
            waited = 0.0
            async with self._pace_lock:
                # Re-check cache in case a previous caller populated it while waiting.
                if not bypass_cache:
                    fresh = self._get_valid_entry(key, self._clock())
                    if fresh is not None:
                        return fresh.value, 0.0

                if self.min_interval > 0 and self._last_upstream_at is not None:
                    elapsed = self._clock() - self._last_upstream_at
                    remaining = self.min_interval - elapsed
                    if remaining > 0:
                        if not self.queue_requests:
                            raise NSERateLimitError(remaining)
                        waited = remaining
                        self._total_waited += remaining
                        await self._sleeper(remaining)

                result = await fetcher()
                completed_at = self._clock()
                self._last_upstream_at = completed_at
                if effective_ttl > 0:
                    self._cache[key] = _CacheEntry(
                        value=result,
                        created_at=completed_at,
                        expires_at=completed_at + effective_ttl,
                    )
                return result, waited

        task = asyncio.create_task(_run_paced_fetch())
        self._inflight[key] = task
        try:
            self._misses += 1
            value, waited = await task
        finally:
            self._inflight.pop(key, None)

        return value, FetchMetadata(
            cache_hit=False,
            expires_in=effective_ttl,
            waited_seconds=waited,
            rate_limit_interval=self.min_interval,
        )

    def clear(self) -> int:
        """Purge all cached entries and return how many entries were removed."""
        count = len(self._cache)
        self._cache.clear()
        return count

    def stats(self) -> dict[str, Any]:
        """Return live cache and rate-limit telemetry."""
        now = self._clock()
        active_entries = sum(1 for entry in self._cache.values() if now < entry.expires_at)
        next_slot_in = 0.0
        if self.min_interval > 0 and self._last_upstream_at is not None:
            next_slot_in = max(0.0, self.min_interval - (now - self._last_upstream_at))

        return {
            "rate_limit_interval_seconds": self.min_interval,
            "default_cache_ttl_seconds": self.default_ttl,
            "queue_requests": self.queue_requests,
            "active_cached_keys": active_entries,
            "cache_hits": self._hits,
            "cache_misses": self._misses,
            "total_waited_seconds": round(self._total_waited, 3),
            "next_upstream_slot_in_seconds": round(next_slot_in, 3),
        }
