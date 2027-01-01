
import random

from dataclasses import dataclass


class RetryableJobError(RuntimeError):
    """Temporary job execution failure."""


class PermanentJobError(RuntimeError):
    """Failure that should not be retried."""


@dataclass(frozen=True)
class RetryPolicy:

    max_attempts: int = 4
    base_delay: float = 2.0
    max_delay: float = 60.0
    jitter: bool = True

    def __post_init__(self):

        if self.max_attempts < 1:
            raise ValueError(
                "max_attempts must be at least 1"
            )

        if self.base_delay <= 0:
            raise ValueError(
                "base_delay must be positive"
            )

        if self.max_delay < self.base_delay:
            raise ValueError(
                "max_delay must be >= base_delay"
            )

    def should_retry(
        self,
        error: Exception,
        attempt_count: int,
        max_attempts: int | None = None,
    ) -> bool:

        limit = (
            self.max_attempts
            if max_attempts is None
            else max_attempts
        )

        return (
            isinstance(error, RetryableJobError)
            and attempt_count < limit
        )

    def calculate_delay(
        self,
        attempt_count: int,
    ) -> float:

        if attempt_count < 1:
            raise ValueError(
                "attempt_count must be at least 1"
            )

        delay = min(
            self.max_delay,
            self.base_delay
            * (2 ** (attempt_count - 1)),
        )

        if self.jitter:
            return random.uniform(0, delay)

        return delay
