"""Is the alpha=0.2 vs alpha=0.05 difference real or just noise from few seeds?

Runs N seeds per scenario for both alphas (same seeds -> paired comparison). The unit of
resampling is the seed, not the crossing: crossings within one run are not independent.
Bootstrap: resample seeds with replacement, recompute the metric, repeat; the 2.5% and
97.5% percentiles give a 95% confidence interval for the difference (0.05 minus 0.2).

Run: python -m uv run python examples/seed_study.py [N_SEEDS]
"""

import random
import sys

from bottleneck.backtest import BacktestResult, Scenario, evaluate, run_scenario
from bottleneck.forecast.alerts import AlertConfig

MEANS = [4, 5, 4, 3, 4]
ALPHAS = (0.2, 0.05)
BOOT = 2000


def metric_miss(rs: list[BacktestResult]) -> float:
    c = sum(r.crossings for r in rs)
    return sum(r.missed for r in rs) / c if c else 0.0


def metric_pure(rs: list[BacktestResult]) -> float:
    a = sum(r.alerts for r in rs)
    return sum(r.pure_false_alarms for r in rs) / a if a else 0.0


def metric_alerts(rs: list[BacktestResult]) -> float:
    return sum(r.alerts for r in rs) / len(rs)


def median_lead(rs: list[BacktestResult]) -> float:
    leads = sorted(x for r in rs for x in r.lead_times)
    return leads[len(leads) // 2] if leads else float("nan")


def bootstrap_diff(a: list[BacktestResult], b: list[BacktestResult], metric) -> tuple:
    rng = random.Random(0)
    n = len(a)
    diffs = []
    for _ in range(BOOT):
        idx = [rng.randrange(n) for _ in range(n)]
        diffs.append(metric([b[i] for i in idx]) - metric([a[i] for i in idx]))
    diffs.sort()
    return metric(b) - metric(a), diffs[int(0.025 * BOOT)], diffs[int(0.975 * BOOT)]


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    cases = [(f"C x{f}", Scenario(MEANS, 6, 2000, None, ("C", 500.0, f))) for f in (2, 3, 5)]
    cases.append(("no slowdown", Scenario(MEANS, 6, 2000)))
    print(f"{n} seeds per cell, 95% bootstrap CI over seeds; diff = alpha 0.05 minus 0.2\n")
    for label, sc in cases:
        per: dict[float, list[BacktestResult]] = {}
        for alpha in ALPHAS:
            cfg = AlertConfig(alpha=alpha)
            per[alpha] = [evaluate([run_scenario(sc, cfg, s)], cfg) for s in range(n)]
        a, b = per[0.2], per[0.05]
        print(label)
        for name, m, fmt in (
            ("miss rate", metric_miss, "{:.1%}"),
            ("pure false-alarm rate", metric_pure, "{:.1%}"),
            ("alerts per run", metric_alerts, "{:.2f}"),
            ("median lead (min)", median_lead, "{:.1f}"),
        ):
            d, lo, hi = bootstrap_diff(a, b, m)
            sig = "" if lo <= 0 <= hi else "  *"
            print(f"  {name:<24}{fmt.format(m(a)):>8} -> {fmt.format(m(b)):>8}   "
                  f"diff {fmt.format(d)} [{fmt.format(lo)}, {fmt.format(hi)}]{sig}")
        print(f"  crossings: {sum(r.crossings for r in a)} (a=0.2)  "
              f"{sum(r.crossings for r in b)} (a=0.05)\n")
    print("* = the 95% CI excludes 0 (difference unlikely to be noise)")


if __name__ == "__main__":
    main()
