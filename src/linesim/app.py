"""Streamlit dashboard: live line diagram, queue chart and proactive alerts (ADR-017).

Run:  python -m uv run streamlit run src/linesim/app.py
"""

import time

import altair as alt
import pandas as pd
import streamlit as st

from linesim.backtest import Scenario
from linesim.control import Event, Kind
from linesim.forecast.alerts import AlertConfig
from linesim.i18n import LANGUAGES, Lang, option_label, tr
from linesim.live import LiveSession, resolve_means

DEFAULT_LANG: Lang = "tr"
COLORS = {"green": "#2e9e5b", "yellow": "#e0a800", "red": "#d64545"}

NEW_ALERT_SECONDS = 6.0  # how long the blinking arrow marks a fresh alert (wall clock)
WARNING_TRIANGLE = (
    '<svg viewBox="0 0 24 22" width="30" height="27" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M12 1.5 L23 20.5 H1 Z" fill="#ffd43b" stroke="#6b4e00" stroke-width="1.6" '
    'stroke-linejoin="round"/><rect x="11" y="8" width="2" height="6.5" rx="1" fill="#3b2f00"/>'
    '<circle cx="12" cy="17" r="1.2" fill="#3b2f00"/></svg>'
)
STYLE = """
@keyframes fx-pulse-red {
  0%, 100% { box-shadow: 0 0 0 0 rgba(214,69,69,.75); transform: scale(1); }
  50% { box-shadow: 0 0 0 16px rgba(214,69,69,0); transform: scale(1.05); }
}
@keyframes fx-pulse-yellow {
  0%, 100% { box-shadow: 0 0 0 0 rgba(224,168,0,.65); }
  50% { box-shadow: 0 0 0 12px rgba(224,168,0,0); }
}
@keyframes fx-bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-5px); } }
@keyframes fx-pop {
  from { opacity: 0; transform: scale(.92) translateY(-10px); }
  to { opacity: 1; transform: none; }
}
.st-wrap { position: relative; }
.st-box.fx-red { animation: fx-pulse-red 1.1s ease-out infinite; }
.st-box.fx-yellow { animation: fx-pulse-yellow 2s ease-out infinite; }
.st-warn {
  position: absolute; top: -14px; right: -10px; z-index: 2;
  filter: drop-shadow(0 2px 3px rgba(0,0,0,.35)); animation: fx-bob .9s ease-in-out infinite;
}
@keyframes fx-blink-down {
  0%, 100% { opacity: 1; transform: translateY(0); }
  50% { opacity: .15; transform: translateY(6px); }
}
.alert-arrow { font-size: 1.9rem; line-height: 1; color: #e07b00; text-align: center;
  animation: fx-blink-down .8s ease-in-out infinite; }
/* Explicit colours for both the button and its text: in the dark theme Streamlit keeps the
   button background black, which hid the dark text. */
.st-key-fixwin button {
  background: #fffaf0 !important; border: 1px solid #d9b44a !important;
}
.st-key-fixwin button p { color: #3b2f00 !important; }
.st-key-fixwin button:hover, .st-key-fixwin button:focus, .st-key-fixwin button:active {
  background: #ffd43b !important; border-color: #b58900 !important;
}
.st-key-fixwin button:hover p, .st-key-fixwin button:focus p, .st-key-fixwin button:active p {
  color: #000 !important;
}
.st-key-fixwin {
  position: sticky; top: 4rem; z-index: 50; padding: 4px 16px 12px;
  border: 2px solid #e0a800; border-radius: 14px; background: rgba(255,244,214,.97);
  box-shadow: 0 12px 32px rgba(0,0,0,.28); animation: fx-pop .35s ease-out;
}
.fixwin-title { display: flex; align-items: center; gap: 8px; font-weight: 700; color: #3b2f00;
  padding-top: 8px; }
.fixwin-note { color: #6b4e00; font-size: .85rem; margin: 2px 0 8px; }
"""


def _lang() -> Lang:
    return st.session_state.get("lang") or DEFAULT_LANG  # None: the user deselected both


