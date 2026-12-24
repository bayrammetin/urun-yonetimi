import random

import pytest

from linesim.backtest import Scenario
from linesim.control import KINDS, PERCENT_RANGE
from linesim.forecast.alerts import AlertConfig
from linesim.live import LiveSession
from linesim.sim.distributions import constant, jittered
from linesim.sim.engine import Engine
from linesim.sim.line import Line
from linesim.sim.scenario import slow_down

SC = Scenario([4, 5, 4, 3, 4], arrival=6, slow=("C", 300, 3))


def make_line(service: float, arrival: float = 6.0, cap: int | None = None) -> Line:
    line = Line(Engine(), constant(arrival), [("A", constant(service)), ("B", constant(1))], cap)
    line.start()
    return line


def in_system(line: Line) -> int:
    held = sum(len(s.buffer) + (1 if s.busy else 0) for s in line.stations)
    held += sum(len(s.warehouse) for s in line.stations)
    helpers = sum(1 if h.busy else 0 for h in line.helpers.values())
    return held + helpers


def test_jittered_stays_close_to_the_mean_but_varies() -> None:
    draw = jittered(4.0, random.Random(1), spread=0.5)
    values = [draw() for _ in range(500)]
    assert all(3.5 <= v <= 4.5 for v in values)
    assert len({round(v, 6) for v in values}) > 100


def test_jitter_rejects_bad_arguments() -> None:
    with pytest.raises(ValueError):
        jittered(0, random.Random(1))
    with pytest.raises(ValueError):
        jittered(4, random.Random(1), spread=-1)


def test_factors_scale_service_time() -> None:
    slow = make_line(service=10)
    slow.station("A").factors["x"] = 2.0
    slow.engine.run(until=206)
    fast = make_line(service=10)
    fast.engine.run(until=206)
    assert fast.station("A").completed == 20 and slow.station("A").completed == 10


def test_helper_shares_the_queue_and_leaves_when_closed() -> None:
    line = make_line(service=12)  # A cannot keep up: arrivals every 6, service 12
    line.engine.run(until=120)
    before = len(line.station("A").buffer)
    helper = line.add_helper("A")
    assert helper.name == "A2" and line.station("A").helper is helper
    line.engine.run(until=240)
    after = len(line.station("A").buffer)
    assert after < before  # two servers match the arrival rate, so the backlog drains
    assert helper.completed > 0
    line.close_helper("A")
    line.engine.run(until=400)
    assert line.station("A").helper is None and not line.helpers


def test_helper_keeps_every_item() -> None:
    line = make_line(service=12, cap=3)  # bounded: exercises blocking with two feeders
    line.engine.run(until=60)
    line.add_helper("A")
    line.engine.run(until=300)
    line.close_helper("A")
    line.engine.run(until=600)
    made = line.exited + in_system(line) + line.rejected
    assert made == line._next_id


def test_second_helper_is_refused() -> None:
    line = make_line(service=12)
    line.add_helper("A")
    with pytest.raises(ValueError):
        line.add_helper("A")


def test_warehouse_parks_the_excess_and_conserves_items() -> None:
    line = make_line(service=12)
    line.engine.run(until=240)
    st = line.station("A")
    assert len(st.buffer) > 5
    st.divert_above = 5
    st.divert_excess(5)
    assert len(st.buffer) == 5 and len(st.warehouse) > 0
    line.engine.run(until=480)
    assert len(st.buffer) == 5  # new arrivals keep going to the warehouse too
    assert line.exited + in_system(line) == line._next_id


# ---- the controller, through a live session ---------------------------------------------


def live(seed: int = 7, **kw: float) -> LiveSession:
    return LiveSession(SC, AlertConfig(), seed=seed, jitter=0.5, respond=True, **kw)


def run_until_proposal(s: LiveSession, limit: float = 1500.0) -> None:
    while not s.proposals and s.now < limit:
        s.advance(5)
    assert s.proposals, "the slowdown at C should raise an alert and a proposal"


def test_alert_leads_to_two_distinct_options_with_valid_percentages() -> None:
    s = live()
    run_until_proposal(s)
    prop = s.proposals[0]
    assert prop.station == "C"
    kinds = [o.kind for o in prop.options]
    assert len(kinds) == 2 and len(set(kinds)) == 2 and set(kinds) <= set(KINDS)
    for o in prop.options:
        if o.kind in PERCENT_RANGE:
            lo, hi = PERCENT_RANGE[o.kind]
            assert o.percent is not None and lo <= o.percent <= hi
        else:
            assert o.percent is None


