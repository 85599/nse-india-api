"""Tests for the 20-second rate-limit pacing and TTL cache engine."""

from __future__ import annotations

import asyncio

import pytest

from nse_api.exceptions import NSERateLimitError
from nse_api.ratelimit import RateLimitedCache


class FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_cache_hit_skips_rate_limit_and_upstream() -> None:
    clock = FakeClock()
    cache = RateLimitedCache(
        min_interval=20.0,
        default_ttl=20.0,
        clock=clock,
        sleeper=clock.sleep,
    )
    calls = 0

    async def fetch() -> dict:
        nonlocal calls
        calls += 1
        return {"value": calls}

    async def run() -> None:
        v1, m1 = await cache.get_or_fetch("k1", fetch)
        assert v1 == {"value": 1}
        assert m1.cache_hit is False
        assert m1.waited_seconds == 0.0

        clock.now += 5.0
        v2, m2 = await cache.get_or_fetch("k1", fetch)
        assert v2 == {"value": 1}
        assert m2.cache_hit is True
        assert m2.cache_age_seconds == pytest.approx(5.0)
        assert m2.waited_seconds == 0.0
        assert calls == 1

    asyncio.run(run())


def test_distinct_keys_wait_remaining_20_second_interval() -> None:
    clock = FakeClock()
    cache = RateLimitedCache(
        min_interval=20.0,
        default_ttl=20.0,
        queue_requests=True,
        clock=clock,
        sleeper=clock.sleep,
    )
    calls = 0

    async def fetch() -> dict:
        nonlocal calls
        calls += 1
        return {"n": calls}

    async def run() -> None:
        await cache.get_or_fetch("k1", fetch)
        clock.now += 6.0  # 14s remaining until next 20s slot
        _, meta = await cache.get_or_fetch("k2", fetch)
        assert meta.cache_hit is False
        assert meta.waited_seconds == pytest.approx(14.0)
        assert clock.sleeps == [pytest.approx(14.0)]
        assert calls == 2

    asyncio.run(run())


def test_non_queuing_mode_raises_rate_limit_error() -> None:
    clock = FakeClock()
    cache = RateLimitedCache(
        min_interval=20.0,
        default_ttl=20.0,
        queue_requests=False,
        clock=clock,
        sleeper=clock.sleep,
    )

    async def fetch() -> dict:
        return {"ok": True}

    async def run() -> None:
        await cache.get_or_fetch("k1", fetch)
        clock.now += 3.0
        with pytest.raises(NSERateLimitError) as exc_info:
            await cache.get_or_fetch("k2", fetch)
        assert exc_info.value.retry_after == pytest.approx(17.0)

    asyncio.run(run())


def test_concurrent_same_key_coalesces_to_single_upstream_call() -> None:
    clock = FakeClock()
    cache = RateLimitedCache(
        min_interval=20.0,
        default_ttl=20.0,
        clock=clock,
        sleeper=clock.sleep,
    )
    calls = 0

    async def slow_fetch() -> dict:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return {"price": 1234.5}

    async def run() -> None:
        res1, res2 = await asyncio.gather(
            cache.get_or_fetch("quote:RELIANCE", slow_fetch),
            cache.get_or_fetch("quote:RELIANCE", slow_fetch),
        )
        assert res1[0] == {"price": 1234.5}
        assert res2[0] == {"price": 1234.5}
        assert calls == 1

    asyncio.run(run())
