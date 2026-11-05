"""5-station line with one slow station, unbounded vs bounded buffers.

Run: python -m uv run python examples/demo_line.py
"""

import random

from bottleneck.sim.distributions import exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.line import Line, find_bottleneck

means = {"A": 4, "B": 5, "C": 8, "D": 3, "E": 4}  # mean service time per item


def simulate(buffer_capacity: int | None) -> None:
    rng = random.Random(42)
    line = Line(
        Engine(),
        arrival_time=exponential(6, rng),
        stations=[(name, exponential(m, rng)) for name, m in means.items()],
        buffer_capacity=buffer_capacity,
    )
    stats = line.run(until=10_000)
    print(f"\n=== buffer capacity: {buffer_capacity or 'unbounded'} ===")
    print(f"{'station':<8}{'mean svc':>9}{'util':>7}{'blocked':>9}{'avg queue':>11}")
    for s in stats:
        print(
            f"{s.name:<8}{means[s.name]:>9}{s.utilization:>7.2f}{s.blocked:>9.2f}"
            f"{s.avg_queue:>11.1f}"
        )
    print(
        f"bottleneck: {find_bottleneck(stats).name} | exited: {line.exited} "
        f"| rejected at entry: {line.rejected}"
    )


simulate(None)
simulate(5)
