"""The one link cost used by every delay-aware method, the forecast and the observer.

    w = d / c + (L + q) / C + tau

``d`` in metres, ``C`` in bit/s, ``L`` and ``q`` in bits, ``tau`` in seconds; the
forecast calls it with q = 0. When C <= 0 the weight is undefined and NaN is
returned instead of dividing by zero.
"""

from __future__ import annotations

import numpy as np

from orbilink.orbit import SPEED_OF_LIGHT_M_S


def link_weight(distance_m, capacity_bps, packet_bits, queue_bits=0.0, processing_s=0.0):
    d = np.asarray(distance_m, dtype=float)
    c = np.asarray(capacity_bps, dtype=float)

    # Propagation plus FIFO wait plus serialization plus processing.
    with np.errstate(divide="ignore", invalid="ignore"):
        w = d / SPEED_OF_LIGHT_M_S + (packet_bits + np.asarray(queue_bits, dtype=float)) / c + processing_s

    w = np.where(c > 0.0, w, np.nan)
    return float(w) if w.ndim == 0 else w


def propagation_floor(distance_m):
    floor = np.asarray(distance_m, dtype=float) / SPEED_OF_LIGHT_M_S
    return float(floor) if floor.ndim == 0 else floor
