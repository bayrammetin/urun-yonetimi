"""Command line: simulate a serial line, print results, and optionally forecast congestion."""

import argparse
import random
import string

from bottleneck.backtest import Scenario, backtest, format_backtest, run_scenario
from bottleneck.forecast.alerts import AlertConfig
from bottleneck.report import format_table, save_chart
from bottleneck.sim.distributions import exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.line import Line
from bottleneck.sim.scenario import slow_down


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bottleneck", description="Serial line bottleneck simulator")
    p.add_argument("--means", type=float, nargs="+", required=True,
                   help="mean service time of each station, in line order")
    p.add_argument("--arrival", type=float, required=True, help="mean time between arrivals")
    p.add_argument("--until", type=float, default=10_000, help="simulated duration")
    p.add_argument("--buffer", type=int, default=None, help="buffer capacity (default: unbounded)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--plot", metavar="FILE.png", help="also save a chart")
    p.add_argument("--slow", nargs=3, metavar=("STATION", "AT", "FACTOR"),
                   help="from time AT, multiply STATION's service times by FACTOR")
    p.add_argument("--alerts", action="store_true",
                   help="monitor the run and print proactive congestion alerts")
    p.add_argument("--backtest", type=int, metavar="N",
                   help="score the alerts over N seeded runs (misses, false alarms, lead time)")
    p.add_argument("--method", choices=["fluid", "montecarlo"], default="fluid",
                   help="alert method: trend line (fast) or Monte Carlo probability (slow)")
    p.add_argument("--min-events", type=float, default=0.0,
                   help="reliability gate: events the rate estimates must rest on")
    p.add_argument("--horizon", type=float, default=30.0, help="alert look-ahead (minutes)")
    return p


def _parse_slow(raw: list[str] | None) -> tuple[str, float, float] | None:
    return None if raw is None else (raw[0].upper(), float(raw[1]), float(raw[2]))


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if len(args.means) > len(string.ascii_uppercase):
        raise SystemExit("at most 26 stations")
    slow = _parse_slow(args.slow)

    if args.alerts or args.backtest:
        config = AlertConfig(
            buffer_capacity=args.buffer, horizon=args.horizon,
            method=args.method, min_events=args.min_events,
        )
        scenario = Scenario(args.means, args.arrival, args.until, args.buffer, slow)
        if args.backtest:
            print(format_backtest(backtest(scenario, config, range(args.backtest)), args.horizon))
        else:
            result = run_scenario(scenario, config, args.seed)
            for a in result.alerts:
                print(f"t={a.t_raised:7.0f}  {a.suggestion}  (lambda={a.estimate.lambda_hat:.3f}, "
                      f"mu={a.estimate.mu_hat:.3f}, queue={a.estimate.queue_len})")
            print(f"{len(result.alerts)} alert(s)")
        return

    rng = random.Random(args.seed)
    stations = [
        (name, exponential(mean, rng))
        for name, mean in zip(string.ascii_uppercase, args.means, strict=False)
    ]
    line = Line(Engine(), exponential(args.arrival, rng), stations, args.buffer)
    if slow:
        slow_down(line, *slow)
    stats = line.run(until=args.until)

    print(format_table(stats))
    print(f"\nexited: {line.exited}  rejected at entry: {line.rejected}")
    if args.plot:
        save_chart(stats, args.plot)
        print(f"chart saved: {args.plot}")


if __name__ == "__main__":
    main()
