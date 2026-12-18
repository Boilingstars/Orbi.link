"""B2: Distance-based SPF.

Availability: the same router-LSAs as B1/B3 (no weights carried).
Distance: computed on board from the shared orbit catalog, ``d~/c`` of the forecast
at the current orbit step, for owned and remote edges alike. It is never measured
from the hidden true state, so B2 sends no distance updates.
"""

from __future__ import annotations

from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.routing.link_state import LinkStateProtocol


class DistanceSpfProtocol(LinkStateProtocol):
    protocol_name = "distance_spf"
    announce_weights = False
    estimates_delay = False
    uses_forecast = True

    def criterion(self, e: int, delay_weight: float | None) -> float:
        return self.view.forecast.distance(e) / SPEED_OF_LIGHT_M_S