def test_accepting_applies_the_fix_and_clears_the_proposal() -> None:
    s = live()
    run_until_proposal(s)
    option = s.proposals[0].options[0]
    s.accept("C", option.kind)
    assert s.proposals == []
    assert [o.kind for o in s.controller.active("C")] == [option.kind]  # type: ignore[union-attr]
    with pytest.raises(ValueError):
        s.accept("C", option.kind)  # nothing on offer any more


def test_unoffered_kind_is_rejected() -> None:
    s = live()
    run_until_proposal(s)
    offered = {o.kind for o in s.proposals[0].options}
    other = next(k for k in KINDS if k not in offered)
    with pytest.raises(ValueError):
        s.accept("C", other)


def test_new_pair_is_offered_later_without_the_applied_fix() -> None:
    s = live(retry_after=10.0)
    run_until_proposal(s)
    first = s.proposals[0].options[0]
    s.accept("C", first.kind)
    applied_at = s.now
    while not s.proposals and s.now < applied_at + 60:
        s.advance(1)
    assert s.proposals, "the problem persists, so a second pair should be offered"
    assert s.now - applied_at >= 10.0
    assert first.kind not in {o.kind for o in s.proposals[0].options}


def test_fixes_are_undone_once_the_queue_is_calm() -> None:
    s = live()
    run_until_proposal(s)
    # Take every fix the controller offers until the line recovers (it always can in the end).
    for _ in range(4000):
        for prop in list(s.proposals):
            s.accept(prop.station, prop.options[0].kind)
        s.advance(1)
        if any(e.kind == "resolved" for e in s.controller.events):  # type: ignore[union-attr]
            break
    assert any(e.kind == "resolved" for e in s.controller.events)  # type: ignore[union-attr]
    line = s.line
    resolved = next(e for e in s.controller.events if e.kind == "resolved")  # type: ignore[union-attr]
    st = line.station(resolved.station)
    assert not any(k.startswith("fix-") for k in st.factors)
    assert st.divert_above is None


def test_calm_line_gets_a_random_disturbance_and_it_ends() -> None:
    sc = Scenario([3, 3, 3, 3], arrival=6)
    s = LiveSession(sc, AlertConfig(), seed=3, jitter=0.5, respond=True, calm_after=30.0)
    s.advance(2000)
    kinds = [e.kind for e in s.controller.events]  # type: ignore[union-attr]
    assert "disturbance" in kinds and "recovered" in kinds


def test_same_seed_gives_the_same_story() -> None:
    def story(seed: int) -> list[tuple[float, str, str]]:
        s = LiveSession(SC, AlertConfig(), seed=seed, jitter=0.5, respond=True, calm_after=30.0)
        for _ in range(2000):
            for prop in list(s.proposals):
                s.accept(prop.station, prop.options[0].kind)
            s.advance(1)
        return [(e.t, e.kind, e.station) for e in s.controller.events]  # type: ignore[union-attr]

    assert story(5) == story(5)
    assert story(5) != story(6)


def test_default_live_session_is_unchanged() -> None:
    s = LiveSession(SC, AlertConfig(), seed=7)
    assert s.controller is None and s.proposals == []


def test_default_retry_time_is_thirty_minutes() -> None:
    s = LiveSession(SC, AlertConfig(), seed=7, respond=True)
    assert s.controller is not None and s.controller.retry_after == 30.0


def test_declining_drops_the_window_then_offers_again_if_still_congested() -> None:
    s = live(retry_after=30.0)
    run_until_proposal(s)
    s.decline("C")
    assert s.proposals == []
    assert s.controller.events[-1].kind == "declined"  # type: ignore[union-attr]
    declined_at = s.now
    while not s.proposals and s.now < declined_at + 120:
        s.advance(1)
    assert s.proposals, "nothing was done, so the problem persists and new fixes are offered"
    assert s.now - declined_at >= 30.0


def test_decline_without_a_proposal_is_rejected() -> None:
    s = live()
    with pytest.raises(ValueError):
        s.decline("C")


def test_advance_can_stop_at_the_moment_fixes_are_offered() -> None:
    s = live()
    while not s.proposals and s.now < 1500:
        s.advance(10, stop_on_proposal=True)
    assert s.proposals
    stopped_at = s.now
    # the very minute the alert fired: not up to 10 minutes later
    alert_time = max(a.t_raised for a in s.alerts)
    assert 0 <= stopped_at - alert_time < 1.0 + 1e-9
    s.decline("C")
    s.advance(5, stop_on_proposal=True)
    assert s.now == stopped_at + 5


def test_helper_does_not_inherit_the_slowdown() -> None:
    line = Line(Engine(), lambda: 2.0, [("A", lambda: 4.0)])
    slow_down(line, "A", at=10, factor=3)
    line.start()
    line.engine.run(until=50)
    helper = line.add_helper("A")
    line.engine.run(until=170)  # 120 minutes with a full queue
    assert helper.completed == 30  # 4 minutes each, not 12
