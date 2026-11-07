"""Streamlit dashboard: live line diagram, queue chart and proactive alerts (ADR-017).

Run:  python -m uv run streamlit run src/linesim/app.py
"""

import pandas as pd
import streamlit as st

from linesim.backtest import Scenario
from linesim.forecast.alerts import AlertConfig
from linesim.i18n import LANGUAGES, Lang, tr
from linesim.live import LiveSession, resolve_means

DEFAULT_LANG: Lang = "tr"
COLORS = {"green": "#2e9e5b", "yellow": "#e0a800", "red": "#d64545"}


def _lang() -> Lang:
    return st.session_state.get("lang", DEFAULT_LANG)


def _sidebar() -> tuple[Scenario, AlertConfig, int, float] | None:
    """Scenario form. Returns the parsed settings when the start button is pressed.

    Every widget has a fixed `key`: Streamlit otherwise identifies a widget by its label, so
    switching language would reset all the values.
    """
    sb = st.sidebar
    sb.selectbox(
        "Language / Dil", list(LANGUAGES), index=list(LANGUAGES).index(DEFAULT_LANG),
        format_func=LANGUAGES.get, key="lang",
    )
    lang = _lang()
    sb.header(tr(lang, "scenario"))
    means = sb.text_input(tr(lang, "means"), "", placeholder="4 5 4 3 4", key="means")
    arrival = sb.number_input(tr(lang, "arrival"), 0.5, 60.0, 6.0, 0.5, key="arrival")
    bounded = sb.checkbox(tr(lang, "limited_buffer"), value=False, key="bounded")
    capacity = sb.number_input(
        tr(lang, "capacity"), 1, 200, 20, disabled=not bounded, key="capacity"
    )

    sb.subheader(tr(lang, "slowdown"))
    slow_on = sb.checkbox(tr(lang, "slow_on"), value=True, key="slow_on")
    slow_station = sb.text_input(
        tr(lang, "station"), "C", max_chars=1, disabled=not slow_on, key="slow_station"
    )
    count = sb.number_input(
        tr(lang, "station_count"), 1, 26, value=None, placeholder="4-6", key="station_count"
    )
    slow_at = sb.number_input(
        tr(lang, "at_minute"), 0, 100_000, 300, disabled=not slow_on, key="slow_at"
    )
    slow_factor = sb.number_input(
        tr(lang, "factor"), 0.1, 20.0, 3.0, 0.5, disabled=not slow_on, key="slow_factor"
    )

    sb.subheader(tr(lang, "alerts_speed"))
    horizon = sb.slider(tr(lang, "horizon"), 10, 120, 30, key="horizon")
    seed = sb.number_input(tr(lang, "seed"), 0, 10_000, 42, key="seed")
    speed = sb.slider(tr(lang, "speed"), 1, 60, 10, key="speed_input")

    if not sb.button(tr(lang, "start"), type="primary", use_container_width=True):
        return None
    try:
        typed = [float(x) for x in means.replace(",", " ").split()]
        if len(typed) > 26 or (typed and min(typed) <= 0):
            raise ValueError
    except ValueError:
        sb.error(tr(lang, "err_means"))
        return None
    n = int(count) if count is not None else None
    if typed and n is not None and n != len(typed):
        sb.error(tr(lang, "err_count", count=n, given=len(typed)))
        return None
    parsed = resolve_means(typed, n, int(seed))
    slow = (slow_station.upper(), float(slow_at), float(slow_factor)) if slow_on else None
    available = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[: len(parsed)]
    if slow and slow[0] not in available:
        sb.error(tr(lang, "err_station", station=slow[0], available=", ".join(available)))
        return None
    cap = int(capacity) if bounded else None
    scenario = Scenario(parsed, float(arrival), buffer=cap, slow=slow)
    return scenario, AlertConfig(buffer_capacity=cap, horizon=float(horizon)), int(seed), speed


def _line_diagram(live: LiveSession, lang: Lang) -> str:
    boxes = []
    for name in live.names:
        status = live.status(name)
        last = live.queue_history(name)[-1][1] if live.readings else 0
        boxes.append(
            f'<div style="background:{COLORS[status]};color:white;border-radius:10px;'
            f'padding:14px 18px;text-align:center;min-width:90px">'
            f'<div style="font-size:1.6rem;font-weight:700">{name}</div>'
            f'<div>{tr(lang, "queue_label")} {last}</div>'
            f'<div style="font-size:.8rem">{tr(lang, "status_" + status)}</div></div>'
        )
    arrow = '<div style="font-size:1.6rem;align-self:center">&rarr;</div>'
    return (
        '<div style="display:flex;gap:10px;flex-wrap:wrap">'
        + arrow.join(boxes)
        + "</div>"
    )


def _queue_frame(live: LiveSession, lang: Lang, window: float = 240.0) -> pd.DataFrame:
    data = {n: dict(live.queue_history(n)) for n in live.names}
    frame = pd.DataFrame(data)
    frame.index.name = tr(lang, "minute")
    return frame[frame.index >= live.now - window]


def _render(live: LiveSession) -> None:
    lang = _lang()
    st.markdown(f"**{tr(lang, 'sim_time', now=live.now)}**")
    st.markdown(_line_diagram(live, lang), unsafe_allow_html=True)
    if live.readings:
        st.subheader(tr(lang, "queue_chart"))
        st.line_chart(_queue_frame(live, lang))
    st.subheader(tr(lang, "alerts"))
    if not live.alerts:
        st.info(tr(lang, "no_alerts"))
    for a in reversed(live.alerts[-8:]):
        st.warning(tr(lang, "alert_line", t=a.t_raised, text=a.describe(lang)))


@st.fragment(run_every=1)
def _live_view() -> None:
    """Re-runs every second on its own. Always the same fragment (never swapped out on
    pause or restart); when paused it only redraws."""
    live: LiveSession = st.session_state.live
    if st.session_state.get("running", False):
        live.advance(st.session_state.speed)
    _render(live)


def _toggle_running() -> None:
    st.session_state.running = not st.session_state.get("running", False)


def main() -> None:
    st.set_page_config(page_title="Bottleneck simulator", layout="wide")
    started = _sidebar()
    lang = _lang()
    st.title(tr(lang, "title"))
    st.caption(tr(lang, "caption"))

    if started is not None:
        scenario, config, seed, speed = started
        st.session_state.live = LiveSession(scenario, config, seed)
        st.session_state.speed = speed
        st.session_state.running = True
        st.session_state.run_id = st.session_state.get("run_id", 0) + 1

    live: LiveSession | None = st.session_state.get("live")
    if live is None:
        st.info(tr(lang, "hint_start"))
        return

    # on_click runs before the script, so the label below already reflects the new state.
    running = st.session_state.get("running", False)
    st.button(tr(lang, "pause" if running else "resume"), on_click=_toggle_running)

    # A new key per restart gives the browser a fresh element tree instead of patching the
    # old charts in place (station count and series can change between runs).
    with st.container(key=f"run-{st.session_state.run_id}"):
        _live_view()


main()
