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


def test_estimate_and_projection_track_the_slowed_station():
    live = LiveSession(SC, CFG, seed=7)
    assert live.estimate("C") is None and live.projection("C") == []
    live.advance(1100)
    est = live.estimate("C")
    assert est is not None and est.mu_hat is not None
    points = live.projection("C")
    assert points[0] == (est.t, est.queue_len)
    assert points[-1][0] == est.t + CFG.horizon
    # the forecast is exactly the fluid trend of the estimates shown on the dashboard
    want = max(0.0, est.queue_len + (est.lambda_hat - est.mu_hat) * CFG.horizon)
    assert points[-1][1] == pytest.approx(want)
    assert live.time_to_alarm("C") == 0.0  # queue is already past the alarm level
    assert live.worst_station() == "C"


def test_time_to_alarm_is_none_when_nothing_is_expected():
    live = LiveSession(Scenario([4, 5, 4, 3, 4], arrival=6), CFG, seed=7)
    live.advance(100)
    assert live.time_to_alarm("D") is None


def test_what_if_speedup_flattens_the_forecast():
    live = LiveSession(SC, CFG, seed=7)
    live.advance(1100)
    base, faster = live.projection("C"), live.projection("C", speedup=1.0)
    assert faster[0] == base[0]  # same starting point
    assert faster[-1][1] < base[-1][1]  # doubling mu bends the trend down
    assert live.projection("C", speedup=0.0) == base  # default changes nothing
    assert live.time_to_alarm("C", speedup=1.0) == 0.0  # already past the level, speed-up or not


def test_queue_history_window_matches_the_readings() -> None:
    live = LiveSession(Scenario([4, 5, 4], 6), AlertConfig(), seed=1)
    assert live.queue_now("B") == 0 and live.queue_history("B") == []
    live.advance(100)
    full = [(r.t, r.queue_len) for r in live.readings if r.station == "B"]
    assert live.queue_history("B") == full
    assert live.queue_history("B", since=60) == [p for p in full if p[0] >= 60]
    assert live.queue_now("B") == full[-1][1]
