
from backend.core.rate_limiter import (
    FixedWindowRateLimiter
)


def test_requests_within_limit():

    limiter = FixedWindowRateLimiter(60)

    assert limiter.allow("user-1", 2)[0]

    assert limiter.allow("user-1", 2)[0]


def test_rate_limit_exceeded():

    limiter = FixedWindowRateLimiter(60)

    limiter.allow("user-1", 1)

    allowed, retry_after = limiter.allow(
        "user-1",
        1
    )

    assert allowed is False

    assert retry_after > 0


def test_independent_clients():

    limiter = FixedWindowRateLimiter(60)

    assert limiter.allow("user-1", 1)[0]

    assert not limiter.allow("user-1", 1)[0]

    assert limiter.allow("user-2", 1)[0]


def test_window_reset(monkeypatch):

    monkeypatch.setattr(
        "backend.core.rate_limiter.time.monotonic",
        lambda: 10
    )

    limiter = FixedWindowRateLimiter(60)

    assert limiter.allow("user-1", 1)[0]

    assert not limiter.allow("user-1", 1)[0]

    monkeypatch.setattr(
        "backend.core.rate_limiter.time.monotonic",
        lambda: 70
    )

    assert limiter.allow("user-1", 1)[0]
