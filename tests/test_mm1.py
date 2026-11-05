"""Validate the engine + station against closed-form M/M/1 results.

For arrival rate lam and service rate mu (rho = lam/mu < 1):
    utilization  = rho
    Lq (avg queue length, excluding the one in service) = rho^2 / (1 - rho)
    W  (avg time in system) = 1 / (mu - lam)
"""

import random

import pytest

from bottleneck.domain.buffer import Item
from bottleneck.sim.distributions import exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.station import Station


def run_mm1(lam: float, mu: float, n_items: int, seed: int) -> tuple[Station, float, float]:
    rng = random.Random(seed)
    engine = Engine()
    sojourns: list[float] = []
    station = Station(
        "A",
        engine,
        exponential(1 / mu, rng),
        on_complete=lambda item: sojourns.append(engine.now - item.created_at),
    )
    next_arrival = exponential(1 / lam, rng)
    count = 0

    def arrival() -> None:
        nonlocal count
        count += 1
        station.arrive(Item(count, engine.now))
        if count < n_items:
            engine.schedule(next_arrival(), arrival)

    engine.schedule(next_arrival(), arrival)
    engine.run()
    station._accumulate()  # close the last interval
    return station, engine.now, sum(sojourns) / len(sojourns)


@pytest.mark.parametrize("rho", [0.5, 0.8])
def test_matches_mm1_theory(rho: float) -> None:
    mu = 1.0
    lam = rho * mu
    station, elapsed, mean_w = run_mm1(lam, mu, n_items=200_000, seed=7)

    assert station.busy_time / elapsed == pytest.approx(rho, rel=0.03)
    assert station.queue_area / elapsed == pytest.approx(rho**2 / (1 - rho), rel=0.08)
    assert mean_w == pytest.approx(1 / (mu - lam), rel=0.08)


def test_same_seed_gives_identical_results() -> None:
    a = run_mm1(0.5, 1.0, 1000, seed=3)
    b = run_mm1(0.5, 1.0, 1000, seed=3)
    assert a[1:] == b[1:]
