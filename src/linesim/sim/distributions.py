"""Service-time distributions. Each returns a zero-argument sampler.

All randomness comes from an explicit seeded `random.Random`, never the global one,
so a run is reproducible from its seed.
"""

import random
from collections.abc import Callable

Sampler = Callable[[], float]


def constant(value: float) -> Sampler:
    if value <= 0:
        raise ValueError("value must be > 0")
    return lambda: value


def exponential(mean: float, rng: random.Random) -> Sampler:
    """Memoryless times (the 'M' in M/M/1). Rate = 1/mean."""
    if mean <= 0:
        raise ValueError("mean must be > 0")
    return lambda: rng.expovariate(1.0 / mean)
