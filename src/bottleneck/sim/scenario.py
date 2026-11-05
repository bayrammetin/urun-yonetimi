"""Time-varying scenarios: change a station's speed mid-run (fatigue, breakdown, setup)."""

from bottleneck.sim.line import Line


def slow_down(line: Line, station: str, at: float, factor: float) -> None:
    """From time `at`, every service time at `station` is multiplied by `factor`.

    factor > 1 slows the station down, factor < 1 speeds it up. Items already in
    service keep the duration they were given.
    """
    if factor <= 0:
        raise ValueError(f"factor must be > 0, got {factor}")
    target = next((s for s in line.stations if s.name == station), None)
    if target is None:
        raise ValueError(f"unknown station {station!r}")

    def apply() -> None:
        original = target.service_time
        target.service_time = lambda: original() * factor

    line.engine.schedule(at - line.engine.now, apply)
