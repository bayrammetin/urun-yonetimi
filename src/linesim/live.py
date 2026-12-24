"""A simulation that can be advanced in small steps, for a live dashboard (ADR-017).

The dashboard calls `advance(dt)` on every refresh; everything else (state, history,
alerts, colors) lives here so it can be tested without any UI.
"""

import random
import string
from bisect import bisect_left
from dataclasses import dataclass, field
from typing import Literal

from linesim.backtest import Scenario
from linesim.control import Controller, Kind, Proposal
from linesim.domain.reading import Reading
from linesim.forecast.alerts import Alert, AlertConfig, AlertEngine
from linesim.forecast.estimator import Estimate
from linesim.forecast.projection import project_queue, time_to_threshold
from linesim.sim.distributions import exponential, jittered
from linesim.sim.engine import Engine
from linesim.sim.line import Line
from linesim.sim.monitor import Monitor
from linesim.sim.scenario import slow_down

Status = Literal["green", "yellow", "red"]

AUTO_STATIONS = (4, 6)
AUTO_MEANS = (3.0, 3.5, 4.0, 4.5, 5.0)


def resolve_means(means: list[float] | None, count: int | None, seed: int) -> list[float]:
    """Decide the line from what the user typed. Anything left blank is generated from the
    seed (not the simulation's own random stream), so the same inputs give the same line.

    - means given: they define the line; a `count` that disagrees is an error.
    - means blank: `count` stations, or 4-6 if the count is blank too.
    """
    if means:
        if count is not None and count != len(means):
            raise ValueError(f"{count} stations requested but {len(means)} service times given")
        return means
    rng = random.Random(seed)
    n = count if count is not None else rng.randint(*AUTO_STATIONS)
    return [rng.choice(AUTO_MEANS) for _ in range(n)]


RED_FACTOR = 1.5  # red above this multiple of the alarm level (20 -> 30)


def station_status(queue_len: int, threshold: float, capacity: int | None = None) -> Status:
    """Color by queue length. With the default alarm level 20: 0-20 green, 21-30 yellow,
    31 and up red. A bounded buffer that is completely full is always red (it cannot grow
    any further, so the upper band would never be reached)."""
    if queue_len > RED_FACTOR * threshold or (capacity is not None and queue_len >= capacity):
        return "red"
    if queue_len > threshold:
        return "yellow"
    return "green"


@dataclass
class LiveSession:
    scenario: Scenario
    config: AlertConfig
    seed: int = 42
    readings: list[Reading] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    # Live-only extras (all off by default, so a LiveSession still equals a plain backtest run):
    jitter: float | None = None  # service time = mean +/- jitter (None: exponential)
    respond: bool = False  # offer fixes for alerts and shake the line up now and then
    retry_after: float = 30.0
    calm_after: float = 60.0

    def __post_init__(self) -> None:
        # Same readings, grouped by station: the dashboard asks for these on every redraw.
        self._by_station: dict[str, list[Reading]] = {}
        sc = self.scenario
        rng = random.Random(self.seed)
        names = string.ascii_uppercase
        sampler = (lambda m: exponential(m, rng)) if self.jitter is None else (
            lambda m: jittered(m, rng, self.jitter)
        )
        stations = [(n, sampler(m)) for n, m in zip(names, sc.means, strict=False)]
        self.line = Line(Engine(), exponential(sc.arrival, rng), stations, sc.buffer)
        if sc.slow is not None:
            slow_down(self.line, *sc.slow, duration=sc.slow_for)
        self._alert_engine = AlertEngine(self.config)
        Monitor(self.line, sc.interval, self._on_reading).start()
        self.controller: Controller | None = None
        if self.respond:
            self.controller = Controller(
                self.line, self.config.threshold, self.seed, self.retry_after, self.calm_after
            )
        self.line.start()

    def _on_reading(self, r: Reading) -> None:
        self.readings.append(r)
        self._by_station.setdefault(r.station, []).append(r)
        alert = self._alert_engine.feed(r)
        if alert is not None:
            self.alerts.append(alert)
            if self.controller is not None:
                self.controller.on_alert(alert)

    @property
    def proposals(self) -> list[Proposal]:
        return self.controller.proposals if self.controller else []

    def accept(self, station: str, kind: Kind) -> None:
        assert self.controller is not None
        self.controller.accept(station, kind)

    def decline(self, station: str) -> None:
        assert self.controller is not None
        self.controller.decline(station)

    @property
    def now(self) -> float:
        return self.line.engine.now

    @property
    def names(self) -> list[str]:
        return [st.name for st in self.line.stations]

    def advance(self, dt: float, stop_on_proposal: bool = False) -> None:
        """Run the simulation `dt` minutes further.

        With `stop_on_proposal` it moves in one-minute steps and stops as soon as fixes are
        on offer, so the dashboard can wait for the operator's choice at exactly that moment.
        """
        if dt <= 0:
            raise ValueError(f"dt must be > 0, got {dt}")
        target = self.now + dt
        if not stop_on_proposal:
            self.line.engine.run(until=target)
            return
        while self.now < target:
            self.line.engine.run(until=min(self.now + 1.0, target))
            if self.proposals:
                return

    def latest_alert(self, station: str) -> Alert | None:
        return next((a for a in reversed(self.alerts) if a.station == station), None)

    def status(self, station: str) -> Status:
        if not self._by_station.get(station):
            return "green"
        return station_status(
            self.queue_now(station), self.config.threshold, self.config.buffer_capacity
        )

    def queue_now(self, station: str) -> int:
        """Queue length at the last reading (0 before the first one)."""
        readings = self._by_station.get(station)
        return readings[-1].queue_len if readings else 0

    def queue_history(self, station: str, since: float = 0.0) -> list[tuple[float, int]]:
        """(time, queue) points from `since` on. Readings are in time order, so a recent
        window costs the same however long the run is."""
        readings = self._by_station.get(station, [])
        start = bisect_left(readings, since, key=lambda r: r.t)
        return [(r.t, r.queue_len) for r in readings[start:]]

    def estimate(self, station: str) -> Estimate | None:
        """Latest lambda-hat / mu-hat for the station (None before its first reading)."""
        return self._alert_engine.estimates.get(station)

    def projection(self, station: str, speedup: float = 0.0) -> list[tuple[float, float]]:
        """Forecast points (absolute time, queue) from now to the horizon; [] if mu is unknown.

        `speedup` is a what-if: the forecast if the station worked that fraction faster
        (0.3 = 30% higher service rate). It only redraws the trend; the simulation is untouched.
        """
        est = self.estimate(station)
        if est is None or est.mu_hat is None:
            return []
        points = project_queue(
            est.queue_len, est.lambda_hat, est.mu_hat * (1 + speedup), self.config.horizon,
            self.config.buffer_capacity,
        )
        return [(est.t + dt, q) for dt, q in points]

    def time_to_alarm(self, station: str, speedup: float = 0.0) -> float | None:
        """Minutes until the alarm level is reached on the current trend (None: never)."""
        est = self.estimate(station)
        if est is None or est.mu_hat is None:
            return None
        return time_to_threshold(
            est.queue_len, self.config.threshold, est.lambda_hat, est.mu_hat * (1 + speedup)
        )

    def worst_station(self) -> str:
        """The station with the longest queue right now (first one on ties)."""
        return max(self.names, key=self.queue_now)
