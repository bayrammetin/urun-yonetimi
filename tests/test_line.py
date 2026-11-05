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


def test_blocking_trace_with_bounded_buffers() -> None:
    # Arrivals every 2; A takes 1, B takes 10; every buffer holds 1 item.
    # t=3 item1 -> B | t=5 item2 -> B's buffer | t=7 item3 done, B buffer full -> A BLOCKED
    # t=8 item4 -> A's buffer | t=10,12 arrivals rejected (A busy+full) | t=13 B frees up.
    line = Line(Engine(), constant(2), [("A", constant(1)), ("B", constant(10))], buffer_capacity=1)
    a, b = line.stations
    line.run(until=12)
    assert a.blocked_item is not None and a.blocked_item.id == 3
    assert len(b.buffer) == 1 and len(a.buffer) == 1
    assert line.rejected == 2
    assert line.exited == 0

    line.engine.run(until=13.5)  # B finishes item1 at t=13 and the block clears
    assert line.exited == 1
    assert a.blocked_item is None
    assert a.blocked_time == pytest.approx(6)  # blocked from t=7 to t=13


def test_item_conservation_and_capacity_respected() -> None:
    # Random bounded line: every arrival is rejected, finished, or still inside.
    # (Buffer.put raises OverflowError if capacity were ever violated.)
    rng = random.Random(5)
    stations = [(n, exponential(m, rng)) for n, m in [("A", 4), ("B", 8), ("C", 3)]]
    line = Line(Engine(), exponential(5, rng), stations, buffer_capacity=3)
    line.run(until=5_000)
    inside = sum(len(s.buffer) + (1 if s.busy else 0) for s in line.stations)
    assert line._next_id == line.rejected + line.exited + inside


def test_blocking_spreads_upstream_from_bottleneck() -> None:
    # B is the bottleneck. With small buffers A fills up and gets blocked; C starves.
    rng = random.Random(9)
    stations = [(n, exponential(m, rng)) for n, m in [("A", 3), ("B", 8), ("C", 3)]]
    line = Line(Engine(), exponential(5, rng), stations, buffer_capacity=3)
    stats = {s.name: s for s in line.run(until=20_000)}
    assert stats["A"].blocked > 0.1
    assert stats["B"].blocked == 0 or stats["B"].blocked < stats["A"].blocked
    assert stats["C"].utilization < 0.5
    assert line.exited / line.engine.now == pytest.approx(1 / 8, rel=0.06)


def test_bottleneck_found_with_bounded_buffers() -> None:
    # Regression: with small buffers, queue length alone pointed at the station before C.
    rng = random.Random(42)
    means = {"A": 4, "B": 5, "C": 8, "D": 3, "E": 4}
    stations = [(name, exponential(m, rng)) for name, m in means.items()]
    line = Line(Engine(), exponential(6, rng), stations, buffer_capacity=5)
    assert find_bottleneck(line.run(until=10_000)).name == "C"
