"""Rate estimation from Readings (ADR-009).

Per window we measure two rates and smooth them with an EWMA:
    lambda = arrivals / window            (how fast work arrives)
    mu     = completions / busy_time      (how fast the station *could* work)

For mu we smooth the numerator and denominator separately and divide afterwards. Smoothing
the per-window ratio is far noisier: a 1-minute window often holds 0 or 1 completions, so
the ratio jumps between 0 and large values (backtest: >90% false alarms that way).

mu is capacity, not throughput. In a stable line throughput equals the arrival rate, so
it would hide the bottleneck. Dividing by busy time ignores idle and blocked time.

EWMA:  x_hat <- alpha * x + (1 - alpha) * x_hat. Small alpha = smooth but slow to react.
"""

from dataclasses import dataclass

from bottleneck.domain.reading import Reading


@dataclass(frozen=True)
class Estimate:
    station: str
    t: float
    lambda_hat: float
    mu_hat: float | None  # None until the station has been busy at all
    queue_len: int
    n_readings: int
    # Evidence behind the rates: roughly how many events fall inside the EWMA memory
    # (smoothed per-window count / alpha). Few events = a noisy, untrustworthy estimate.
    arrivals_eff: float = 0.0
    completions_eff: float = 0.0


class Estimator:
    def __init__(self, alpha: float = 0.05) -> None:
        if not 0 < alpha <= 1:
            raise ValueError(f"alpha must be in (0, 1], got {alpha}")
        self.alpha = alpha
        self._lam: dict[str, float] = {}
        self._done: dict[str, float] = {}  # smoothed completions per window
        self._busy: dict[str, float] = {}  # smoothed busy time per window
        self._n: dict[str, int] = {}

    def _smooth(self, store: dict[str, float], station: str, sample: float) -> float:
        prev = store.get(station)
        store[station] = sample if prev is None else self.alpha * sample + (1 - self.alpha) * prev
        return store[station]

    def update(self, r: Reading) -> Estimate:
        lam = self._smooth(self._lam, r.station, r.arrivals / r.window)
        done = self._smooth(self._done, r.station, r.completions)
        busy = self._smooth(self._busy, r.station, r.busy_time)
        mu = done / busy if busy > 0 else None
        self._n[r.station] = self._n.get(r.station, 0) + 1
        return Estimate(
            station=r.station,
            t=r.t,
            lambda_hat=lam,
            mu_hat=mu,
            queue_len=r.queue_len,
            n_readings=self._n[r.station],
            arrivals_eff=lam * r.window / self.alpha,
            completions_eff=done / self.alpha,
        )
