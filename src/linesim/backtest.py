"""Backtest the alerting on simulated lines where the truth is known (ADR-011).

Ground truth: a *crossing* is the moment a station's queue first reaches the alarm
threshold (re-armed once the queue falls back to half the threshold).
  - early warning : an alert raised BEFORE the crossing, within the horizon
  - missed        : crossing with no early warning
  - false alarm   : alert with no crossing at that station within the horizon after it
      - near miss : a false alarm whose queue still got close (>= near_fraction of the
                    threshold) within the horizon: the warning was not baseless
      - pure false alarm: the queue stayed well below the threshold
Lead time = crossing time - alert time (how much notice the operator got).
"""

import random
import statistics
import string
from dataclasses import dataclass, field

from linesim.domain.reading import Reading
from linesim.forecast.alerts import Alert, AlertConfig, AlertEngine
from linesim.sim.distributions import exponential
from linesim.sim.engine import Engine
from linesim.sim.line import Line
from linesim.sim.monitor import Monitor
from linesim.sim.scenario import slow_down


@dataclass(frozen=True)
class Scenario:
    means: list[float]
    arrival: float
    until: float = 2_000.0
    buffer: int | None = None
    slow: tuple[str, float, float] | None = None  # (station, at, factor)
    interval: float = 1.0
    slow_for: float | None = None  # slowdown length; None = permanent


@dataclass
class RunResult:
    readings: list[Reading] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)


def run_scenario(sc: Scenario, config: AlertConfig, seed: int) -> RunResult:
    """Simulate once, feeding readings to the alert engine as they are produced."""
    rng = random.Random(seed)
    names = string.ascii_uppercase
    stations = [(name, exponential(m, rng)) for name, m in zip(names, sc.means, strict=False)]
    line = Line(Engine(), exponential(sc.arrival, rng), stations, sc.buffer)
    if sc.slow is not None:
        slow_down(line, *sc.slow, duration=sc.slow_for)
    engine = AlertEngine(config)
    result = RunResult()

    def on_reading(r: Reading) -> None:
        result.readings.append(r)
        alert = engine.feed(r)
        if alert is not None:
            result.alerts.append(alert)

    Monitor(line, sc.interval, on_reading).start()
    line.run(until=sc.until)
    return result


def find_crossings(readings: list[Reading], threshold: float) -> dict[str, list[float]]:
    """Times at which each station's queue reached `threshold` (rising edges)."""
    crossings: dict[str, list[float]] = {}
    armed: dict[str, bool] = {}
    for r in readings:
        if armed.setdefault(r.station, True) and r.queue_len >= threshold:
            crossings.setdefault(r.station, []).append(r.t)
            armed[r.station] = False
        elif r.queue_len <= threshold / 2:
            armed[r.station] = True
    return crossings


@dataclass(frozen=True)
class BacktestResult:
    runs: int
    crossings: int
    early_warnings: int
    missed: int
    alerts: int
    false_alarms: int
    near_misses: int  # subset of false_alarms
    lead_times: list[float]

    @property
    def miss_rate(self) -> float:
        return self.missed / self.crossings if self.crossings else 0.0

    @property
    def false_alarm_rate(self) -> float:
        return self.false_alarms / self.alerts if self.alerts else 0.0

    @property
    def pure_false_alarms(self) -> int:
        return self.false_alarms - self.near_misses

    @property
    def pure_false_alarm_rate(self) -> float:
        return self.pure_false_alarms / self.alerts if self.alerts else 0.0

    @property
    def median_lead(self) -> float | None:
        return statistics.median(self.lead_times) if self.lead_times else None


def evaluate(
    results: list[RunResult], config: AlertConfig, near_fraction: float = 0.75
) -> BacktestResult:
    n_cross = early = n_alerts = false_alarms = near_misses = 0
    leads: list[float] = []
    for res in results:
        crossings = find_crossings(res.readings, config.threshold)
        n_cross += sum(len(v) for v in crossings.values())
        n_alerts += len(res.alerts)
        for station, times in crossings.items():
            for tc in times:
                warned = [
                    tc - a.t_raised
                    for a in res.alerts
                    if a.station == station and 0 < tc - a.t_raised <= config.horizon
                ]
                if warned:
                    early += 1
                    leads.append(max(warned))  # earliest warning
        for a in res.alerts:
            hit = any(
                0 <= tc - a.t_raised <= config.horizon for tc in crossings.get(a.station, [])
            )
            if hit:
                continue
            false_alarms += 1
            peak = max(
                (
                    x.queue_len
                    for x in res.readings
                    if x.station == a.station and a.t_raised <= x.t <= a.t_raised + config.horizon
                ),
                default=0,
            )
            near_misses += peak >= near_fraction * config.threshold
    return BacktestResult(
        runs=len(results),
        crossings=n_cross,
        early_warnings=early,
        missed=n_cross - early,
        alerts=n_alerts,
        false_alarms=false_alarms,
        near_misses=near_misses,
        lead_times=leads,
    )


def backtest(
    sc: Scenario, config: AlertConfig, seeds: range | list[int], near_fraction: float = 0.75
) -> BacktestResult:
    return evaluate([run_scenario(sc, config, s) for s in seeds], config, near_fraction)


def format_backtest(r: BacktestResult, horizon: float) -> str:
    lead = f"{r.median_lead:.1f}" if r.median_lead is not None else "n/a"
    return "\n".join(
        [
            f"runs: {r.runs}   crossings: {r.crossings}   alerts: {r.alerts}",
            f"early warnings: {r.early_warnings}   missed: {r.missed} ({r.miss_rate:.0%})",
            f"false alarms: {r.false_alarms} ({r.false_alarm_rate:.0%} of alerts): "
            f"{r.near_misses} near misses, {r.pure_false_alarms} pure "
            f"({r.pure_false_alarm_rate:.0%} of alerts)",
            f"median lead time: {lead} min (horizon {horizon:.0f})",
        ]
    )
