"""A process-local, thread-safe circuit breaker for synchronous Redis commands."""
from dataclasses import asdict, dataclass
import logging
from threading import Lock
import time
from typing import Callable, Literal, TypeVar

from redis import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)
T = TypeVar("T")
State = Literal["closed", "open", "half_open"]


class CircuitOpenError(RedisError):
    """No Redis command was issued; callers retain their own failure policy."""


@dataclass(frozen=True)
class BreakerSnapshot:
    state: State
    attempts: int
    successes: int
    failures: int
    short_circuits: int
    unexpected_errors: int
    consecutive_failures: int


class RedisCircuitBreaker:
    def __init__(
        self,
        workload: str,
        failure_threshold: int = 3,
        recovery_seconds: float = 10.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        if failure_threshold < 1 or recovery_seconds <= 0:
            raise ValueError("Invalid circuit breaker configuration")
        self.workload = workload
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self._clock = clock
        self._lock = Lock()
        self._state: State = "closed"
        self._generation = 0
        self._opened_at = 0.0
        self._consecutive_failures = 0
        self._attempts = 0
        self._successes = 0
        self._failures = 0
        self._short_circuits = 0
        self._unexpected_errors = 0

    def _snapshot_locked(self) -> BreakerSnapshot:
        return BreakerSnapshot(
            self._state, self._attempts, self._successes, self._failures,
            self._short_circuits, self._unexpected_errors,
            self._consecutive_failures,
        )

    def snapshot(self) -> BreakerSnapshot:
        with self._lock:
            return self._snapshot_locked()

    def _transition(self, state: State) -> None:
        # Called only while holding the lock.
        previous = self._state
        self._state = state
        self._generation += 1
        if state == "open":
            self._opened_at = self._clock()
        if state == "closed":
            self._consecutive_failures = 0

        # Fixed workload labels; never include keys, credentials or token data.
        logger.log(
            logging.WARNING if state == "open" else logging.INFO,
            "redis_circuit_transition workload=%s from=%s to=%s counters=%s",
            self.workload, previous, state, asdict(self._snapshot_locked()),
        )

    def _admit(self) -> int:
        with self._lock:
            if self._state == "open":
                if self._clock() - self._opened_at >= self.recovery_seconds:
                    self._transition("half_open")
                else:
                    self._short_circuits += 1
                    raise CircuitOpenError("Redis circuit open")
            elif self._state == "half_open":
                self._short_circuits += 1
                raise CircuitOpenError("Redis recovery trial already running")

            self._attempts += 1
            return self._generation

    def _complete(
        self, generation: int, outcome: Literal["success", "redis_error", "unexpected"]
    ) -> None:
        with self._lock:
            if outcome == "success":
                self._successes += 1
            elif outcome == "redis_error":
                self._failures += 1
            else:
                self._unexpected_errors += 1

            # An old, in-flight command must not overwrite a newer state.
            if generation != self._generation:
                return

            if outcome == "success":
                self._consecutive_failures = 0
                if self._state == "half_open":
                    self._transition("closed")
            elif outcome == "redis_error":
                self._consecutive_failures += 1
                if (
                    self._state == "half_open"
                    or self._consecutive_failures >= self.failure_threshold
                ):
                    self._transition("open")
            elif self._state == "half_open":
                # Release the trial slot even on an unexpected exception.
                self._transition("open")

    def call(self, operation: Callable[[], T]) -> T:
        generation = self._admit()
        # Do not hold the lock across network I/O.
        try:
            result = operation()
        except RedisError:
            self._complete(generation, "redis_error")
            raise
        except BaseException:
            self._complete(generation, "unexpected")
            raise
        self._complete(generation, "success")
        return result


class ResilientRedis:
    """Small adapter for the commands used by IncidentHub AI.

    DEL deliberately bypasses the breaker to avoid skipping invalidation
    solely because earlier reads failed. It still has finite Redis timeouts.
    """
    def __init__(self, client: Redis, breaker: RedisCircuitBreaker):
        self.client = client
        self.breaker = breaker

    def get(self, key: str):
        return self.breaker.call(lambda: self.client.get(key))

    def set(self, key: str, value: str, *, ex: int):
        return self.breaker.call(lambda: self.client.set(key, value, ex=ex))

    def exists(self, key: str):
        return self.breaker.call(lambda: self.client.exists(key))

    def eval(self, script: str, numkeys: int, *keys_and_args):
        return self.breaker.call(lambda: self.client.eval(script, numkeys, *keys_and_args))

    def delete(self, key: str):
        return self.client.delete(key)
