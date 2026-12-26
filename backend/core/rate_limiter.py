
import time
from threading import Lock

from redis import Redis
from backend.core.redis_resilience import ResilientRedis


class FixedWindowRateLimiter:

    def __init__(self, window_seconds: int):

        if window_seconds <= 0:
            raise ValueError("Invalid window size")

        self.window_seconds = window_seconds

        self._window = None

        self._counters = {}

        self._lock = Lock()

    def allow(
        self,
        key: str,
        limit: int
    ) -> tuple[bool, int]:

        with self._lock:

            now = time.monotonic()

            current_window = int(
                now // self.window_seconds
            )

            if current_window != self._window:

                self._counters.clear()

                self._window = current_window

            count = self._counters.get(key, 0)

            retry_after = (
                self.window_seconds
                - int(now % self.window_seconds)
            )

            if count >= limit:

                return False, retry_after

            self._counters[key] = count + 1

            return True, retry_after


# One-key Lua script: initialize a fixed window, count admitted requests,
# and return the remaining time. The whole operation is atomic on Redis.
FIXED_WINDOW_LUA = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local remaining = redis.call('PTTL', key)

if remaining == -2 then
    redis.call('SET', key, 1, 'EX', window)
    return {1, window}
end

-- Repair an unexpected counter without an expiration.
if remaining == -1 then
    redis.call('EXPIRE', key, window)
    remaining = redis.call('PTTL', key)
end

local retry_after = math.max(1, math.ceil(remaining / 1000))
local count = tonumber(redis.call('GET', key))

if count >= limit then
    return {0, retry_after}
end

redis.call('INCR', key)
return {1, retry_after}
"""


class RedisFixedWindowRateLimiter:
    """Shared, first-request-anchored fixed-window counters."""

    def __init__(self, redis_client: Redis | ResilientRedis, window_seconds: int):
        if window_seconds <= 0:
            raise ValueError("Invalid window size")
        self.redis = redis_client
        self.window_seconds = window_seconds

    def allow(self, key: str, limit: int) -> tuple[bool, int]:
        if limit <= 0:
            raise ValueError("Invalid request limit")

        redis_key = f"incidenthub:ratelimit:v1:{self.window_seconds}:{key}"
        allowed, retry_after = self.redis.eval(
            FIXED_WINDOW_LUA,
            1,
            redis_key,
            limit,
            self.window_seconds,
        )
        return bool(allowed), int(retry_after)
