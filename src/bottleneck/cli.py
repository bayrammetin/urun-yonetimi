"""Command line: simulate a serial line and print per-station results."""

import argparse
import random
import string

from bottleneck.report import format_table, save_chart
from bottleneck.sim.distributions import exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.line import Line


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bottleneck", description="Serial line bottleneck simulator")
    p.add_argument("--means", type=float, nargs="+", required=True,
                   help="mean service time of each station, in line order")
    p.add_argument("--arrival", type=float, required=True, help="mean time between arrivals")
    p.add_argument("--until", type=float, default=10_000, help="simulated duration")
    p.add_argument("--buffer", type=int, default=None, help="buffer capacity (default: unbounded)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--plot", metavar="FILE.png", help="also save a chart")
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if len(args.means) > len(string.ascii_uppercase):
        raise SystemExit("at most 26 stations")
    rng = random.Random(args.seed)
    stations = [
        (name, exponential(mean, rng))
        for name, mean in zip(string.ascii_uppercase, args.means, strict=False)
    ]
    line = Line(Engine(), exponential(args.arrival, rng), stations, args.buffer)
    stats = line.run(until=args.until)

    print(format_table(stats))
    print(f"\nexited: {line.exited}  rejected at entry: {line.rejected}")
    if args.plot:
        save_chart(stats, args.plot)
        print(f"chart saved: {args.plot}")


if __name__ == "__main__":
    main()
