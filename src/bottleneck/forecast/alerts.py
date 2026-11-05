"""Turn estimates into proactive alerts with an action suggestion (ADR-010).

Every alert carries the numbers it was computed from, so it can be explained.
"""

from dataclasses import dataclass

from bottleneck.domain.reading import Reading
from bottleneck.forecast.estimator import Estimate, Estimator
from bottleneck.forecast.projection import time_to_threshold


@dataclass(frozen=True)
class AlertConfig:
    buffer_capacity: int | None = None  # None = unbounded
    capacity_fraction: float = 0.9  # bounded: alarm level = fraction * capacity
    unbounded_level: int = 20  # unbounded: alarm level in items
    horizon: float = 30.0  # look-ahead window (1 time unit = 1 minute)
    alpha: float = 0.2
    warmup: int = 20  # readings before a station may alarm (estimates start noisy)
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
    eta: float  # time until the threshold is reached; 0 = already there
    threshold: float
    estimate: Estimate
    suggestion: str


def _suggest(station: str, eta: float, lam: float, mu: float) -> str:
    if eta == 0:
        return (
            f"Station {station} is already congested: bring its speed to at least the "
            f"arrival rate or slow the input."
        )
    speed_up = (lam / mu - 1) * 100
    slow_input = (1 - mu / lam) * 100
    return (
        f"Congestion expected at station {station} in ~{eta:.0f} min: "
        f"raise its speed by {speed_up:.0f}% or slow the input by {slow_input:.0f}%."
    )


class AlertEngine:
    """Feed it Readings in time order; it returns an Alert when one should be raised."""

    def __init__(self, config: AlertConfig | None = None) -> None:
        self.config = config or AlertConfig()
        self.estimator = Estimator(alpha=self.config.alpha)
        self._active: set[str] = set()  # stations currently alarming (no repeats)
        self._calm: dict[str, int] = {}
        self._risky_run: dict[str, int] = {}

    def feed(self, reading: Reading) -> Alert | None:
        cfg = self.config
        est = self.estimator.update(reading)
        if est.mu_hat is None or est.mu_hat <= 0 or est.n_readings < cfg.warmup:
            return None
        eta = time_to_threshold(est.queue_len, cfg.threshold, est.lambda_hat, est.mu_hat)
        risky = eta is not None and eta <= cfg.horizon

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
            suggestion=_suggest(name, eta, est.lambda_hat, est.mu_hat),
        )
