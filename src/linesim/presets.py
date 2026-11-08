"""Ready-made line configurations stored as small JSON files (see `scenarios/`)."""

import json
from pathlib import Path

from linesim.backtest import Scenario


def load_scenario(path: str | Path) -> Scenario:
    """Read a scenario file:
    {"means": [4, 5, 4], "arrival": 6, "until": 2000, "buffer": null,
     "slow": {"station": "C", "at": 500, "factor": 3, "duration": 200}}
    Only `means` and `arrival` are required; `slow.duration` omitted = permanent slowdown.
    """
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        means = [float(x) for x in raw["means"]]
        arrival = float(raw["arrival"])
    except KeyError as e:
        raise ValueError(f"scenario file is missing {e.args[0]!r}") from None
    slow = raw.get("slow")
    slow_args = None
    if slow:
        slow_args = (slow["station"].upper(), float(slow["at"]), float(slow["factor"]))
    return Scenario(
        means,
        arrival,
        until=float(raw.get("until", 2_000)),
        buffer=raw.get("buffer"),
        slow=slow_args,
        slow_for=float(slow["duration"]) if slow and "duration" in slow else None,
    )
