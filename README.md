# linesim — Dynamic Bottleneck & Queue Simulator

On a production line every station (machine or operator) works at a different speed, so items
pile up in front of the slow ones. `linesim` watches the live station rates, simulates the
queues and **warns before the pile-up happens**:

> "In ~30 min station C will be congested: raise its speed by 40% or slow the input by 25%."

The point is to predict the problem, not to report it afterwards.

![Dashboard](docs/dashboard.png)

*Streamlit dashboard (Turkish/English): live line, queue chart, forecast per station with a
what-if slider, and a fix window that pauses the simulation until you choose.*

## Quick start

Requires Python ≥ 3.11 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run streamlit run src/linesim/app.py      # dashboard
# Windows shortcut for the dashboard: double-click run.bat
uv run python -m linesim --scenario scenarios/slowdown_recovers.json --alerts   # CLI
```

## How it works

| Piece | What it does |
|---|---|
| `sim/` | Own discrete-event engine: stations, bounded/unbounded buffers, blocking/starvation. Seeded, deterministic. |
| `forecast/` | EWMA estimates of arrival rate λ̂ and service rate μ̂, fluid projection `dQ/dt = λ̂ − μ̂`, optional Monte Carlo probability, alert with an action suggestion. |
| `backtest.py` | Scores the alerts over many seeded runs: false alarms, misses, lead time. |
| `control.py` | Offers fixes when an alert fires (speed up, extra station, slow upstream, warehouse), undoes them when the problem is gone, adds random breakdowns. |
| `app.py` | Streamlit dashboard. |

Measured on the backtest scenarios: pure false alarms 2–5 %, median warning 12–14 min ahead,
11–16 % of overloads missed (a slow and a fast detector run side by side, see `ARCHITECTURE.md`).
The forecast code only sees `Reading` objects, never the simulator, so it can later be fed by
real sensors.

## Example scenarios

`scenarios/*.json` hold ready-made lines. Flags override file values:

```bash
uv run python -m linesim --scenario scenarios/slowdown_permanent.json --backtest 20
uv run python -m linesim --means 4 5 4 3 4 --arrival 6 --until 2000 --slow C 500 3 --slow-for 400 --alerts
```

`--slow STATION AT FACTOR` slows a station from minute `AT`; `--slow-for N` makes it recover
after `N` minutes (default: permanent).

## Development

```bash
uv run pytest          # tests
uv run ruff check .    # lint
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the math and decision log (ADRs) and
[CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.
