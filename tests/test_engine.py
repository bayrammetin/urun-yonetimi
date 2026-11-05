import pytest

from bottleneck.sim.engine import Engine


def test_events_run_in_time_order_not_schedule_order() -> None:
    engine = Engine()
    log: list[str] = []
    engine.schedule(5, lambda: log.append("c"))
    engine.schedule(1, lambda: log.append("a"))
    engine.schedule(3, lambda: log.append("b"))
    engine.run()
    assert log == ["a", "b", "c"]
    assert engine.now == 5


def test_same_time_events_run_in_schedule_order() -> None:
    engine = Engine()
    log: list[int] = []
    for i in range(10):
        engine.schedule(2, lambda i=i: log.append(i))
    engine.run()
    assert log == list(range(10))


def test_handler_can_schedule_follow_up_events() -> None:
    engine = Engine()
    times: list[float] = []

    def tick() -> None:
        times.append(engine.now)
        if len(times) < 3:
            engine.schedule(2, tick)

    engine.schedule(1, tick)
    engine.run()
    assert times == [1, 3, 5]


def test_run_until_leaves_later_events_pending() -> None:
    engine = Engine()
    log: list[str] = []
    engine.schedule(1, lambda: log.append("early"))
    engine.schedule(10, lambda: log.append("late"))
    engine.run(until=5)
    assert log == ["early"]
    assert engine.now == 5
    assert engine.pending == 1
    engine.run()
    assert log == ["early", "late"]


def test_event_exactly_at_until_is_executed() -> None:
    engine = Engine()
    log: list[str] = []
    engine.schedule(5, lambda: log.append("edge"))
    engine.run(until=5)
    assert log == ["edge"]


def test_negative_delay_is_rejected() -> None:
    with pytest.raises(ValueError):
        Engine().schedule(-1, lambda: None)


def test_step_on_empty_queue_returns_false() -> None:
    assert Engine().step() is False
