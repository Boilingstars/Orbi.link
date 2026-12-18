"""Protocol timer keys and the jittered periodic rule.

Periodic timers are jittered by a protocol RNG stream so that refreshes of many
nodes do not synchronise. The jitter never makes a period longer than nominal,
so a refresh bound "not less often than T" still holds.
"""

from __future__ import annotations

TIMER_REFRESH = "refresh"
TIMER_PERIODIC = "periodic"
TIMER_HOLD = "hold"
TIMER_FEATURES = "features"
TIMER_WEIGHT = "orbi_weight"

JITTER_FRACTION = 0.1


def jittered_period(period_s: float, rng) -> float:
    return period_s * (1.0 - JITTER_FRACTION * float(rng.random()))


def start_periodic(view, key: str, period_s: float | None) -> None:
    if period_s is None or period_s <= 0.0:
        return

    view.set_timer(jittered_period(period_s, view.rng), key)
