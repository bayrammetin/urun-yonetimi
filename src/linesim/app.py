"""Streamlit dashboard: live line diagram, queue chart and proactive alerts (ADR-017).

Run:  python -m uv run streamlit run src/linesim/app.py
"""

import pandas as pd
import streamlit as st

from linesim.backtest import Scenario
from linesim.forecast.alerts import AlertConfig
from linesim.live import LiveSession

COLORS = {"green": "#2e9e5b", "yellow": "#e0a800", "red": "#d64545"}
LABELS = {"green": "OK", "yellow": "Warning", "red": "Congested"}


def _sidebar() -> tuple[Scenario, AlertConfig, int, float] | None:
    """Scenario form. Returns the parsed settings when 'Start / restart' is pressed."""
    st.sidebar.header("Scenario")
    means = st.sidebar.text_input("Mean service time per station (min)", "4 5 4 3 4")
    arrival = st.sidebar.number_input("Mean time between arrivals (min)", 0.5, 60.0, 6.0, 0.5)
    bounded = st.sidebar.checkbox("Limited buffer", value=False)
    capacity = st.sidebar.number_input("Buffer capacity", 1, 200, 20, disabled=not bounded)

    st.sidebar.subheader("Slowdown")
    slow_on = st.sidebar.checkbox("A station slows down mid-run", value=True)
    slow_station = st.sidebar.text_input("Station", "C", max_chars=1, disabled=not slow_on)
    slow_at = st.sidebar.number_input("At minute", 0, 100_000, 300, disabled=not slow_on)
    slow_factor = st.sidebar.number_input(
        "Slowdown factor", 0.1, 20.0, 3.0, 0.5, disabled=not slow_on
    )

    st.sidebar.subheader("Alerts and speed")
    horizon = st.sidebar.slider("Alert horizon (min)", 10, 120, 30)
    seed = st.sidebar.number_input("Seed", 0, 10_000, 42)
    speed = st.sidebar.slider("Simulated minutes per second", 1, 60, 10)

    if not st.sidebar.button("Start / restart", type="primary", use_container_width=True):
        return None
    try:
        parsed = [float(x) for x in means.split()]
        if not parsed or len(parsed) > 26 or min(parsed) <= 0:
            raise ValueError
    except ValueError:
        st.sidebar.error("Enter 1-26 positive numbers separated by spaces.")
        return None
    slow = (slow_station.upper(), float(slow_at), float(slow_factor)) if slow_on else None
    if slow and slow[0] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[: len(parsed)]:
        st.sidebar.error(f"Station {slow[0]!r} does not exist.")
        return None
    cap = int(capacity) if bounded else None
    scenario = Scenario(parsed, float(arrival), buffer=cap, slow=slow)
    return scenario, AlertConfig(buffer_capacity=cap, horizon=float(horizon)), int(seed), speed


def _line_diagram(live: LiveSession) -> str:
    boxes = []
    for name in live.names:
        status = live.status(name)
        last = live.queue_history(name)[-1][1] if live.readings else 0
        boxes.append(
            f'<div style="background:{COLORS[status]};color:white;border-radius:10px;'
            f'padding:14px 18px;text-align:center;min-width:90px">'
            f'<div style="font-size:1.6rem;font-weight:700">{name}</div>'
            f'<div>queue {last}</div><div style="font-size:.8rem">{LABELS[status]}</div></div>'
        )
    arrow = '<div style="font-size:1.6rem;align-self:center">&rarr;</div>'
    return (
        '<div style="display:flex;gap:10px;flex-wrap:wrap">'
        + arrow.join(boxes)
        + "</div>"
    )


def _queue_frame(live: LiveSession, window: float = 240.0) -> pd.DataFrame:
    data = {n: dict(live.queue_history(n)) for n in live.names}
    frame = pd.DataFrame(data)
    frame.index.name = "minute"
    return frame[frame.index >= live.now - window]


def _render(live: LiveSession) -> None:
    st.markdown(f"**Simulated time: {live.now:.0f} min**")
    st.markdown(_line_diagram(live), unsafe_allow_html=True)
    if live.readings:
        st.subheader("Queue length (last 4 hours)")
        st.line_chart(_queue_frame(live))
    st.subheader("Alerts")
    if not live.alerts:
        st.info("No alerts yet.")
    for a in reversed(live.alerts[-8:]):
        st.warning(f"**t={a.t_raised:.0f} min** · {a.suggestion}")


@st.fragment(run_every=1)
def _live_view() -> None:
    """Re-runs every second on its own. Always the same fragment (never swapped out on
    pause or restart); when paused it only redraws."""
    live: LiveSession = st.session_state.live
    if st.session_state.get("running", False):
        live.advance(st.session_state.speed)
    _render(live)


def main() -> None:
    st.set_page_config(page_title="Bottleneck simulator", layout="wide")
    st.title("Dynamic bottleneck and queue simulator")
    st.caption("Forecasts congestion before it happens, then suggests an action.")

    started = _sidebar()
    if started is not None:
        scenario, config, seed, speed = started
        st.session_state.live = LiveSession(scenario, config, seed)
        st.session_state.speed = speed
        st.session_state.running = True
        st.session_state.run_id = st.session_state.get("run_id", 0) + 1

    live: LiveSession | None = st.session_state.get("live")
    if live is None:
        st.info("Set the scenario in the sidebar and press **Start / restart**.")
        return

    running = st.session_state.get("running", False)
    if st.button("Pause" if running else "Resume"):
        st.session_state.running = not running

    # A new key per restart gives the browser a fresh element tree instead of patching the
    # old charts in place (station count and series can change between runs).
    with st.container(key=f"run-{st.session_state.run_id}"):
        _live_view()


main()
