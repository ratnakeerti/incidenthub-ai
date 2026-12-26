"""Deterministic circuit breaker tests; no real Redis or sleeps required."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError, ResponseError, TimeoutError

from backend.core.redis_resilience import CircuitOpenError, RedisCircuitBreaker, ResilientRedis
from backend.services.cache_service import CacheService


class Clock:
    now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def raises(error):
    def operation():
        raise error
    return operation


def test_threshold_and_recovery():
    clock = Clock()
    breaker = RedisCircuitBreaker("test", 2, 10, clock)
    offline = Mock(side_effect=ConnectionError("offline"))

    with pytest.raises(ConnectionError):
        breaker.call(offline)
    assert breaker.snapshot().state == "closed"
    with pytest.raises(ConnectionError):
        breaker.call(offline)
    assert breaker.snapshot().state == "open"
    with pytest.raises(CircuitOpenError):
        breaker.call(offline)
    assert offline.call_count == 2

    clock.advance(9)
    with pytest.raises(CircuitOpenError):
        breaker.call(offline)
    clock.advance(1)
    assert breaker.call(lambda: "ok") == "ok"
    snapshot = breaker.snapshot()
    assert snapshot.state == "closed"
    assert snapshot.consecutive_failures == 0
    assert snapshot.attempts == 3
    assert snapshot.successes == 1
    assert snapshot.failures == 2
    assert snapshot.short_circuits == 2


def test_success_resets_consecutive_failures():
    breaker = RedisCircuitBreaker("test", 2, 10, Clock())
    for _ in range(4):
        with pytest.raises(TimeoutError):
            breaker.call(raises(TimeoutError("timeout")))
        breaker.call(lambda: None)  # A Redis cache miss is successful I/O.
    assert breaker.snapshot().state == "closed"
    assert breaker.snapshot().consecutive_failures == 0


def test_failed_half_open_trial_restarts_cooldown():
    clock = Clock()
    breaker = RedisCircuitBreaker("test", 1, 10, clock)
    with pytest.raises(ConnectionError):
        breaker.call(raises(ConnectionError("offline")))
    clock.advance(10)
    with pytest.raises(ResponseError):
        breaker.call(raises(ResponseError("command failed")))
    assert breaker.snapshot().state == "open"

    clock.advance(9)
    with pytest.raises(CircuitOpenError):
        breaker.call(lambda: "not executed")
    clock.advance(1)
    assert breaker.call(lambda: True)
    assert breaker.snapshot().state == "closed"


def test_unexpected_error_does_not_leave_trial_stuck():
    clock = Clock()
    breaker = RedisCircuitBreaker("test", 1, 10, clock)
    with pytest.raises(ConnectionError):
        breaker.call(raises(ConnectionError("offline")))
    clock.advance(10)
    with pytest.raises(ValueError):
        breaker.call(raises(ValueError("unexpected")))
    assert breaker.snapshot().state == "open"
    assert breaker.snapshot().unexpected_errors == 1
    clock.advance(10)
    assert breaker.call(lambda: 42) == 42


def test_only_one_half_open_trial_under_concurrency():
    clock = Clock()
    breaker = RedisCircuitBreaker("test", 1, 10, clock)
    with pytest.raises(ConnectionError):
        breaker.call(raises(ConnectionError("offline")))
    clock.advance(10)
    entered = Event()
    release = Event()

    def slow_trial():
        entered.set()
        assert release.wait(5)
        return True

    with ThreadPoolExecutor(max_workers=4) as pool:
        trial = pool.submit(breaker.call, slow_trial)
        try:
            assert entered.wait(5)
            assert breaker.snapshot().state == "half_open"
            skipped = Mock()
            for _ in range(3):
                with pytest.raises(CircuitOpenError):
                    breaker.call(skipped)
            skipped.assert_not_called()
        finally:
            release.set()
        assert trial.result(timeout=5)
    assert breaker.snapshot().state == "closed"


def test_late_success_cannot_close_open_circuit():
    breaker = RedisCircuitBreaker("test", 1, 10, Clock())
    entered = Event()
    release = Event()

    def stale_command():
        entered.set()
        assert release.wait(5)
        return "old success"

    with ThreadPoolExecutor(max_workers=2) as pool:
        late = pool.submit(breaker.call, stale_command)
        try:
            assert entered.wait(5)
            with pytest.raises(ConnectionError):
                breaker.call(raises(ConnectionError("offline")))
            assert breaker.snapshot().state == "open"
        finally:
            release.set()
        assert late.result(timeout=5) == "old success"
    assert breaker.snapshot().state == "open"


def test_cache_breaker_does_not_skip_invalidation():
    client = Mock()
    client.get.side_effect = ConnectionError("offline")
    client.delete.return_value = 1
    breaker = RedisCircuitBreaker("incident_cache", 1, 10, Clock())
    cache = CacheService(ResilientRedis(client, breaker))

    assert cache.get("key") is None
    assert cache.get("key") is None
    assert cache.set("key", {"id": 1}) is False
    client.get.assert_called_once_with("key")
    client.set.assert_not_called()

    # Mutation invalidation is attempted even during cooldown.
    assert cache.delete("key") is True
    client.delete.assert_called_once_with("key")
    assert breaker.snapshot().state == "open"


def test_workload_breakers_are_independent():
    redis = Mock()
    redis.get.side_effect = ConnectionError("offline")
    redis.exists.return_value = 1
    cache = ResilientRedis(redis, RedisCircuitBreaker("cache", 1))
    session = ResilientRedis(redis, RedisCircuitBreaker("session", 1))
    with pytest.raises(ConnectionError):
        cache.get("incident")
    assert cache.breaker.snapshot().state == "open"
    assert session.exists("session") == 1
    assert session.breaker.snapshot().state == "closed"


@pytest.mark.parametrize("threshold, cooldown", [(0, 10), (3, 0), (3, -1)])
def test_invalid_configuration(threshold, cooldown):
    with pytest.raises(ValueError):
        RedisCircuitBreaker("test", threshold, cooldown)
