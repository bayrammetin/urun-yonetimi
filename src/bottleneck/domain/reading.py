"""A measurement of one station over one observation window.

This is the only thing the forecast code ever sees. It carries no reference to the
simulator, so the same forecasting works on real sensor data later.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Reading:
    station: str
    t: float  # end of the window
    window: float  # window length (time units)
    queue_len: int  # items waiting right now (instantaneous, at time t)
    arrivals: int  # items that reached the station during the window
    completions: int  # items whose processing finished during the window
    busy_time: float  # time spent actually processing
    blocked_time: float  # time spent holding a finished item
