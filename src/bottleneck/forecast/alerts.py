"""Turn estimates into proactive alerts with an action suggestion (ADR-010).

Every alert carries the numbers it was computed from, so it can be explained.
"""

import random
from dataclasses import dataclass
from typing import Literal

from bottleneck.domain.reading import Reading
from bottleneck.forecast.estimator import Estimate, Estimator
from bottleneck.forecast.montecarlo import overflow_probability
from bottleneck.forecast.projection import time_to_threshold


@dataclass(frozen=True)
class AlertConfig:
    buffer_capacity: int | None = None  # None = unbounded
    capacity_fraction: float = 0.9  # bounded: alarm level = fraction * capacity
    unbounded_level: int = 20  # unbounded: alarm level in items
    horizon: float = 30.0  # look-ahead window (1 time unit = 1 minute)
    alpha: float = 0.05
    warmup: int = 20  # readings before a station may alarm (estimates start noisy)
    # Reliability gate: a station may only alarm when both its arrival and completion rates
    # rest on at least this many events (see Estimate.*_eff). 0 disables the gate.
    min_events: float = 0.0
    # "fluid": alarm if the trend line reaches the threshold within the horizon.
    # "montecarlo": alarm if the simulated probability of reaching it is >= prob_threshold.
    method: Literal["fluid", "montecarlo"] = "fluid"
    prob_threshold: float = 0.5
    mc_paths: int = 200
    mc_uncertainty: bool = False  # also sample lambda/mu from their estimation uncertainty
    seed: int = 0  # Monte Carlo draws are reproducible
    confirm: int = 5  # consecutive risky readings required before alarming (debounce)
    rearm: int = 5  # consecutive calm readings before the same station may alarm again

    @property
    def threshold(self) -> float:
        if self.buffer_capacity is None:
            return float(self.unbounded_level)
        return self.capacity_fraction * self.buffer_capacity


@dataclass(frozen=True)
class Alert:
    station: str
    t_raised: float
    eta: float  # time until the threshold is reached; 0 = already there (MC: median)
    threshold: float
    estimate: Estimate
    suggestion: str
    probability: float | None = None  # Monte Carlo only: P(threshold reached within horizon)


def _pct(x: float, cap: float = 200.0) -> str:
    """Percentages from noisy rates can explode (mu_hat ~ 0); show a cap instead."""
    return f">{cap:.0f}%" if x > cap else f"{x:.0f}%"


def _suggest(station: str, eta: float, lam: float, mu: float, prob: float | None) -> str:
    if eta == 0:
        return (
            f"Station {station} is already congested: bring its speed to at least the "
            f"arrival rate or slow the input."
        )
    lead = f"Congestion expected at station {station} in ~{eta:.0f} min"
    if prob is not None:
        lead = f"{prob:.0%} chance of congestion at station {station} (median ~{eta:.0f} min)"
    if lam <= mu:
        return f"{lead}: rates are close, so watch the queue and keep spare capacity ready."
    speed_up = (lam / mu - 1) * 100
    slow_input = (1 - mu / lam) * 100
    return f"{lead}: raise its speed by {_pct(speed_up)} or slow the input by {_pct(slow_input)}."


class AlertEngine:
    """Feed it Readings in time order; it returns an Alert when one should be raised."""

    def __init__(self, config: AlertConfig | None = None) -> None:
        self.config = config or AlertConfig()
        self.estimator = Estimator(alpha=self.config.alpha)
        self._active: set[str] = set()  # stations currently alarming (no repeats)
        self._calm: dict[str, int] = {}
        self._risky_run: dict[str, int] = {}
        self._rng = random.Random(self.config.seed)

    def _assess(self, est: Estimate) -> tuple[bool, float | None, float | None]:
        """Returns (risky, eta, probability) for the configured method."""
        cfg = self.config
        assert est.mu_hat is not None
        if min(est.arrivals_eff, est.completions_eff) < cfg.min_events:
            return False, None, None
        if cfg.method == "fluid":
            eta = time_to_threshold(est.queue_len, cfg.threshold, est.lambda_hat, est.mu_hat)
            return eta is not None and eta <= cfg.horizon, eta, None
        events = (
            (max(est.arrivals_eff, 1.0), max(est.completions_eff, 1.0))
            if cfg.mc_uncertainty
            else (None, None)
        )
        fc = overflow_probability(
            est.queue_len, cfg.threshold, est.lambda_hat, est.mu_hat, cfg.horizon,
            self._rng, cfg.mc_paths, lam_events=events[0], mu_events=events[1],
        )
        return fc.probability >= cfg.prob_threshold, fc.median_hit_time, fc.probability

    def feed(self, reading: Reading) -> Alert | None:
        cfg = self.config
        est = self.estimator.update(reading)
        if est.mu_hat is None or est.mu_hat <= 0 or est.n_readings < cfg.warmup:
            return None
        risky, eta, prob = self._assess(est)

        name = reading.station
        self._risky_run[name] = self._risky_run.get(name, 0) + 1 if risky else 0
        if not risky:
            if name in self._active:
                self._calm[name] = self._calm.get(name, 0) + 1
                if self._calm[name] >= cfg.rearm:
                    self._active.discard(name)
            return None
        self._calm[name] = 0
        if name in self._active or self._risky_run[name] < cfg.confirm:
            return None
        self._active.add(name)
        assert eta is not None
        return Alert(
            station=name,
            t_raised=reading.t,
            eta=eta,
            threshold=cfg.threshold,
            estimate=est,
            suggestion=_suggest(name, eta, est.lambda_hat, est.mu_hat, prob),
            probability=prob,
        )
