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


def jittered(mean: float, rng: random.Random, spread: float = 0.5) -> Sampler:
    """Mean +/- a small uniform wobble: every item takes a slightly different time, but never
    wildly different (unlike `exponential`). Used by the live dashboard so the line feels alive.
    """
    if mean <= 0:
        raise ValueError("mean must be > 0")
    if spread < 0:
        raise ValueError("spread must be >= 0")
    floor = 0.1 * mean
    return lambda: max(floor, mean + rng.uniform(-spread, spread))
