from unittest.mock import Mock

import pytest
from redis import Redis
from redis.exceptions import ConnectionError

from backend.core.rate_limiter import FIXED_WINDOW_LUA, RedisFixedWindowRateLimiter


def test_redis_rate_limiter_calls_atomic_script():
    client = Mock(spec=Redis)
    client.eval.return_value = [1, 60]
    limiter = RedisFixedWindowRateLimiter(client, 60)
    assert limiter.allow("api:ip:127.0.0.1", 10) == (True, 60)
    client.eval.assert_called_once_with(
        FIXED_WINDOW_LUA,
        1,
        "incidenthub:ratelimit:v1:60:api:ip:127.0.0.1",
        10,
        60,
    )


def test_denied_response_mapping():
    client = Mock(spec=Redis)
    client.eval.return_value = [0, 21]
    assert RedisFixedWindowRateLimiter(client, 60).allow("user:1", 1) == (False, 21)


def test_redis_error_propagates_to_failure_policy():
    client = Mock(spec=Redis)
    client.eval.side_effect = ConnectionError("offline")
    with pytest.raises(ConnectionError):
        RedisFixedWindowRateLimiter(client, 60).allow("user:1", 1)


@pytest.mark.parametrize("window,limit", [(0, 1), (60, 0), (60, -1)])
def test_invalid_configuration(window, limit):
    with pytest.raises(ValueError):
        RedisFixedWindowRateLimiter(Mock(spec=Redis), window).allow("key", limit)
