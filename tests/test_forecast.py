import pytest

from linesim.domain.reading import Reading
from linesim.forecast.alerts import Alert, AlertConfig, AlertEngine
from linesim.forecast.estimator import Estimator
from linesim.forecast.projection import time_to_threshold


def reading(
    t: float, queue: int, arrivals: int, completions: int, busy: float, station: str = "C"
) -> Reading:
    return Reading(station, t, 1.0, queue, arrivals, completions, busy, 0.0)


# --- projection -------------------------------------------------------------------------


def test_time_to_threshold_linear_growth() -> None:
    # Queue 4, threshold 10, grows by 0.2/min -> 30 min.
    assert time_to_threshold(4, 10, lam=0.5, mu=0.3) == pytest.approx(30)


def test_time_to_threshold_never_when_service_keeps_up() -> None:
    assert time_to_threshold(4, 10, lam=0.3, mu=0.3) is None
    assert time_to_threshold(4, 10, lam=0.2, mu=0.3) is None


def test_time_to_threshold_zero_when_already_there() -> None:
    assert time_to_threshold(12, 10, lam=0.1, mu=0.5) == 0.0


# --- estimator --------------------------------------------------------------------------


def test_mu_is_capacity_not_throughput() -> None:
    # Busy 0.25 per window while finishing 1 item -> capacity mu = 4, even though
    # throughput is just 1 item per window.
    est = Estimator(alpha=0.5)
    for t in range(1, 30):
        last = est.update(reading(t, 0, arrivals=1, completions=1, busy=0.25))
    assert last.mu_hat == pytest.approx(4.0)
    assert last.lambda_hat == pytest.approx(1.0)


def test_estimator_tracks_a_rate_change() -> None:
    est = Estimator(alpha=0.2)
    for t in range(1, 50):
        est.update(reading(t, 0, arrivals=1, completions=1, busy=1.0))
    for t in range(50, 100):
        last = est.update(reading(t, 0, arrivals=1, completions=1, busy=4.0))
    assert last.mu_hat == pytest.approx(0.25, rel=0.01)


def test_mu_unknown_until_station_has_worked() -> None:
    est = Estimator()
    assert est.update(reading(1, 0, arrivals=1, completions=0, busy=0.0)).mu_hat is None


def test_estimator_rejects_bad_alpha() -> None:
    with pytest.raises(ValueError):
        Estimator(alpha=0)


# --- alerts -----------------------------------------------------------------------------


