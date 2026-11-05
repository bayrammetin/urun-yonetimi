"""Monte Carlo overflow probability (ADR-011, second stage).

The fluid projection answers "when, if the averages hold?". It cannot say how likely a
queue is to reach a level when rates are random. Here we simulate the queue forward many
times as an M/M/1 with the estimated rates and count how often it hits the threshold
within the horizon:

    P(overflow) = (paths that reach the threshold) / (all paths)

Optionally each path also draws its own lambda and mu from a Gamma distribution centred
on the estimate. Few observed events -> wide Gamma -> honest uncertainty about the rates
themselves, not just about individual arrivals and services.

Self-contained (no simulator import): it only needs numbers.
"""

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class OverflowForecast:
    probability: float
    median_hit_time: float | None  # median time to threshold among paths that reach it


def _first_hit(
    waiting: int, threshold: float, lam: float, mu: float, horizon: float, rng: random.Random
) -> float | None:
    """One path (Gillespie): time the queue reaches `threshold`, or None within horizon."""
    t = 0.0
    busy = waiting > 0  # an item is in service whenever others are waiting
    while True:
        rate = lam + (mu if busy else 0.0)
        t += rng.expovariate(rate)
        if t > horizon:
            return None
        if rng.random() * rate < lam:  # an arrival
            if busy:
                waiting += 1
                if waiting >= threshold:
                    return t
            else:
                busy = True
        elif waiting > 0:  # a departure; the next waiting item enters service
            waiting -= 1
        else:
            busy = False


def overflow_probability(
    waiting: int,
    threshold: float,
    lam: float,
    mu: float,
    horizon: float,
    rng: random.Random,
    n_paths: int = 200,
    lam_events: float | None = None,
    mu_events: float | None = None,
) -> OverflowForecast:
    """Probability that the queue reaches `threshold` within `horizon`.

    `lam_events` / `mu_events`: how many observations the rates rest on. If given, each
    path draws its rate from Gamma(shape=events, mean=estimate).
    """
    if waiting >= threshold:
        return OverflowForecast(1.0, 0.0)
    if lam <= 0 or mu <= 0:
        return OverflowForecast(0.0, None)

    # Cheap exit: reaching the threshold needs at least (threshold - waiting) arrivals. If
    # that is far beyond what Poisson arrivals can deliver, the probability is ~0.
    lam_hi = lam * (1 + 4 / math.sqrt(lam_events)) if lam_events else lam
    mean_arrivals = lam_hi * horizon
    if threshold - waiting > mean_arrivals + 6 * math.sqrt(mean_arrivals) + 6:
        return OverflowForecast(0.0, None)

    hits: list[float] = []
    for _ in range(n_paths):
        lam_i = rng.gammavariate(lam_events, lam / lam_events) if lam_events else lam
        mu_i = rng.gammavariate(mu_events, mu / mu_events) if mu_events else mu
        hit = _first_hit(waiting, threshold, lam_i, mu_i, horizon, rng)
        if hit is not None:
            hits.append(hit)
    hits.sort()
    median = hits[len(hits) // 2] if hits else None
    return OverflowForecast(len(hits) / n_paths, median)
