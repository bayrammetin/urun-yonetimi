import pytest

from linesim.domain.reading import Reading
from linesim.sim.distributions import constant
from linesim.sim.engine import Engine
from linesim.sim.line import Line
from linesim.sim.monitor import Monitor
from linesim.sim.scenario import slow_down


def collect(line: Line, interval: float, until: float) -> list[Reading]:
    readings: list[Reading] = []
    Monitor(line, interval, readings.append).start()
    line.run(until=until)
    return readings


def test_readings_per_station_per_interval() -> None:
    line = Line(Engine(), constant(10), [("A", constant(2)), ("B", constant(3))])
    readings = collect(line, interval=20, until=100)
    assert len(readings) == 5 * 2
    assert {r.station for r in readings} == {"A", "B"}
    assert all(r.window == pytest.approx(20) for r in readings)


def test_reading_deltas_add_up_to_station_totals() -> None:
    line = Line(Engine(), constant(10), [("A", constant(2)), ("B", constant(3))])
    readings = collect(line, interval=7, until=100)
    for st in line.stations:
        mine = [r for r in readings if r.station == st.name]
        # The last partial window (after the final tick) is not reported.
        assert sum(r.arrivals for r in mine) <= st.arrivals
        assert sum(r.completions for r in mine) <= st.completed
        assert sum(r.arrivals for r in mine) >= st.arrivals - 1
        assert sum(r.completions for r in mine) >= st.completed - 1


def test_queue_len_is_visible_in_readings() -> None:
    # Arrivals every 1, service 4: the queue at A grows steadily.
    line = Line(Engine(), constant(1), [("A", constant(4))])
    readings = collect(line, interval=10, until=50)
    queues = [r.queue_len for r in readings]
    assert queues == sorted(queues)
    assert queues[-1] > queues[0] > 0


def test_invalid_interval() -> None:
    line = Line(Engine(), constant(1), [("A", constant(1))])
    with pytest.raises(ValueError):
        Monitor(line, 0, lambda r: None)


def test_slow_down_changes_service_time_from_that_moment() -> None:
    line = Line(Engine(), constant(10), [("A", constant(2))])
    slow_down(line, "A", at=50, factor=3)
    readings = collect(line, interval=10, until=100)
    early = [r for r in readings if r.t <= 50]
    late = [r for r in readings if r.t >= 70]
    assert all(r.busy_time <= 2 for r in early)
    assert any(r.busy_time == pytest.approx(6) for r in late)


def test_slow_down_rejects_bad_input() -> None:
    line = Line(Engine(), constant(1), [("A", constant(1))])
    with pytest.raises(ValueError):
        slow_down(line, "Z", at=1, factor=2)
    with pytest.raises(ValueError):
        slow_down(line, "A", at=1, factor=0)


def test_slow_down_with_duration_recovers() -> None:
    line = Line(Engine(), constant(10), [("A", constant(2))])
    slow_down(line, "A", at=30, factor=3, duration=30)
    readings = collect(line, interval=10, until=120)
    during = [r for r in readings if 50 <= r.t <= 60]
    after = [r for r in readings if r.t >= 100]
    assert any(r.busy_time == pytest.approx(6) for r in during)
    assert all(r.busy_time <= 2 for r in after)


def test_slow_down_rejects_bad_duration() -> None:
    line = Line(Engine(), constant(1), [("A", constant(1))])
    with pytest.raises(ValueError):
        slow_down(line, "A", at=1, factor=2, duration=0)
