from app.core.rate_limit import FailureLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now


def test_key_is_blocked_after_the_maximum_failures_until_the_window_passes() -> None:
    clock = FakeClock()
    limiter = FailureLimiter(max_failures=2, window_seconds=60, clock=clock)

    limiter.record_failure("a")
    assert limiter.seconds_until_allowed("a") == 0
    clock.now += 10
    limiter.record_failure("a")
    assert limiter.seconds_until_allowed("a") == 50
    assert limiter.seconds_until_allowed("b") == 0

    clock.now += 50
    assert limiter.seconds_until_allowed("a") == 0


def test_reset_forgets_the_failures() -> None:
    limiter = FailureLimiter(max_failures=1, window_seconds=60)
    limiter.record_failure("a")

    limiter.reset("a")

    assert limiter.seconds_until_allowed("a") == 0
