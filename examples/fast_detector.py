"""Does a second, fast detector cut the misses without bringing the false alarms back?

Compares the slow detector alone (alpha 0.05) with slow + fast (ADR-022) on the same seeds.
The shipped default is fast alpha 0.2, queue frac 0.7.
`queue frac` is how full the queue must already be for the fast detector to count.

Run: python -m uv run python examples/fast_detector.py
"""

import statistics

from linesim.backtest import Scenario, backtest
from linesim.forecast.alerts import AlertConfig

SEEDS = range(100)
MEANS = [4, 5, 4, 3, 4]


def main() -> None:
    cases = [(f"C x{f}", Scenario(MEANS, 6, 2000, None, ("C", 500.0, f))) for f in (2, 3, 5)]
    cases.append(("no slowdown", Scenario(MEANS, 6, 2000)))
    variants = [("slow only", None, 0.0)]
    variants += [(f"fast {a} q>={q}", a, q) for a in (0.2, 0.3) for q in (0.3, 0.5, 0.7)]
    print(f"{'scenario':<12}{'detector':<18}{'cross':>6}{'miss':>6}{'lead p50':>9}"
          f"{'alerts':>7}{'pure FA':>9}")
    for label, sc in cases:
        for name, alpha, frac in variants:
            cfg = AlertConfig(fast_alpha=alpha, fast_queue_fraction=frac)
            r = backtest(sc, cfg, SEEDS)
            lead = f"{statistics.median(r.lead_times):.0f}" if r.lead_times else "n/a"
            print(f"{label:<12}{name:<18}{r.crossings:>6}{r.miss_rate:>6.0%}{lead:>9}"
                  f"{r.alerts:>7}{r.pure_false_alarm_rate:>9.0%}")
        print()


if __name__ == "__main__":
    main()
