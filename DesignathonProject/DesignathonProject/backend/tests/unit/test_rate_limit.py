"""Sliding-window rate limiter."""

from utils.rate_limit import SlidingWindowLimiter


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_allows_up_to_the_limit_then_refuses():
    limiter = SlidingWindowLimiter(3, 60, clock=Clock())
    assert [limiter.allow("k") for _ in range(4)] == [True, True, True, False]


def test_keys_are_counted_separately():
    limiter = SlidingWindowLimiter(1, 60, clock=Clock())
    assert limiter.allow("alice") and limiter.allow("bob")
    assert not limiter.allow("alice")


def test_events_leave_the_window():
    clock = Clock()
    limiter = SlidingWindowLimiter(2, 60, clock=clock)
    limiter.hit("k")
    limiter.hit("k")
    assert limiter.blocked("k")
    clock.now += 60
    assert not limiter.blocked("k")


def test_retry_after_counts_down_to_the_oldest_event():
    clock = Clock()
    limiter = SlidingWindowLimiter(1, 60, clock=clock)
    assert limiter.retry_after("k") == 0
    limiter.hit("k")
    clock.now += 15
    assert limiter.retry_after("k") == 45


def test_reset_forgets_a_key():
    limiter = SlidingWindowLimiter(1, 60, clock=Clock())
    limiter.hit("k")
    limiter.reset("k")
    assert not limiter.blocked("k")


def test_memory_is_bounded_by_max_keys():
    clock = Clock()
    limiter = SlidingWindowLimiter(5, 60, clock=clock, max_keys=10)
    for index in range(10):
        limiter.hit(f"old-{index}")
    clock.now += 61
    limiter.hit("new")
    assert len(limiter._events) == 1
    for index in range(50):
        limiter.hit(f"burst-{index}")
    assert len(limiter._events) <= 10
