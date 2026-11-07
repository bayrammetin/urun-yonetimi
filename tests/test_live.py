import pytest

from linesim.backtest import Scenario, run_scenario
from linesim.forecast.alerts import AlertConfig
from linesim.live import LiveSession, resolve_means, station_status

SC = Scenario([4, 5, 4, 3, 4], arrival=6, until=2000, slow=("C", 500, 3))
CFG = AlertConfig()


def test_stepwise_equals_one_shot():
    """Advancing in small steps must reproduce a single run exactly (determinism)."""
    live = LiveSession(SC, CFG, seed=7)
    for _ in range(100):
        live.advance(10)
    batch = run_scenario(SC, CFG, seed=7)
    assert live.now == 1000
    assert live.readings == batch.readings[: len(live.readings)]
    assert [(a.station, a.t_raised) for a in live.alerts] == [
        (a.station, a.t_raised) for a in batch.alerts if a.t_raised <= 1000
    ]


def test_slowdown_produces_alert_and_red_status():
    live = LiveSession(SC, CFG, seed=7)
    live.advance(1500)
    assert any(a.station == "C" for a in live.alerts)
    assert live.status("C") in ("yellow", "red")
    assert live.status("A") == "green"


def test_advance_rejects_non_positive_dt():
    with pytest.raises(ValueError):
        LiveSession(SC, CFG).advance(0)


def test_queue_history_grows_with_time():
    live = LiveSession(SC, CFG)
    live.advance(30)
    assert len(live.queue_history("A")) == 30


def test_station_status_bands():
    """0-20 green, 21-30 yellow, 31+ red (alarm level 20)."""
    assert [station_status(q, 20) for q in (0, 20)] == ["green", "green"]
    assert [station_status(q, 20) for q in (21, 30)] == ["yellow", "yellow"]
    assert [station_status(q, 20) for q in (31, 80)] == ["red", "red"]


def test_full_bounded_buffer_is_red():
    assert station_status(18, 18, capacity=20) == "green"
    assert station_status(19, 18, capacity=20) == "yellow"
    assert station_status(20, 18, capacity=20) == "red"


def test_resolve_means_keeps_typed_values() -> None:
    assert resolve_means([4.0, 5.0], None, 1) == [4.0, 5.0]
    assert resolve_means([4.0, 5.0], 2, 1) == [4.0, 5.0]


def test_resolve_means_rejects_count_mismatch() -> None:
    with pytest.raises(ValueError):
        resolve_means([4.0, 5.0], 3, 1)


def test_resolve_means_blank_count_picks_four_to_six() -> None:
    sizes = {len(resolve_means(None, None, seed)) for seed in range(60)}
    assert sizes == {4, 5, 6}


def test_resolve_means_uses_requested_count_and_is_deterministic() -> None:
    a = resolve_means(None, 9, 5)
    assert len(a) == 9 and a == resolve_means(None, 9, 5)
