"""5-station line with one slow station. Run: python -m uv run python examples/demo_line.py"""

import random

from bottleneck.sim.distributions import exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.line import Line, find_bottleneck

rng = random.Random(42)
means = {"A": 4, "B": 5, "C": 8, "D": 3, "E": 4}  # mean service time per item
line = Line(
    Engine(),
    arrival_time=exponential(6, rng),
    stations=[(name, exponential(m, rng)) for name, m in means.items()],
)
stats = line.run(until=10_000)

print(f"{'station':<8}{'mean svc':>9}{'util':>8}{'avg queue':>11}{'done':>7}")
for s in stats:
    print(f"{s.name:<8}{means[s.name]:>9}{s.utilization:>8.2f}{s.avg_queue:>11.1f}{s.completed:>7}")
print(f"\nBottleneck: {find_bottleneck(stats).name}  |  line throughput: "
      f"{line.exited / line.engine.now:.3f} items/time (arrivals: {1 / 6:.3f})")
