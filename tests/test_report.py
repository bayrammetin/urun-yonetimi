import random

import pytest
from test_mm1 import run_mm1

from bottleneck.cli import main
from bottleneck.report import format_table, save_chart
from bottleneck.sim.distributions import exponential
from bottleneck.sim.engine import Engine
from bottleneck.sim.line import Line, StationStats


def small_line_stats() -> list[StationStats]:
    rng = random.Random(1)
    stations = [("A", exponential(4, rng)), ("B", exponential(8, rng))]
    return Line(Engine(), exponential(6, rng), stations).run(until=2_000)


def test_mm1_mean_wait_matches_theory() -> None:
    # Wq = rho / (mu - lam) = 0.5 / 0.5 = 1 for rho = 0.5, mu = 1.
    station, _, _ = run_mm1(0.5, 1.0, 200_000, seed=7)
    assert station.wait_total / station.started == pytest.approx(1.0, rel=0.08)


def test_littles_law_links_queue_length_and_wait() -> None:
    # L = lambda * W, applied to the buffer: avg queue = (total wait) / elapsed.
    station, elapsed, _ = run_mm1(0.8, 1.0, 100_000, seed=11)
    assert station.queue_area / elapsed == pytest.approx(station.wait_total / elapsed, rel=0.01)


def test_table_marks_the_bottleneck() -> None:
    table = format_table(small_line_stats())
    rows = {line.split()[0]: line for line in table.splitlines()[1:]}
    assert "bottleneck" in rows["B"] and "bottleneck" not in rows["A"]


def test_chart_file_is_written(tmp_path) -> None:
    out = tmp_path / "chart.png"
    save_chart(small_line_stats(), str(out))
    assert out.stat().st_size > 1000


def test_cli_runs_end_to_end(capsys) -> None:
    main(["--means", "4", "5", "8", "3", "--arrival", "6", "--until", "3000", "--buffer", "5"])
    out = capsys.readouterr().out
    assert "bottleneck" in out and "exited:" in out