def _sidebar() -> tuple[Scenario, AlertConfig, int, float, dict[str, object]] | None:
    """Scenario form. Returns the parsed settings when the start button is pressed.

    Every widget has a fixed `key`: Streamlit otherwise identifies a widget by its label, so
    switching language would reset all the values.
    """
    sb = st.sidebar
    # Not a dropdown: once the simulation runs, the first click on a baseweb dropdown opens and
    # at once closes it again (measured, ADR-022). Two buttons have no popover to lose.
    sb.segmented_control(
        "Language / Dil", list(LANGUAGES), default=DEFAULT_LANG, selection_mode="single",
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
    slow_for = sb.number_input(
        tr(lang, "slow_for"), 1, 100_000, value=120, disabled=not slow_on, key="slow_for"
    )

    sb.subheader(tr(lang, "alerts_speed"))
    horizon = sb.slider(tr(lang, "horizon"), 10, 120, 30, key="horizon")
    seed = sb.number_input(tr(lang, "seed"), 0, 10_000, 42, key="seed")
    respond = sb.checkbox(tr(lang, "respond_on"), value=True, key="respond")
    retry_after = sb.number_input(
        tr(lang, "retry_after"), 1, 600, 30, disabled=not respond, key="retry_after"
    )
    calm_after = sb.number_input(
        tr(lang, "calm_after"), 10, 1000, 60, disabled=not respond, key="calm_after"
    )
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
    scenario = Scenario(parsed, float(arrival), buffer=cap, slow=slow,
                        slow_for=float(slow_for) if slow else None)
    extras: dict[str, object] = {
        "respond": respond, "retry_after": float(retry_after), "calm_after": float(calm_after),
    }
    config = AlertConfig(buffer_capacity=cap, horizon=float(horizon))
    return scenario, config, int(seed), speed, extras


def _station_box(name: str, status: str, queue: int, lang: Lang) -> str:
    """One station. A station with a problem pulses and wears a warning triangle.

    Streamlit patches the changed text in place instead of rebuilding the element, so the CSS
    pulse keeps running across the one-second redraws (measured in the browser).
    """
    effect, sign = "", ""
    if status != "green":
        effect = f"fx-{status}"
        label = tr(lang, "status_" + status)
        sign = f'<div class="st-warn" title="{label}">{WARNING_TRIANGLE}</div>'
    return (
        f'<div class="st-wrap">{sign}'
        f'<div class="st-box {effect}" style="background:{COLORS[status]};color:white;'
        f'border-radius:10px;padding:14px 18px;text-align:center;min-width:90px">'
        f'<div style="font-size:1.6rem;font-weight:700">{name}</div>'
        f'<div>{tr(lang, "queue_label")} {queue}</div>'
        f'<div style="font-size:.8rem">{tr(lang, "status_" + status)}</div></div></div>'
    )


def _helper_box(live: LiveSession, name: str, lang: Lang) -> str:
    helper = live.line.station(name).helper
    if helper is None:
        return ""
    state = "closing" if helper.closing else ("busy" if helper.busy else "idle")
    return (
        '<div style="background:#3b6fb6;color:white;border-radius:10px;padding:8px 14px;'
        'text-align:center;margin-top:8px">'
        f'<div style="font-size:1.1rem;font-weight:700">{helper.name}</div>'
        f'<div style="font-size:.8rem">{tr(lang, "helper_" + state)}</div></div>'
    )


def _warehouse_note(live: LiveSession, name: str, lang: Lang) -> str:
    n = len(live.line.station(name).warehouse)
    if n == 0:
        return ""
    return (
        '<div style="font-size:.8rem;text-align:center;margin-top:6px;opacity:.85">'
        f'{tr(lang, "warehouse_label", n=n)}</div>'
    )


def _line_diagram(live: LiveSession, lang: Lang) -> str:
    columns = []
    for name in live.names:
        status = live.status(name)
        last = live.queue_history(name)[-1][1] if live.readings else 0
        columns.append(
            "<div>"
            + _station_box(name, status, last, lang)
            + _helper_box(live, name, lang)
            + _warehouse_note(live, name, lang)
            + "</div>"
        )
    arrow = '<div style="font-size:1.6rem;align-self:flex-start;padding-top:18px">&rarr;</div>'
    return (
        '<div style="display:flex;gap:10px;flex-wrap:wrap">'
        + arrow.join(columns)
        + "</div>"
    )


def _queue_frame(live: LiveSession, lang: Lang, window: float = 240.0) -> pd.DataFrame:
    data = {n: dict(live.queue_history(n)) for n in live.names}
    frame = pd.DataFrame(data)
    frame.index.name = tr(lang, "minute")
    return frame[frame.index >= live.now - window]


def _detail_chart(
    live: LiveSession, name: str, lang: Lang, speedup: float = 0.0, window: float = 120.0
) -> alt.Chart:
    """Measured queue (solid), forecast to the horizon (dashed) and the alarm level."""
    hist, fore = tr(lang, "series_history"), tr(lang, "series_forecast")
    minute, queue = tr(lang, "minute"), tr(lang, "queue_label")
    rows = [(t, q, hist) for t, q in live.queue_history(name) if t >= live.now - window]
    rows += [(t, q, fore) for t, q in live.projection(name)]
    whatif = tr(lang, "series_whatif", pct=round(speedup * 100))
    if speedup > 0:
        rows += [(t, q, whatif) for t, q in live.projection(name, speedup)]
    frame = pd.DataFrame(rows, columns=[minute, queue, "series"])
    lines = alt.Chart(frame).mark_line().encode(
        x=alt.X(minute, type="quantitative"),
        y=alt.Y(queue, type="quantitative", scale=alt.Scale(zero=True), title=queue),
        color=alt.Color(
            "series:N",
            scale=alt.Scale(domain=[hist, fore, whatif], range=["#4c78a8", "#e8833a", "#3a9d5d"]),
            legend=alt.Legend(title=None, orient="bottom"),
        ),
        strokeDash=alt.condition(alt.datum.series == hist, alt.value([1, 0]), alt.value([6, 4])),
    )
    level = alt.Chart(pd.DataFrame({"y": [live.config.threshold]})).mark_rule(
        color="#d9534f", strokeDash=[2, 3]
    ).encode(y=alt.Y("y:Q", title=queue))
    return (lines + level).properties(height=260)


def _render_detail(live: LiveSession, lang: Lang) -> None:
    st.subheader(tr(lang, "detail"))
    picked = st.segmented_control(
        tr(lang, "pick_station"), live.names, selection_mode="single", key="detail_station"
    )
    name = picked if picked in live.names else live.worst_station()
    est = live.estimate(name)
    if est is None or est.mu_hat is None:
        st.caption(tr(lang, "detail_wait"))
        return
    eta = live.time_to_alarm(name)
    if eta is None:
        eta_text = tr(lang, "eta_none")
    elif eta == 0:
        eta_text = tr(lang, "eta_now")
    else:
        eta_text = tr(lang, "eta_min", n=eta)
    speedup = st.slider(tr(lang, "whatif"), 0, 100, 0, 10, format="%d%%", key="whatif") / 100
    cols = st.columns(4)
    cols[0].metric(tr(lang, "lam_hat"), f"{est.lambda_hat:.3f}")
    cols[1].metric(tr(lang, "mu_hat"), f"{est.mu_hat:.3f}")
    cols[2].metric(tr(lang, "rho"), f"{est.lambda_hat / est.mu_hat:.2f}")
    cols[3].metric(tr(lang, "eta"), eta_text)
    if speedup > 0:
        after = live.time_to_alarm(name, speedup)
        st.caption(tr(lang, "whatif_result", pct=round(speedup * 100),
                      eta=tr(lang, "eta_none") if after is None else tr(lang, "eta_min", n=after)))
    st.altair_chart(_detail_chart(live, name, lang, speedup), width="stretch")


def _accept(station: str, kind: Kind) -> None:
    try:
        st.session_state.live.accept(station, kind)
    except ValueError:  # the proposal was replaced or withdrawn a moment ago
        pass


def _decline(station: str) -> None:
    try:
        st.session_state.live.decline(station)
    except ValueError:
        pass


def _event_text(e: Event, lang: Lang) -> str:
    what = ""
    if e.kind == "applied" and e.option is not None:
        what = option_label(lang, e.option, e.station, int(e.value) if e.value else None)
    value = f"{e.value:g}" if e.value is not None else ""
    return tr(lang, f"ev_{e.kind}", station=e.station, what=what, value=value)


def _render_window(live: LiveSession, lang: Lang) -> None:
    """The fix offers, as a pop-up style window between the pause button and the line."""
    proposals = live.proposals
    if not proposals:
        return
    with st.container(key="fixwin"):
        st.markdown(
            f'<div class="fixwin-note">{tr(lang, "waiting_for_choice")}</div>',
            unsafe_allow_html=True,
        )
        for prop in proposals:
            title = tr(lang, "propose_title", station=prop.station)
            st.markdown(
                f'<div class="fixwin-title">{WARNING_TRIANGLE}<span>{title}</span></div>',
                unsafe_allow_html=True,
            )
            for opt in prop.options:
                st.button(
                    option_label(lang, opt.kind, opt.station, opt.percent),
                    key=f"acc-{prop.id}-{opt.kind}",
                    on_click=_accept,
                    args=(opt.station, opt.kind),
                    use_container_width=True,
                )
            st.button(
                tr(lang, "opt_nothing"),
                key=f"no-{prop.id}",
                on_click=_decline,
                args=(prop.station,),
                use_container_width=True,
            )


def _render_active_fixes(live: LiveSession, lang: Lang) -> None:
    if live.controller is None:
        return
    for name in live.names:
        active = live.controller.active(name)
        if active:
            what = "; ".join(option_label(lang, o.kind, name, o.percent) for o in active)
            st.caption(f"{name} - {tr(lang, 'fixes_active', what=what)}")


def _render_events(live: LiveSession, lang: Lang) -> None:
    if live.controller is None:
        return
    st.subheader(tr(lang, "events"))
    events = live.controller.events
    if not events:
        st.caption(tr(lang, "no_events"))
    for e in reversed(events[-10:]):
        st.markdown(f"**t={e.t:.0f}** · {_event_text(e, lang)}")


def _render(live: LiveSession) -> None:
    lang = _lang()
    _render_window(live, lang)
    st.markdown(f"**{tr(lang, 'sim_time', now=live.now)}**")
    st.markdown(_line_diagram(live, lang), unsafe_allow_html=True)
    _render_active_fixes(live, lang)
    if live.readings:
        st.subheader(tr(lang, "queue_chart"))
        st.line_chart(_queue_frame(live, lang))
    if live.readings:
        _render_detail(live, lang)
    st.subheader(tr(lang, "alerts"))
    if not live.alerts:
        st.info(tr(lang, "no_alerts"))
    seen: dict[tuple[int, str, float], float] = st.session_state.setdefault("alert_seen", {})
    clock = time.time()
    for a in reversed(live.alerts[-8:]):
        first = seen.setdefault((st.session_state.run_id, a.station, a.t_raised), clock)
        body, side = st.columns([30, 1], vertical_alignment="center")
        body.warning(tr(lang, "alert_line", t=a.t_raised, text=a.describe(lang)))
        if clock - first < NEW_ALERT_SECONDS:
            side.markdown('<div class="alert-arrow">&#11015;</div>', unsafe_allow_html=True)
    _render_events(live, lang)


@st.fragment(run_every=1)
def _live_view() -> None:
    """Re-runs every second on its own. Always the same fragment (never swapped out on
    pause or restart); when paused it only redraws. The simulation also waits, without any
    button press, while fixes are on offer and resumes once one is chosen."""
    live: LiveSession = st.session_state.live
    if st.session_state.get("running", False) and not live.proposals:
        live.advance(st.session_state.speed, stop_on_proposal=True)
    _render(live)


def _toggle_running() -> None:
    st.session_state.running = not st.session_state.get("running", False)


def main() -> None:
    st.set_page_config(page_title="Bottleneck simulator", layout="wide")
    st.markdown(f"<style>{STYLE}</style>", unsafe_allow_html=True)
    started = _sidebar()
    lang = _lang()
    st.title(tr(lang, "title"))
    st.caption(tr(lang, "caption"))

    if started is not None:
        scenario, config, seed, speed, extras = started
        st.session_state.live = LiveSession(scenario, config, seed, jitter=0.5, **extras)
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
