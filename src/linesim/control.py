"""Reacting to congestion: offer fixes, apply the chosen one, undo it, shake the line up (ADR-020).

When an alert fires for a station, the controller opens an *episode* for it and offers two
fixes, picked at random from four. The operator accepts one; it is applied to the running
line. If the queue is still not under control `retry_after` minutes later, two more fixes are
offered (never one already applied in this episode). Once the queue stays low, every fix is
undone. Separately, after a calm spell the controller slows down a random station for a while,
so the trouble keeps moving around the line.

No UI and no I/O here: the dashboard only reads `proposals`/`events` and calls `accept`.
All randomness comes from its own seeded generator, never the simulation's.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from linesim.forecast.alerts import Alert
from linesim.sim.line import Line

Kind = Literal["speed_up", "extra_station", "slow_upstream", "warehouse"]
KINDS: tuple[Kind, ...] = ("speed_up", "extra_station", "slow_upstream", "warehouse")
PERCENT_RANGE: dict[str, tuple[int, int]] = {"speed_up": (20, 60), "slow_upstream": (10, 30)}
CALM_TICKS = 3  # consecutive quiet minutes before the fixes are undone
EXPIRE_TICKS = 5  # quiet minutes before an unanswered proposal is dropped
DRAIN_PER_TICK = 2  # warehouse items returned per minute ("little by little")


@dataclass(frozen=True)
class Option:
    kind: Kind
    station: str
    percent: int | None = None  # speed_up: faster by this much; slow_upstream: slower by it


@dataclass(frozen=True)
class Proposal:
    id: int
    station: str
    options: tuple[Option, ...]
    t: float


@dataclass(frozen=True)
class Event:
    """Something worth showing in the log. `value` is a percent or a slowdown factor."""

    t: float
    kind: Literal[
        "proposed", "applied", "declined", "resolved", "expired", "returned",
        "disturbance", "recovered",
    ]
    station: str
    option: Kind | None = None
    value: float | None = None


@dataclass
class _Applied:
    option: Option
    undo: Callable[[], None]


@dataclass
class _Episode:
    station: str
    proposal: Proposal | None = None
    applied: list[_Applied] = field(default_factory=list)
    last_t: float = 0.0  # when the last proposal was applied
    calm: int = 0
    diverted_mark: int = 0

    @property
    def tried(self) -> set[str]:
        return {a.option.kind for a in self.applied}


class Controller:
    def __init__(
        self,
        line: Line,
        threshold: float,
        seed: int,
        retry_after: float = 30.0,
        calm_after: float = 60.0,
        disturbances: bool = True,
        interval: float = 1.0,
    ) -> None:
        self.line = line
        self.low = max(1, int(threshold * 0.5))  # "under control" queue length
        self.retry_after = retry_after
        self.calm_after = calm_after
        self.disturbances = disturbances
        self.rng = random.Random(seed + 10_007)
        self.events: list[Event] = []
        self._episodes: dict[str, _Episode] = {}
        self._next_id = 0
        self._disturbance: tuple[str, float] | None = None  # (station, ends at)
        self._quiet_since = 0.0
        self._had_warehouse: set[str] = set()
        self.interval = interval
        line.engine.schedule(interval, self._tick)

    # ---- what the dashboard reads -------------------------------------------------------
    @property
    def proposals(self) -> list[Proposal]:
        return [e.proposal for e in self._episodes.values() if e.proposal is not None]

    def active(self, station: str) -> list[Option]:
        ep = self._episodes.get(station)
        return [a.option for a in ep.applied] if ep else []

    # ---- inputs ---------------------------------------------------------------------------
    def on_alert(self, alert: Alert) -> None:
        self._quiet_since = self.line.engine.now
        if alert.station in self._episodes:
            return
        ep = _Episode(alert.station, diverted_mark=self.line.station(alert.station).diverted)
        self._episodes[alert.station] = ep
        self._offer(ep)

    def accept(self, station: str, kind: Kind) -> None:
        """Apply one of the options currently on offer for `station`."""
        ep = self._episodes.get(station)
        options = ep.proposal.options if ep and ep.proposal else ()
        option = next((o for o in options if o.kind == kind), None)
        if ep is None or option is None:
            raise ValueError(f"{kind!r} is not on offer for station {station!r}")
        ep.applied.append(_Applied(option, self._apply(option)))
        ep.proposal = None
        ep.last_t = self.line.engine.now
        ep.calm = 0
        self.events.append(Event(ep.last_t, "applied", station, kind, option.percent))

    def decline(self, station: str) -> None:
        """The operator wants none of the offered fixes. The same rules as after an applied
        fix follow: if the queue is still high `retry_after` minutes later, new ones come."""
        ep = self._episodes.get(station)
        if ep is None or ep.proposal is None:
            raise ValueError(f"nothing is on offer for station {station!r}")
        ep.proposal = None
        ep.last_t = self.line.engine.now
        self.events.append(Event(ep.last_t, "declined", station))

    # ---- proposing and applying --------------------------------------------------------
    def _offer(self, ep: _Episode) -> None:
        untried = [k for k in KINDS if k not in ep.tried]
        if not untried:
            return
        options = []
        for kind in self.rng.sample(untried, min(2, len(untried))):
            lo_hi = PERCENT_RANGE.get(kind)
            percent = self.rng.randint(*lo_hi) if lo_hi else None
            options.append(Option(kind, ep.station, percent))
        self._next_id += 1
        now = self.line.engine.now
        ep.proposal = Proposal(self._next_id, ep.station, tuple(options), now)
        self.events.append(Event(now, "proposed", ep.station))

    def _apply(self, opt: Option) -> Callable[[], None]:
        """Change the running line; returns the function that undoes exactly that change."""
        line, key = self.line, f"fix-{opt.kind}"
        st = line.station(opt.station)
        if opt.kind == "speed_up":
            assert opt.percent is not None
            st.factors[key] = 1 / (1 + opt.percent / 100)

            def undo_speed() -> None:
                st.factors.pop(key, None)

            return undo_speed
        if opt.kind == "slow_upstream":
            assert opt.percent is not None
            slower = 1 / (1 - opt.percent / 100)
            before = line.stations[: line.stations.index(st)]
            for s in before:
                s.factors[key] = slower
            if not before:  # first station: its only "upstream" is the source
                line.arrival_factors[key] = slower

            def undo_slow() -> None:
                for s in before:
                    s.factors.pop(key, None)
                line.arrival_factors.pop(key, None)

            return undo_slow
        if opt.kind == "extra_station":
            line.add_helper(opt.station)
            return lambda: line.close_helper(opt.station)
        st.divert_above = self.low  # warehouse
        st.divert_excess(self.low)
        self._had_warehouse.add(opt.station)

        def undo_warehouse() -> None:
            st.divert_above = None

        return undo_warehouse

    # ---- the one-minute heartbeat ---------------------------------------------------------
    def _tick(self) -> None:
        self.line.engine.schedule(self.interval, self._tick)
        now = self.line.engine.now
        self._drain_warehouses(now)
        for ep in list(self._episodes.values()):
            self._update(ep, now)
        self._disturb(now)

    def _update(self, ep: _Episode, now: float) -> None:
        st = self.line.station(ep.station)
        diverting = st.diverted != ep.diverted_mark
        ep.diverted_mark = st.diverted
        quiet = len(st.buffer) <= self.low and not diverting
        ep.calm = ep.calm + 1 if quiet else 0
        if not ep.applied:  # nothing applied yet: waiting for the operator, or declined
            if ep.calm >= EXPIRE_TICKS:
                self.events.append(Event(now, "expired", ep.station))
                del self._episodes[ep.station]
            elif ep.proposal is None and now - ep.last_t >= self.retry_after:
                self._offer(ep)
                ep.last_t = now
            return
        if ep.calm >= CALM_TICKS:
            for a in reversed(ep.applied):
                a.undo()
            self.events.append(Event(now, "resolved", ep.station))
            del self._episodes[ep.station]
            self._quiet_since = now
        elif ep.proposal is None and now - ep.last_t >= self.retry_after:
            self._offer(ep)
            ep.last_t = now  # also rate-limits the attempt when nothing is left to offer

    def _drain_warehouses(self, now: float) -> None:
        for st in self.line.stations:
            if not st.warehouse and st.name in self._had_warehouse and st.divert_above is None:
                self._had_warehouse.discard(st.name)
                self.events.append(Event(now, "returned", st.name))
                continue
            if st.divert_above is not None or len(st.buffer) > self.low:
                continue
            for _ in range(DRAIN_PER_TICK):
                if st.warehouse and st.can_accept():
                    st.arrive(st.warehouse.popleft(), counted=False)

    def _disturb(self, now: float) -> None:
        if self._disturbance is not None:
            name, ends = self._disturbance
            if now >= ends:
                self.line.station(name).factors.pop("disturbance", None)
                self._disturbance = None
                self._quiet_since = now
                self.events.append(Event(now, "recovered", name))
        elif (
            self.disturbances
            and not self._episodes
            and now - self._quiet_since >= self.calm_after
        ):
            name = self.rng.choice([s.name for s in self.line.stations])
            factor = round(self.rng.uniform(2.5, 3.5), 1)
            self.line.station(name).factors["disturbance"] = factor
            self._disturbance = (name, now + self.rng.uniform(120.0, 240.0))
            self.events.append(Event(now, "disturbance", name, value=factor))
