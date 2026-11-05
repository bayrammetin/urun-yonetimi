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
