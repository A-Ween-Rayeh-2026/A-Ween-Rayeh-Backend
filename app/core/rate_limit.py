import time
from collections import defaultdict, deque
from collections.abc import Callable


class FailureLimiter:
    """Counts recent failures per key, such as an IP address, kept in this process's memory.

    Enough while the API runs as one process. With several processes, each would count alone,
    and the counts would need to move to a shared store such as the database.
    """

    def __init__(
        self, max_failures: int, window_seconds: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._max_failures = max_failures
        self._window_seconds = window_seconds
        self._clock = clock
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)

    def seconds_until_allowed(self, key: str) -> int:
        """Return 0 if the key may try again now."""
        failures = self._recent_failures(key)
        if len(failures) < self._max_failures:
            return 0
        return max(1, round(failures[0] + self._window_seconds - self._clock()))

    def record_failure(self, key: str) -> None:
        self._recent_failures(key).append(self._clock())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)

    def clear(self) -> None:
        self._failures.clear()

    def _recent_failures(self, key: str) -> deque[float]:
        failures = self._failures[key]
        oldest_allowed = self._clock() - self._window_seconds
        while failures and failures[0] <= oldest_allowed:
            failures.popleft()
        return failures
