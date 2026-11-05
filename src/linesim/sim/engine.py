"""Discrete-event simulation engine: a clock and a time-ordered event queue.

Core idea: instead of ticking time forward second by second, we jump straight to the
next moment something happens. Events live in a min-heap keyed by time, so the earliest
event is always at the top.
"""

import heapq
import itertools
from collections.abc import Callable
from dataclasses import dataclass, field

Handler = Callable[[], None]


@dataclass(order=True)
class _Event:
    # Only (time, seq) take part in ordering; the handler is never compared.
    time: float
    seq: int
    handler: Handler = field(compare=False)


class Engine:
    """Runs scheduled handlers in time order, advancing a virtual clock."""

    def __init__(self) -> None:
        self._now = 0.0
        self._queue: list[_Event] = []
        # Tie-breaker: events at the same time run in the order they were scheduled.
        # Without it, heapq order for equal times is arbitrary -> non-deterministic runs.
        self._counter = itertools.count()

    @property
    def now(self) -> float:
        return self._now

    @property
    def pending(self) -> int:
        return len(self._queue)

    def schedule(self, delay: float, handler: Handler) -> None:
        """Run `handler` after `delay` time units from now."""
        if delay < 0:
            raise ValueError(f"delay must be >= 0, got {delay}")
        event = _Event(self._now + delay, next(self._counter), handler)
        heapq.heappush(self._queue, event)

    def step(self) -> bool:
        """Run the next event. Returns False if the queue was empty."""
        if not self._queue:
            return False
        event = heapq.heappop(self._queue)
        self._now = event.time
        event.handler()
        return True

    def run(self, until: float | None = None) -> None:
        """Run events until the queue is empty, or until time `until` is reached.

        Events scheduled after `until` stay in the queue; the clock ends at `until`.
        """
        while self._queue:
            if until is not None and self._queue[0].time > until:
                break
            self.step()
        if until is not None and until > self._now:
            self._now = until
