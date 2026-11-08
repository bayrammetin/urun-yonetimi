"""Fluid projection of a buffer (ADR-010).

If items arrive at rate lambda and leave at rate mu, the queue changes at a steady
dQ/dt = lambda - mu. It reaches level `threshold` after (threshold - Q) / (lambda - mu).
This ignores randomness: it is the trend, and it says nothing about short-lived bursts.
"""


def time_to_threshold(queue_len: float, threshold: float, lam: float, mu: float) -> float | None:
    """Time until the queue reaches `threshold`; 0 if already there, None if it never will."""
    if queue_len >= threshold:
        return 0.0
    if lam <= mu:
        return None
    return (threshold - queue_len) / (lam - mu)


def project_queue(
    queue_len: float, lam: float, mu: float, horizon: float,
    capacity: float | None = None, step: float = 1.0,
) -> list[tuple[float, float]]:
    """The trend line as points (dt, queue) for dt = 0, step, ... up to `horizon`.

    Same fluid model: Q(dt) = Q + (lambda - mu) * dt, but a queue cannot go below 0 or above
    the buffer `capacity`. Meant for drawing the forecast next to the measured history.
    """
    if horizon <= 0 or step <= 0:
        raise ValueError("horizon and step must be > 0")
    points = []
    for i in range(int(horizon / step) + 1):
        dt = i * step
        q = max(0.0, queue_len + (lam - mu) * dt)
        points.append((dt, q if capacity is None else min(q, float(capacity))))
    return points
