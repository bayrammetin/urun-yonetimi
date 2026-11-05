import random

import pytest

from bottleneck.sim.distributions import constant, exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.line import Line, find_bottleneck


def make_line(means: list[float], arrival_mean: float, seed: int = 1) -> Line:
    rng = random.Random(seed)
    stations = [(chr(ord("A") + i), exponential(m, rng)) for i, m in enumerate(means)]
    return Line(Engine(), exponential(arrival_mean, rng), stations)


def test_deterministic_line_flows_items_through_in_order() -> None:
    # Arrivals every 10, stations take 2 and 3: no queues, every item exits.
    line = Line(Engine(), constant(10), [("A", constant(2)), ("B", constant(3))])
    stats = line.run(until=100)
    # Items arrive at t=10..100; the t=100 one has only just entered A, so 9 have exited.
    assert line.exited == 9
    assert all(s.avg_queue == 0 for s in stats)
    assert stats[0].utilization == pytest.approx(9 * 2 / 100)
    assert stats[1].utilization == pytest.approx(9 * 3 / 100)


def test_slowest_station_is_found_as_bottleneck() -> None:
    # Arrival every ~6; C needs ~8 per item -> rho_C > 1, the others are stable.
    line = make_line([4, 5, 8, 3, 4], arrival_mean=6)
    stats = line.run(until=20_000)
    assert find_bottleneck(stats).name == "C"
    by_name = {s.name: s for s in stats}
    assert by_name["C"].utilization > 0.97
    # Bottleneck caps throughput: roughly 1/8 items per time unit leave the line.
    assert line.exited / line.engine.now == pytest.approx(1 / 8, rel=0.05)


def test_stable_line_has_no_runaway_queue() -> None:
    line = make_line([3, 4, 3], arrival_mean=6)
    stats = line.run(until=20_000)
    assert max(s.avg_queue for s in stats) < 2


def test_empty_line_is_rejected() -> None:
    with pytest.raises(ValueError):
        Line(Engine(), constant(1), [])
