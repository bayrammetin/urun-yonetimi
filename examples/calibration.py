"""Experiment: are the Monte Carlo probabilities calibrated, and is the estimator to blame?

For readings from simulated runs we compute P(queue reaches the threshold within the
horizon) twice with the same Monte Carlo: once with the TRUE rates (oracle, known only
because we built the scenario) and once with the rates the Estimator produced. Then we
compare both with what actually happened. If the oracle is calibrated but the estimated
version is not, the estimator is the problem; if both are off, the model is.

Run: python -m uv run python examples/calibration.py
"""

import random

from bottleneck.backtest import Scenario, run_scenario
from bottleneck.forecast.alerts import AlertConfig
from bottleneck.forecast.estimator import Estimator
from bottleneck.forecast.montecarlo import overflow_probability

BINS = [0.0, 0.05, 0.2, 0.4, 0.6, 0.8, 0.95, 1.0001]
SCENARIO = Scenario([4, 5, 4, 3, 4], 6, until=2000, slow=("C", 500, 3.0))
CONFIG = AlertConfig()
STEP = 3  # evaluate every 3rd reading
SEEDS = range(10)


def true_rates(sc: Scenario, index: int, t: float) -> tuple[float, float]:
    """True (lambda, mu) of station `index` at time t (unbounded buffers)."""

    def mu(j: int) -> float:
        mean = sc.means[j]
        if sc.slow and sc.slow[0] == chr(ord("A") + j) and t >= sc.slow[1]:
            mean *= sc.slow[2]
        return 1 / mean

    lam = min([1 / sc.arrival] + [mu(j) for j in range(index)])
    return lam, mu(index)


def main() -> None:
    horizon, theta = CONFIG.horizon, CONFIG.threshold
    rows: list[tuple[float, float, int]] = []  # (p_oracle, p_estimated, outcome)
    for seed in SEEDS:
        res = run_scenario(SCENARIO, CONFIG, seed)
        rng = random.Random(seed)
        by_station: dict[str, list] = {}
        for r in res.readings:
            by_station.setdefault(r.station, []).append(r)
        for name, series in by_station.items():
            idx = ord(name) - ord("A")
            est = Estimator(CONFIG.alpha)
            for k, r in enumerate(series):
                e = est.update(r)
                if k % STEP or k < CONFIG.warmup or r.queue_len >= theta or e.mu_hat is None:
                    continue
                future = [x.queue_len for x in series[k + 1 : k + 1 + int(horizon)]]
                if len(future) < horizon:
                    continue
                lam, mu = true_rates(SCENARIO, idx, r.t)
                p_or = overflow_probability(r.queue_len, theta, lam, mu, horizon, rng).probability
                p_es = overflow_probability(
                    r.queue_len, theta, e.lambda_hat, e.mu_hat, horizon, rng
                ).probability
                rows.append((p_or, p_es, int(max(future) >= theta)))

    base = sum(o for _, _, o in rows) / len(rows)
    print(f"{len(rows)} forecasts, event rate {base:.2%}\n")
    for label, col in (("ORACLE rates", 0), ("ESTIMATED rates", 1)):
        probs = [row[col] for row in rows]
        brier = sum((p - row[2]) ** 2 for p, row in zip(probs, rows, strict=True)) / len(rows)
        print(f"{label}: Brier {brier:.4f}  (always-predict-base-rate: {base * (1 - base):.4f})")
        print(f"  {'bin':<12}{'n':>7}{'mean P':>9}{'observed':>10}")
        for lo, hi in zip(BINS, BINS[1:], strict=False):
            sel = [(row[col], row[2]) for row in rows if lo <= row[col] < hi]
            if sel:
                mean_p = sum(p for p, _ in sel) / len(sel)
                observed = sum(o for _, o in sel) / len(sel)
                print(f"  {lo:.2f}-{min(hi, 1):.2f}  {len(sel):>7}{mean_p:>9.2f}{observed:>10.2f}")
        print()


if __name__ == "__main__":
    main()
