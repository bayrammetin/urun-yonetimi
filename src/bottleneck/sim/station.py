"""A processing station: one item at a time, with a FIFO buffer in front."""

from collections.abc import Callable

from bottleneck.domain.buffer import Buffer, Item
from bottleneck.sim.distributions import Sampler
from bottleneck.sim.engine import Engine


class Station:
    def __init__(
        self,
        name: str,
        engine: Engine,
        service_time: Sampler,
        buffer: Buffer | None = None,
        on_complete: Callable[[Item], None] | None = None,
    ) -> None:
        self.name = name
        self.engine = engine
        self.service_time = service_time
        self.buffer = buffer if buffer is not None else Buffer()
        self.on_complete = on_complete
        self.busy = False
        self.completed = 0
        # Metrics: time-integrals, divided by elapsed time they give averages.
        self.busy_time = 0.0
        self.queue_area = 0.0
        self._last_change = 0.0

    def _accumulate(self) -> None:
        """Add the interval since the last state change; call BEFORE changing state."""
        dt = self.engine.now - self._last_change
        self.queue_area += len(self.buffer) * dt
        if self.busy:
            self.busy_time += dt
        self._last_change = self.engine.now

    def arrive(self, item: Item) -> None:
        """An item reaches this station: serve it now if idle, otherwise queue it."""
        self._accumulate()
        if self.busy:
            self.buffer.put(item)
        else:
            self._start(item)

    def _start(self, item: Item) -> None:
        self.busy = True
        # The only place randomness enters: how long this item takes.
        self.engine.schedule(self.service_time(), lambda: self._finish(item))

    def _finish(self, item: Item) -> None:
        self._accumulate()
        self.completed += 1
        self.busy = False
        if self.on_complete is not None:
            self.on_complete(item)
        # Pull the next waiting item, if any.
        if len(self.buffer) > 0:
            self._accumulate()
            self._start(self.buffer.get())
