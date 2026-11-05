from bottleneck.domain.buffer import Buffer, Item
from bottleneck.sim.distributions import constant
from bottleneck.sim.engine import Engine
from bottleneck.sim.station import Station


def test_idle_station_serves_immediately() -> None:
    engine = Engine()
    done: list[tuple[int, float]] = []
    st = Station("A", engine, constant(4), on_complete=lambda i: done.append((i.id, engine.now)))
    st.arrive(Item(1, 0))
    assert st.busy and len(st.buffer) == 0
    engine.run()
    assert done == [(1, 4)]


def test_busy_station_queues_and_serves_fifo() -> None:
    engine = Engine()
    done: list[tuple[int, float]] = []
    st = Station("A", engine, constant(5), on_complete=lambda i: done.append((i.id, engine.now)))
    st.arrive(Item(1, 0))
    st.arrive(Item(2, 0))
    st.arrive(Item(3, 0))
    assert len(st.buffer) == 2
    engine.run()
    assert done == [(1, 5), (2, 10), (3, 15)]
    assert not st.busy and st.completed == 3


def test_buffer_rejects_overflow() -> None:
    buf = Buffer(capacity=1)
    buf.put(Item(1, 0))
    assert buf.is_full
    try:
        buf.put(Item(2, 0))
    except OverflowError:
        return
    raise AssertionError("expected OverflowError")
