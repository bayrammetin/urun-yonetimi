"""A serial production line: source -> station 1 -> station 2 -> ... -> exit."""

import math
from dataclasses import dataclass

from linesim.domain.buffer import Buffer, Item
from linesim.sim.distributions import Sampler
from linesim.sim.engine import Engine
from linesim.sim.station import Station


@dataclass(frozen=True)
class StationStats:
    name: str
    utilization: float  # fraction of time busy (rho, measured)
    blocked: float  # fraction of time finished but unable to pass the item on
    avg_queue: float  # time-averaged number waiting
    avg_wait: float  # mean time an item waited in this station's buffer
    completed: int
    throughput: float  # items per time unit


class Line:
    """Stations in series. `buffer_capacity=None` -> unbounded; otherwise blocking occurs.

    Each station's `on_complete` hands the item to the next station, so the engine
    drives the whole line with no extra scheduling code.
    """

    def __init__(
        self,
        engine: Engine,
        arrival_time: Sampler,
        stations: list[tuple[str, Sampler]],
        buffer_capacity: int | None = None,
    ) -> None:
        if not stations:
            raise ValueError("a line needs at least one station")
        self.engine = engine
        self.arrival_time = arrival_time
        self.exited = 0
        self.rejected = 0  # arrivals lost because the first buffer was full
        self._next_id = 0
        # Named multipliers on the time between arrivals (>1 = the source slows down).
        self.arrival_factors: dict[str, float] = {}
        self.helpers: dict[str, Station] = {}  # station name -> its extra station

        self.stations: list[Station] = []
        for name, service in stations:
            self.stations.append(Station(name, engine, service, Buffer(buffer_capacity)))
        # Wire each station's output to the next one's input; the last one exits the line.
        for current, following in zip(self.stations, self.stations[1:], strict=False):
            current.downstream = following
            following.upstream = current
        self.stations[-1].on_complete = self._exit

    def _exit(self, item: Item) -> None:
        self.exited += 1

    def _arrival(self) -> None:
        self._next_id += 1
        if self.stations[0].can_accept():
            self.stations[0].arrive(Item(self._next_id, self.engine.now))
        else:
            self.rejected += 1
        gap = self.arrival_time() * math.prod(self.arrival_factors.values())
        self.engine.schedule(gap, self._arrival)

    def station(self, name: str) -> Station:
        found = next((s for s in self.stations if s.name == name), None)
        if found is None:
            raise ValueError(f"unknown station {name!r}")
        return found

    def add_helper(self, name: str) -> Station:
        """Open a second server next to `name` ("C" -> "C2"): it shares C's queue and passes
        its finished items to the same next station."""
        main = self.station(name)
        if main.helper is not None:
            raise ValueError(f"station {name} already has a helper")
        sampler = main.service_time
        helper = Station(f"{name}2", self.engine, lambda: sampler(), Buffer(main.buffer.capacity))
        helper.donor = main
        helper.downstream = main.downstream
        helper.on_complete = main.on_complete
        main.helper = helper
        if main.downstream is not None:
            main.downstream.side_upstreams.append(helper)
        self.helpers[name] = helper
        helper._pull()  # start at once if work is already waiting
        return helper

    def close_helper(self, name: str) -> None:
        """Retire the helper: it finishes what it holds and then leaves the line."""
        helper = self.helpers.pop(name, None)
        if helper is None:
            return
        helper.closing = True
        if not helper.busy:
            helper.detach()

    def start(self) -> None:
        """Schedule the first arrival. Call once, then advance with `engine.run(until=...)`."""
        self.engine.schedule(self.arrival_time(), self._arrival)

    def run(self, until: float) -> list[StationStats]:
        """Simulate from t=0 to `until` and return per-station statistics."""
        self.start()
        self.engine.run(until=until)
        return self.stats()

    def stats(self) -> list[StationStats]:
        elapsed = self.engine.now
        result = []
        for st in self.stations:
            st._accumulate()  # close the interval up to "now"
            result.append(
                StationStats(
                    name=st.name,
                    utilization=st.busy_time / elapsed,
                    blocked=st.blocked_time / elapsed,
                    avg_queue=st.queue_area / elapsed,
                    avg_wait=st.wait_total / st.started if st.started else 0.0,
                    completed=st.completed,
                    throughput=st.completed / elapsed,
                )
            )
        return result


def find_bottleneck(stats: list[StationStats]) -> StationStats:
    """The station that is working flat out: highest utilization, queue breaks ties.

    Utilization counts only real processing time, so a station that is blocked or starved
    by the true bottleneck does not look busy. Queue length alone fails with bounded
    buffers: the queue is capped, and upstream stations fill up just from blocking.
    """
    return max(stats, key=lambda s: (s.utilization, s.avg_queue))
