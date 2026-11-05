"""Text and chart output for simulation results (no simulation logic here)."""

from bottleneck.sim.line import StationStats, find_bottleneck


def format_table(stats: list[StationStats]) -> str:
    bottleneck = find_bottleneck(stats).name
    lines = [
        f"{'station':<9}{'util':>7}{'blocked':>9}{'avg queue':>11}{'avg wait':>10}{'done':>7}"
    ]
    for s in stats:
        mark = "  <- bottleneck" if s.name == bottleneck else ""
        lines.append(
            f"{s.name:<9}{s.utilization:>7.2f}{s.blocked:>9.2f}{s.avg_queue:>11.1f}"
            f"{s.avg_wait:>10.1f}{s.completed:>7}{mark}"
        )
    return "\n".join(lines)


def save_chart(stats: list[StationStats], path: str) -> None:
    """Bar charts of utilization/blocking and average queue per station."""
    try:
        import matplotlib

        matplotlib.use("Agg")  # file output only, no window
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit("Charts need matplotlib: python -m uv sync --group dev") from exc

    names = [s.name for s in stats]
    bottleneck = find_bottleneck(stats).name
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))

    ax1.bar(names, [s.utilization for s in stats], label="working")
    ax1.bar(
        names,
        [s.blocked for s in stats],
        bottom=[s.utilization for s in stats],
        label="blocked",
        color="tab:red",
    )
    ax1.set_ylim(0, 1.05)
    ax1.set_title("Time share per station")
    ax1.legend()

    colors = ["tab:red" if n == bottleneck else "tab:blue" for n in names]
    ax2.bar(names, [s.avg_queue for s in stats], color=colors)
    ax2.set_title(f"Average queue length (bottleneck: {bottleneck})")

    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
