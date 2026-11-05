"""Compare EWMA smoothing factors on the same scenarios (fluid alerts).

Per alpha and scenario: misses, lead time (how early the warning came), pure false alarms
(queue stayed below 75% of the threshold), and reaction delay (minutes between the
slowdown at t=500 and the first alert at the slowed station).

Run: python -m uv run python examples/alpha_comparison.py
"""

import statistics

from bottleneck.backtest import Scenario, backtest, run_scenario
from bottleneck.forecast.alerts import AlertConfig

SEEDS = range(20)
SLOW_AT = 500.0
MEANS = [4, 5, 4, 3, 4]


def pct(x: list[float], q: int) -> str:
    return f"{statistics.quantiles(x, n=10)[q - 1]:.0f}" if len(x) >= 2 else "n/a"


def main() -> None:
    cases = [(f"C x{f}", Scenario(MEANS, 6, 2000, None, ("C", SLOW_AT, f))) for f in (2, 3, 5)]
    cases.append(("no slowdown", Scenario(MEANS, 6, 2000)))
    print(f"{'scenario':<12}{'alpha':>6}{'cross':>6}{'miss':>6}{'lead p10/p50':>14}"
          f"{'alerts':>7}{'pure FA':>9}{'delay p50/p90':>15}")
    for label, sc in cases:
        for alpha in (0.2, 0.1, 0.05):
            cfg = AlertConfig(alpha=alpha)
            r = backtest(sc, cfg, SEEDS)
            delays = []
            if sc.slow:
                for seed in SEEDS:
                    first = [a.t_raised - SLOW_AT for a in run_scenario(sc, cfg, seed).alerts
                             if a.station == "C" and a.t_raised >= SLOW_AT]
                    if first:
                        delays.append(first[0])
            lead = "n/a"
            if r.lead_times:
                lead = f"{pct(r.lead_times, 1)}/{statistics.median(r.lead_times):.0f}"
            delay = "n/a"
            if len(delays) >= 2:
                delay = f"{statistics.median(delays):.0f}/{pct(delays, 9)}"
            print(f"{label:<12}{alpha:>6}{r.crossings:>6}{r.miss_rate:>6.0%}{lead:>14}"
                  f"{r.alerts:>7}{r.pure_false_alarm_rate:>9.0%}{delay:>15}")
        print()


if __name__ == "__main__":
    main()