def feed_growing(engine: AlertEngine, n: int, start_queue: int = 0) -> list[Alert]:
    """lambda = 1/min, mu = 0.5/min (busy all the time, one completion per 2 min)."""
    alerts = []
    for i in range(1, n + 1):
        a = engine.feed(reading(i, start_queue + i // 2, arrivals=1, completions=i % 2, busy=1.0))
        if a:
            alerts.append(a)
    return alerts


def test_alert_raised_once_with_eta_and_explanation() -> None:
    engine = AlertEngine(AlertConfig(unbounded_level=20, horizon=30, warmup=5, confirm=1))
    alerts = feed_growing(engine, 40)
    assert len(alerts) == 1  # no repeats while the condition persists
    a = alerts[0]
    assert a.station == "C"
    assert 0 < a.eta <= 30
    assert a.estimate.mu_hat is not None and a.estimate.lambda_hat > a.estimate.mu_hat
    assert "station C" in a.suggestion and "%" in a.suggestion


def test_no_alert_when_service_keeps_up() -> None:
    engine = AlertEngine(AlertConfig(warmup=5, confirm=1))
    for i in range(1, 100):
        assert engine.feed(reading(i, 3, arrivals=1, completions=1, busy=0.5)) is None


def test_no_alert_during_warmup() -> None:
    engine = AlertEngine(AlertConfig(warmup=100, confirm=1))
    assert feed_growing(engine, 40, start_queue=25) == []


def test_confirm_debounces_one_off_spikes() -> None:
    engine = AlertEngine(AlertConfig(warmup=1, confirm=3, alpha=1.0))
    # One reading looks dangerous (lambda 3, mu 1, queue 19), then calm again.
    assert engine.feed(reading(1, 0, 1, 1, 1.0)) is None
    assert engine.feed(reading(2, 19, 3, 1, 1.0)) is None
    assert engine.feed(reading(3, 0, 1, 1, 1.0)) is None


def test_rearm_allows_second_alert_after_calm_period() -> None:
    engine = AlertEngine(AlertConfig(warmup=1, confirm=1, rearm=2, alpha=1.0))
    danger = reading(1, 19, 3, 1, 1.0)
    calm = reading(2, 0, 1, 2, 1.0)
    assert engine.feed(danger) is not None
    assert engine.feed(danger) is None  # still active
    engine.feed(calm)
    engine.feed(calm)  # two calm readings -> rearmed
    assert engine.feed(danger) is not None


def test_already_congested_alert_has_zero_eta() -> None:
    engine = AlertEngine(AlertConfig(warmup=1, confirm=1, alpha=1.0))
    a = engine.feed(reading(1, 25, 1, 1, 1.0))
    assert a is not None and a.eta == 0
    assert "already congested" in a.suggestion


def test_bounded_buffer_threshold_is_fraction_of_capacity() -> None:
    assert AlertConfig(buffer_capacity=10, capacity_fraction=0.9).threshold == pytest.approx(9)
    assert AlertConfig(buffer_capacity=None, unbounded_level=20).threshold == 20


def test_suggestion_numbers() -> None:
    # lambda 1, mu 0.5: speed up by 100%, slow the input by 50%.
    engine = AlertEngine(AlertConfig(warmup=1, confirm=1, alpha=1.0))
    a = engine.feed(reading(1, 15, arrivals=1, completions=1, busy=2.0))
    assert a is not None
    assert "100%" in a.suggestion and "50%" in a.suggestion


def test_suggestion_caps_absurd_percentages() -> None:
    # lambda 1, mu 0.25 would say +300%: shown as a cap, not a number from a noisy estimate.
    engine = AlertEngine(AlertConfig(warmup=1, confirm=1, alpha=1.0))
    a = engine.feed(reading(1, 15, arrivals=1, completions=1, busy=4.0))
    assert a is not None and ">200%" in a.suggestion


def test_reliability_gate_blocks_alerts_with_too_little_evidence() -> None:
    danger = reading(1, 19, 3, 1, 1.0)
    open_gate = AlertEngine(AlertConfig(warmup=1, confirm=1, alpha=1.0, min_events=0))
    closed_gate = AlertEngine(AlertConfig(warmup=1, confirm=1, alpha=1.0, min_events=50))
    assert open_gate.feed(danger) is not None
    assert closed_gate.feed(danger) is None


def test_project_queue_follows_the_trend_and_clamps() -> None:
    from linesim.forecast.projection import project_queue

    rising = project_queue(10, lam=1.0, mu=0.5, horizon=4)
    assert rising == [(0, 10), (1, 10.5), (2, 11), (3, 11.5), (4, 12)]
    draining = project_queue(2, lam=0.5, mu=1.0, horizon=10)
    assert draining[-1] == (10, 0)  # never below zero
    capped = project_queue(8, lam=2.0, mu=0.5, horizon=10, capacity=10)
    assert max(q for _, q in capped) == 10  # never above the buffer
    with pytest.raises(ValueError):
        project_queue(1, 1, 1, horizon=0)


# --- fast second detector (ADR-022) -----------------------------------------------------


def _calm_then_surge(config: AlertConfig, surge_queue: int) -> Alert | None:
    """A long calm stretch (lambda 1 < mu 2), then a sudden jump in arrivals."""
    engine = AlertEngine(config)
    for t in range(1, 41):
        assert engine.feed(reading(t, 0, arrivals=1, completions=1, busy=0.5)) is None
    alert = None
    for t in range(41, 46):
        alert = alert or engine.feed(reading(t, surge_queue, arrivals=3, completions=1, busy=1.0))
    return alert


def test_fast_detector_catches_a_sudden_jump_the_slow_one_misses() -> None:
    base = dict(alpha=0.01, confirm=1, warmup=5)
    assert _calm_then_surge(AlertConfig(**base, fast_alpha=None), surge_queue=15) is None
    alert = _calm_then_surge(AlertConfig(**base, fast_alpha=0.5), surge_queue=15)
    assert alert is not None and alert.station == "C"
    assert alert.estimate.lambda_hat > 1.5  # the alert carries the fast estimate it used


def test_fast_detector_ignores_a_queue_that_is_still_mostly_empty() -> None:
    # Same surge in arrivals, but the queue is at 5 (< 0.7 * 20): noise guard keeps it quiet.
    cfg = AlertConfig(alpha=0.01, confirm=1, warmup=5, fast_alpha=0.5)
    assert _calm_then_surge(cfg, surge_queue=5) is None


def test_fast_detector_respects_the_reliability_gate() -> None:
    cfg = AlertConfig(alpha=0.01, confirm=1, warmup=5, fast_alpha=0.5, min_events=500)
    assert _calm_then_surge(cfg, surge_queue=15) is None
