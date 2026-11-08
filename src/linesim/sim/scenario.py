"""Time-varying scenarios: change a station's speed mid-run (fatigue, breakdown, setup)."""

from linesim.sim.line import Line


def slow_down(
    line: Line, station: str, at: float, factor: float, duration: float | None = None
) -> None:
    """From time `at`, every service time at `station` is multiplied by `factor`.

    factor > 1 slows the station down, factor < 1 speeds it up. Items already in
    service keep the duration they were given. With `duration`, the station recovers at
    `at + duration`; without it the slowdown is permanent.
    """
    if factor <= 0:
        raise ValueError(f"factor must be > 0, got {factor}")
    target = next((s for s in line.stations if s.name == station), None)
    if duration is not None and duration <= 0:
        raise ValueError(f"duration must be > 0, got {duration}")
    if target is None:
        raise ValueError(f"unknown station {station!r}")

    def apply() -> None:
        original = target.service_time
        target.service_time = lambda: original() * factor
        if duration is not None:
            line.engine.schedule(duration, lambda: setattr(target, "service_time", original))

    line.engine.schedule(at - line.engine.now, apply)
