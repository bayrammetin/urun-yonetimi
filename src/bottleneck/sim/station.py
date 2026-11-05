"""A processing station: one item at a time, with a FIFO buffer in front.

Blocking: when a station finishes an item but the next station cannot take it (busy AND
its buffer is full), the finished item stays here and the station is *blocked*. It cannot
start new work until the downstream station frees a slot and calls `_unblock`.
"""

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
        self.on_complete = on_complete  # used when there is no downstream station
        self.downstream: Station | None = None
        self.upstream: Station | None = None
        self.busy = False
        self.blocked_item: Item | None = None
        self.arrivals = 0  # items that reached this station (served or queued)
        self.completed = 0
        # Metrics: time-integrals, divided by elapsed time they give averages.
        self.busy_time = 0.0  # actually processing
        self.blocked_time = 0.0  # finished but unable to pass the item on
        self.queue_area = 0.0
        self.wait_total = 0.0  # summed time items spent waiting in the buffer
        self.started = 0  # items that began service (waiting time 0 if no queue)
        self._queued_at: dict[int, float] = {}
        self._last_change = 0.0

    def _accumulate(self) -> None:
        """Add the interval since the last state change; call BEFORE changing state."""
        dt = self.engine.now - self._last_change
        self.queue_area += len(self.buffer) * dt
        if self.blocked_item is not None:
            self.blocked_time += dt
        elif self.busy:
            self.busy_time += dt
        self._last_change = self.engine.now

    def can_accept(self) -> bool:
        """True if an arriving item would be served now or fit in the buffer."""
        return not self.busy or not self.buffer.is_full

    def arrive(self, item: Item) -> None:
        """An item reaches this station: serve it now if idle, otherwise queue it."""
        self._accumulate()
        self.arrivals += 1
        if self.busy:
            self.buffer.put(item)
            self._queued_at[item.id] = self.engine.now
        else:
            self._start(item)

    def _start(self, item: Item) -> None:
        self.started += 1
        self.wait_total += self.engine.now - self._queued_at.pop(item.id, self.engine.now)
        self.busy = True
        # The only place randomness enters: how long this item takes.
        self.engine.schedule(self.service_time(), lambda: self._finish(item))

    def _finish(self, item: Item) -> None:
        self._accumulate()
        self.completed += 1
        if self.downstream is not None and not self.downstream.can_accept():
            self.blocked_item = item  # hold it; stay busy so we take no new work
            return
        self._release(item)

    def _unblock(self) -> None:
        """Called by the downstream station when it has room again."""
        self._accumulate()
        item, self.blocked_item = self.blocked_item, None
        assert item is not None
        self._release(item)

    def _release(self, item: Item) -> None:
        """Pass a finished item on, then pick up the next waiting one."""
        self.busy = False
        if self.downstream is not None:
            self.downstream.arrive(item)
        elif self.on_complete is not None:
            self.on_complete(item)
        if len(self.buffer) > 0:
            self._accumulate()
            self._start(self.buffer.get())
        # Either a buffer slot freed up or we went idle: upstream may be waiting on us.
        if self.upstream is not None and self.upstream.blocked_item is not None:
            self.upstream._unblock()
