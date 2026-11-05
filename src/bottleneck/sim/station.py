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

    def arrive(self, item: Item) -> None:
        """An item reaches this station: serve it now if idle, otherwise queue it."""
        if self.busy:
            self.buffer.put(item)
        else:
            self._start(item)

    def _start(self, item: Item) -> None:
        self.busy = True
        # The only place randomness enters: how long this item takes.
        self.engine.schedule(self.service_time(), lambda: self._finish(item))

    def _finish(self, item: Item) -> None:
        self.completed += 1
        self.busy = False
        if self.on_complete is not None:
            self.on_complete(item)
        # Pull the next waiting item, if any.
        if len(self.buffer) > 0:
            self._start(self.buffer.get())
