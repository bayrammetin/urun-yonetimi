"""Turns a running Line into a stream of `Reading`s, one per station per interval.

The station keeps cumulative counters; a reading is the *difference* between two
snapshots. That way the simulator needs no per-window bookkeeping of its own.
"""

from collections.abc import Callable

from bottleneck.domain.reading import Reading
from bottleneck.sim.line import Line


class Monitor:
    def __init__(self, line: Line, interval: float, sink: Callable[[Reading], None]) -> None:
        if interval <= 0:
            raise ValueError(f"interval must be > 0, got {interval}")
        self.line = line
        self.interval = interval
        self.sink = sink
        self._last_t = 0.0
        # Per station: (arrivals, completed, busy_time, blocked_time) at the last tick.
        self._last = {st.name: (0, 0, 0.0, 0.0) for st in line.stations}

    def start(self) -> None:
        """Begin ticking. Call before `line.run`."""
        self.line.engine.schedule(self.interval, self._tick)

    def _tick(self) -> None:
        now = self.line.engine.now
        window = now - self._last_t
        for st in self.line.stations:
            st._accumulate()  # bring busy/blocked integrals up to "now"
            arrivals, completed, busy, blocked = self._last[st.name]
            self.sink(
                Reading(
                    station=st.name,
                    t=now,
                    window=window,
                    queue_len=len(st.buffer),
                    arrivals=st.arrivals - arrivals,
                    completions=st.completed - completed,
                    busy_time=st.busy_time - busy,
                    blocked_time=st.blocked_time - blocked,
                )
            )
            self._last[st.name] = (st.arrivals, st.completed, st.busy_time, st.blocked_time)
        self._last_t = now
        self.line.engine.schedule(self.interval, self._tick)
