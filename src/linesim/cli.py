"""Command line: simulate a serial line, print results, and optionally forecast congestion."""

import argparse
import random
import string

from linesim.backtest import Scenario, backtest, format_backtest, run_scenario
from linesim.forecast.alerts import AlertConfig
from linesim.presets import load_scenario
from linesim.report import format_table, save_chart
from linesim.sim.distributions import exponential
from linesim.sim.engine import Engine
from linesim.sim.line import Line
from linesim.sim.scenario import slow_down


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="linesim", description="Serial line bottleneck simulator")
    p.add_argument("--scenario", metavar="FILE.json",
                   help="load a ready-made line (see scenarios/); other flags override it")
    p.add_argument("--means", type=float, nargs="+",
                   help="mean service time of each station, in line order")
    p.add_argument("--arrival", type=float, help="mean time between arrivals")
    p.add_argument("--until", type=float, default=None, help="simulated duration (default 10000)")
    p.add_argument("--buffer", type=int, default=None, help="buffer capacity (default: unbounded)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--plot", metavar="FILE.png", help="also save a chart")
    p.add_argument("--slow", nargs=3, metavar=("STATION", "AT", "FACTOR"),
                   help="from time AT, multiply STATION's service times by FACTOR")
    p.add_argument("--slow-for", type=float, default=None, metavar="DURATION",
                   help="the --slow slowdown ends after DURATION (default: permanent)")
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
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        base = load_scenario(args.scenario) if args.scenario else None
    except (OSError, ValueError) as exc:
        parser.error(f"cannot load scenario: {exc}")
    if base is not None:  # file values fill whatever the flags left out
        args.means = args.means or base.means
        args.arrival = args.arrival if args.arrival is not None else base.arrival
        args.until = args.until if args.until is not None else base.until
        args.buffer = args.buffer if args.buffer is not None else base.buffer
        args.slow_for = args.slow_for if args.slow_for is not None else base.slow_for
        if args.slow is None and base.slow is not None:
            args.slow = [base.slow[0], str(base.slow[1]), str(base.slow[2])]
    if not args.means or args.arrival is None:
        parser.error("give --means and --arrival, or load a line with --scenario")
    if args.until is None:
        args.until = 10_000.0
    if len(args.means) > len(string.ascii_uppercase):
        raise SystemExit("at most 26 stations")
    try:
        slow = _parse_slow(args.slow)
    except ValueError:
        parser.error("--slow needs a station letter and two numbers, e.g. --slow C 500 3")
    names = string.ascii_uppercase[: len(args.means)]
    if slow and slow[0] not in tuple(names):
        parser.error(f"--slow: unknown station {slow[0]!r} (this line has {', '.join(names)})")
    if slow and (slow[1] < 0 or slow[2] <= 0):
        parser.error("--slow: AT must be >= 0 and FACTOR must be > 0")
    if args.slow_for is not None and args.slow_for <= 0:
        parser.error("--slow-for must be > 0")

    if args.alerts or args.backtest:
        config = AlertConfig(
            buffer_capacity=args.buffer, horizon=args.horizon,
            method=args.method, min_events=args.min_events,
        )
        scenario = Scenario(args.means, args.arrival, args.until, args.buffer, slow,
                            slow_for=args.slow_for)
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
        slow_down(line, *slow, duration=args.slow_for)
    stats = line.run(until=args.until)

    print(format_table(stats))
    print(f"\nexited: {line.exited}  rejected at entry: {line.rejected}")
    if args.plot:
        save_chart(stats, args.plot)
        print(f"chart saved: {args.plot}")


if __name__ == "__main__":
    main()
