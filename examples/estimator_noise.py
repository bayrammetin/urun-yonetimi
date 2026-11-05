"""Experiment: how far are lambda_hat / mu_hat from the truth, for different alpha?

Prints the ratio estimate/true (mean and p10/p50/p90) on the calm part of the scenario
(before the slowdown). Reuses the true-rate helper from calibration.py.

Run: python -m uv run python examples/estimator_noise.py
"""

import statistics

from calibration import SCENARIO, true_rates

from bottleneck.backtest import run_scenario
from bottleneck.forecast.alerts import AlertConfig
from bottleneck.forecast.estimator import Estimator


def spread(x: list[float]) -> list[float]:
    return [round(v, 2) for v in statistics.quantiles(x, n=10)[::4]]


def main() -> None:
    for alpha in (0.2, 0.05, 0.02):
        lam_ratio: list[float] = []
        mu_ratio: list[float] = []
        for seed in range(10):
            by_station: dict[str, list] = {}
            for r in run_scenario(SCENARIO, AlertConfig(), seed).readings:
                by_station.setdefault(r.station, []).append(r)
            for name, series in by_station.items():
                est = Estimator(alpha)
                for r in series:
                    e = est.update(r)
                    if 100 < r.t < SCENARIO.slow[1] and e.mu_hat:  # type: ignore[index]
                        lam, mu = true_rates(SCENARIO, ord(name) - ord("A"), r.t)
                        lam_ratio.append(e.lambda_hat / lam)
                        mu_ratio.append(e.mu_hat / mu)
        print(
            f"alpha={alpha}: lambda_hat/true mean={statistics.mean(lam_ratio):.2f} "
            f"p10/p50/p90={spread(lam_ratio)} | mu_hat/true mean={statistics.mean(mu_ratio):.2f} "
            f"p10/p50/p90={spread(mu_ratio)}"
        )


if __name__ == "__main__":
    main()
