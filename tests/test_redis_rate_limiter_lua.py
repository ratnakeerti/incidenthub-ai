"""Run Lua tests on an explicit Redis test URL or a Lua-capable fakeredis."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from redis import Redis
from redis.exceptions import ResponseError

from backend.core.rate_limiter import RedisFixedWindowRateLimiter


@pytest.fixture
def shared_redis():
    url = os.getenv("REDIS_LUA_TEST_URL")
    namespace = f"test:{uuid4().hex}"

    if url:
        # Explicit opt-in: use a dedicated local Redis test database.
        a = Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)
        b = Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)
    else:
        fake = pytest.importorskip("fakeredis")
        server = fake.FakeServer()
        a = fake.FakeRedis(server=server)
        b = fake.FakeRedis(server=server)

    ready = False
    try:
        try:
            assert a.eval("return 1", 0) == 1
        except ResponseError as exc:
            # Skip only when the optional emulator lacks EVAL.
            # A real Redis server's scripting failure must fail the tests.
            if not url and "unknown command" in str(exc).lower():
                pytest.skip(
                    "fakeredis Lua support unavailable. "
                    "Set REDIS_LUA_TEST_URL to a local Redis test database."
                )
            raise

        ready = True
        yield a, b, namespace

    finally:
        try:
            if url and ready:
                # Never flush the database: delete only this test's keys.
                a.delete(*[
                    f"incidenthub:ratelimit:v1:60:{namespace}:{name}"
                    for name in ("shared", "concurrent", "key")
                ])
        finally:
            a.close()
            b.close()


def test_shared_counter_and_expiration(shared_redis):
    a, b, namespace = shared_redis
    first = RedisFixedWindowRateLimiter(a, 60)
    second = RedisFixedWindowRateLimiter(b, 60)
    subject = f"{namespace}:shared"

    assert first.allow(subject, 2)[0]
    assert second.allow(subject, 2)[0]
    assert not first.allow(subject, 2)[0]

    key = f"incidenthub:ratelimit:v1:60:{subject}"
    assert int(a.get(key)) == 2
    assert 0 < a.pttl(key) <= 60_000

    a.pexpire(key, 0)

    assert second.allow(subject, 2)[0]
    assert int(b.get(key)) == 1


def test_concurrent_calls_respect_shared_quota(shared_redis):
    a, b, namespace = shared_redis
    limiters = [
        RedisFixedWindowRateLimiter(a, 60),
        RedisFixedWindowRateLimiter(b, 60),
    ]
    subject = f"{namespace}:concurrent"

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(
            lambda i: limiters[i % 2].allow(subject, 11)[0],
            range(40),
        ))

    assert sum(results) == 11


def test_existing_counter_retains_ttl_and_repairs_missing_ttl(shared_redis):
    a, b, namespace = shared_redis
    limiter = RedisFixedWindowRateLimiter(b, 60)
    subject = f"{namespace}:key"
    key = f"incidenthub:ratelimit:v1:60:{subject}"

    a.set(key, 1, ex=10)

    assert limiter.allow(subject, 5)[0]
    assert 0 < a.pttl(key) <= 10_000

    a.persist(key)

    assert limiter.allow(subject, 5)[0]
    assert 0 < a.pttl(key) <= 60_000
    assert int(a.get(key)) == 3
