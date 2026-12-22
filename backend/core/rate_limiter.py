
import time
from threading import Lock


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
