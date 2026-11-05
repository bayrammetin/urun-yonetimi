"""A serial production line: source -> station 1 -> station 2 -> ... -> exit."""

from dataclasses import dataclass

from bottleneck.domain.buffer import Item
from bottleneck.sim.distributions import Sampler
from bottleneck.sim.engine import Engine
from bottleneck.sim.station import Station


@dataclass(frozen=True)
class StationStats:
    name: str
    utilization: float  # fraction of time busy (rho, measured)
    avg_queue: float  # time-averaged number waiting
    completed: int
    throughput: float  # items per time unit


class Line:
    """Stations in series with unbounded buffers (blocking comes later).

    Each station's `on_complete` hands the item to the next station, so the engine
    drives the whole line with no extra scheduling code.
    """

    def __init__(
        self,
        engine: Engine,
        arrival_time: Sampler,
        stations: list[tuple[str, Sampler]],
    ) -> None:
        if not stations:
            raise ValueError("a line needs at least one station")
        self.engine = engine
        self.arrival_time = arrival_time
        self.exited = 0
        self._next_id = 0

        self.stations: list[Station] = []
        for name, service in stations:
            self.stations.append(Station(name, engine, service))
        # Wire each station's output to the next one's input; the last one exits the line.
        for current, following in zip(self.stations, self.stations[1:], strict=False):
            current.on_complete = following.arrive
        self.stations[-1].on_complete = self._exit

    def _exit(self, item: Item) -> None:
        self.exited += 1

    def _arrival(self) -> None:
        self._next_id += 1
        self.stations[0].arrive(Item(self._next_id, self.engine.now))
        self.engine.schedule(self.arrival_time(), self._arrival)

    def run(self, until: float) -> list[StationStats]:
        """Simulate from t=0 to `until` and return per-station statistics."""
        self.engine.schedule(self.arrival_time(), self._arrival)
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
                    avg_queue=st.queue_area / elapsed,
                    completed=st.completed,
                    throughput=st.completed / elapsed,
                )
            )
        return result


def find_bottleneck(stats: list[StationStats]) -> StationStats:
    """The station where work piles up: largest average queue, utilization breaks ties."""
    return max(stats, key=lambda s: (s.avg_queue, s.utilization))
