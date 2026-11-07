"""A processing station: one item at a time, with a FIFO buffer in front.

Blocking: when a station finishes an item but the next station cannot take it (busy AND
its buffer is full), the finished item stays here and the station is *blocked*. It cannot
start new work until the downstream station frees a slot and calls `_unblock`.
"""

import math
from collections import deque
from collections.abc import Callable

from linesim.domain.buffer import Buffer, Item
from linesim.sim.distributions import Sampler
from linesim.sim.engine import Engine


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
        # Named speed multipliers on the service time (>1 = slower). Interventions and
        # disturbances add and remove their own key, so each can be undone on its own.
        self.factors: dict[str, float] = {}
        # Extra station ("C2"): a second server that also takes work from this buffer.
        self.helper: Station | None = None
        self.donor: Station | None = None  # set on the helper: whose buffer it shares
        self.closing = False  # helper: finish the current item, then disappear
        self.side_upstreams: list[Station] = []  # helpers feeding this station's input
        # Warehouse: while `divert_above` is set, items that would queue beyond that length
        # are parked here instead, to be returned to this same station later.
        self.divert_above: int | None = None
        self.warehouse: deque[Item] = deque()
        self.diverted = 0  # cumulative items sent to the warehouse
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

    @property
    def scale(self) -> float:
        return math.prod(self.factors.values())

    def arrive(self, item: Item, counted: bool = True) -> None:
        """An item reaches this station: serve it now if idle, otherwise queue it.

        `counted=False` is for items coming back from the warehouse: they already counted
        as arrivals when they first showed up.
        """
        self._accumulate()
        if counted:
            self.arrivals += 1
        if self.busy:
            if self.divert_above is not None and len(self.buffer) >= self.divert_above:
                self.warehouse.append(item)
                self.diverted += 1
                return
            self.buffer.put(item)
            self._queued_at[item.id] = self.engine.now
            if self.helper is not None:
                self.helper._pull()
        else:
            self._start(item)

    def divert_excess(self, keep: int) -> None:
        """Move everything beyond the first `keep` queued items into the warehouse."""
        self._accumulate()
        while len(self.buffer) > keep:
            item = self.buffer.get_last()
            self._queued_at.pop(item.id, None)
            self.warehouse.append(item)
            self.diverted += 1

    def _start(self, item: Item, source: "Station | None" = None) -> None:
        """Begin service. `source` is the station whose buffer the item waited in."""
        waited_in = source or self
        self.started += 1
        self.wait_total += self.engine.now - waited_in._queued_at.pop(item.id, self.engine.now)
        self.busy = True
        # The only place randomness enters: how long this item takes.
        self.engine.schedule(self.service_time() * self.scale, lambda: self._finish(item))

    def _pull(self) -> None:
        """Helper only: take the next item from the donor's buffer if we are free."""
        donor = self.donor
        if donor is None or self.closing or self.busy or len(donor.buffer) == 0:
            return
        donor._accumulate()
        self._accumulate()
        item = donor.buffer.get()
        self._start(item, source=donor)
        # The donor's buffer just got a free slot.
        if donor.upstream is not None and donor.upstream.blocked_item is not None:
            donor.upstream._unblock()

    def detach(self) -> None:
        """Helper only: leave the line (call when idle)."""
        assert self.donor is not None
        if self.downstream is not None and self in self.downstream.side_upstreams:
            self.downstream.side_upstreams.remove(self)
        self.donor.helper = None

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
        elif self.donor is not None:
            self._pull()
        if self.closing and not self.busy and self.donor is not None:
            self.detach()
        # Either a buffer slot freed up or we went idle: upstream may be waiting on us.
        for up in (self.upstream, *self.side_upstreams):
            if up is not None and up.blocked_item is not None:
                up._unblock()
                break
