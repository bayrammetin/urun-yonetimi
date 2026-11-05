"""Watch the event engine drive one station.

Run: python -m uv run python examples/demo_single_station.py
"""

import random

from bottleneck.domain.buffer import Item
from bottleneck.sim.distributions import exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.station import Station

rng = random.Random(42)
engine = Engine()
next_id = 0


def log(msg: str) -> None:
    print(f"t={engine.now:6.2f}  {msg:<28} queue={len(station.buffer)}  busy={station.busy}")


def done(item: Item) -> None:
    log(f"item{item.id} finished")


station = Station("A", engine, exponential(mean=4.0, rng=rng), on_complete=done)
arrival_time = exponential(mean=5.0, rng=rng)


def arrival() -> None:
    global next_id
    next_id += 1
    item = Item(next_id, engine.now)
    station.arrive(item)
    log(f"item{item.id} arrived")
    if next_id < 8:
        engine.schedule(arrival_time(), arrival)  # each arrival schedules the next one


engine.schedule(0, arrival)
engine.run()
