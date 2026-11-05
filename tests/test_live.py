import pytest

from linesim.backtest import Scenario, run_scenario
from linesim.forecast.alerts import AlertConfig
from linesim.live import LiveSession, station_status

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


class _A:  # minimal stand-in: station_status only reads t_raised
    def __init__(self, t: float) -> None:
        self.t_raised = t


def test_station_status_rules():
    assert station_status(25, 20, None, now=0, horizon=30) == "red"
    assert station_status(5, 20, _A(100), now=120, horizon=30) == "yellow"
    assert station_status(5, 20, _A(100), now=131, horizon=30) == "green"  # alert went stale
    assert station_status(5, 20, None, now=0, horizon=30) == "green"
