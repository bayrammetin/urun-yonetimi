import random

from bottleneck.domain.reading import Reading
from bottleneck.forecast.alerts import AlertConfig, AlertEngine
from bottleneck.forecast.montecarlo import overflow_probability


def prob(waiting: int, lam: float, mu: float, **kw: object) -> float:
    return overflow_probability(
        waiting, 20, lam, mu, horizon=30, rng=random.Random(1), n_paths=300, **kw  # type: ignore[arg-type]
    ).probability


def test_already_over_threshold_is_certain() -> None:
    assert prob(25, 0.1, 0.5) == 1.0


def test_fast_service_never_overflows() -> None:
    assert prob(0, lam=0.1, mu=1.0) == 0.0


def test_overloaded_station_near_threshold_overflows() -> None:
    # lambda 1, mu 0.2: net +0.8/min, 5 items short of the threshold -> certain within 30 min.
    assert prob(15, lam=1.0, mu=0.2) > 0.99


def test_probability_grows_with_load() -> None:
    low, mid, high = (prob(10, lam, 0.5) for lam in (0.3, 0.6, 0.9))
    assert low < mid < high


def test_same_seed_same_answer_and_median_hit_time_is_inside_horizon() -> None:
    a = overflow_probability(10, 20, 0.9, 0.5, 30, random.Random(5), 200)
    b = overflow_probability(10, 20, 0.9, 0.5, 30, random.Random(5), 200)
    assert a == b
    assert a.median_hit_time is not None and 0 < a.median_hit_time <= 30


def test_rate_uncertainty_widens_the_outcome() -> None:
    # With few observations the rates could be much worse than estimated, so a
    # nominally safe station gets a non-zero overflow probability.
    sure = prob(12, lam=0.3, mu=0.5)
    unsure = prob(12, lam=0.3, mu=0.5, lam_events=2, mu_events=2)
    assert unsure > sure


def test_alert_engine_montecarlo_mode_reports_probability() -> None:
    cfg = AlertConfig(method="montecarlo", warmup=1, confirm=1, alpha=1.0, prob_threshold=0.8)
    engine = AlertEngine(cfg)
    # lambda 1/min, mu 0.5/min, queue 15 of 20.
    a = engine.feed(Reading("C", 1, 1.0, 15, 1, 1, 2.0, 0.0))
    assert a is not None and a.probability is not None and a.probability >= 0.8
    assert "chance of congestion" in a.suggestion


def test_alert_engine_montecarlo_quiet_when_safe() -> None:
    cfg = AlertConfig(method="montecarlo", warmup=1, confirm=1, alpha=1.0)
    engine = AlertEngine(cfg)
    assert engine.feed(Reading("C", 1, 1.0, 2, 1, 1, 0.5, 0.0)) is None


def test_invalid_rates_are_safe() -> None:
    assert overflow_probability(3, 20, 0.0, 0.5, 30, random.Random(1)).probability == 0.0
    assert overflow_probability(3, 20, 0.5, 0.0, 30, random.Random(1)).probability == 0.0
