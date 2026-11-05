import pytest

from bottleneck.backtest import (
    RunResult,
    Scenario,
    backtest,
    evaluate,
    find_crossings,
    run_scenario,
)
from bottleneck.domain.reading import Reading
from bottleneck.forecast.alerts import Alert, AlertConfig
from bottleneck.forecast.estimator import Estimate


def r(t: float, q: int, station: str = "C") -> Reading:
    return Reading(station, t, 1.0, q, 0, 0, 0.0, 0.0)


def alert(t: float, station: str = "C") -> Alert:
    est = Estimate(station, t, 1.0, 0.5, 0, 10)
    return Alert(station, t, 10.0, 20.0, est, "")


def test_find_crossings_rising_edge_and_rearm() -> None:
    qs = [0, 5, 12, 15, 4, 12]  # crosses 10 at t=3, drops to 4 (<=5, rearm), crosses at t=6
    crossings = find_crossings([r(i + 1, q) for i, q in enumerate(qs)], threshold=10)
    assert crossings == {"C": [3, 6]}


def test_find_crossings_no_double_count_while_above() -> None:
    qs = [12, 13, 11, 12]
    assert find_crossings([r(i + 1, q) for i, q in enumerate(qs)], 10) == {"C": [1]}


def test_evaluate_early_warning_miss_and_false_alarm() -> None:
    cfg = AlertConfig(unbounded_level=10, horizon=30)
    readings = [r(100, 0), r(200, 12), r(300, 0), r(400, 12)]
    # Crossings at t=200 and t=400. Alert at 180 warns the first (lead 20); alert at 50 is
    # too far ahead of anything (false); the second crossing has no warning (missed).
    out = evaluate([RunResult(readings, [alert(180), alert(50)])], cfg)
    assert (out.crossings, out.early_warnings, out.missed) == (2, 1, 1)
    assert (out.alerts, out.false_alarms) == (2, 1)
    assert out.lead_times == [20]
    assert out.miss_rate == pytest.approx(0.5)


def test_alert_at_the_crossing_instant_is_not_an_early_warning() -> None:
    cfg = AlertConfig(unbounded_level=10, horizon=30)
    out = evaluate([RunResult([r(100, 12)], [alert(100)])], cfg)
    assert out.early_warnings == 0 and out.missed == 1 and out.false_alarms == 0


def test_runs_are_deterministic() -> None:
    sc = Scenario([4, 5, 4, 3, 4], 6, until=800, slow=("C", 200, 3.0))
    cfg = AlertConfig()
    a, b = run_scenario(sc, cfg, seed=3), run_scenario(sc, cfg, seed=3)
    assert a.readings == b.readings and a.alerts == b.alerts


def test_slowdown_is_usually_warned_about_in_advance() -> None:
    # Station C slows 3x at t=500 on a line that was fine before: the overload should be
    # caught ahead of time most of the time.
    sc = Scenario([4, 5, 4, 3, 4], 6, until=2000, slow=("C", 500, 3.0))
    out = backtest(sc, AlertConfig(), range(10))
    assert out.crossings > 0
    assert out.miss_rate <= 0.3
    assert out.median_lead is not None and out.median_lead > 5


def test_false_alarm_is_split_into_near_miss_and_pure() -> None:
    cfg = AlertConfig(unbounded_level=20, horizon=30)
    # Queue peaks at 16 (>= 0.75 * 20) after the first alert: near miss. After the second
    # alert it never exceeds 3: pure false alarm. Neither reaches 20.
    readings = [r(110, 16), r(300, 1), r(310, 3)]
    out = evaluate([RunResult(readings, [alert(100), alert(300)])], cfg)
    assert (out.alerts, out.false_alarms, out.near_misses) == (2, 2, 1)
    assert out.pure_false_alarms == 1
