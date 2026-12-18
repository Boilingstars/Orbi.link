"""B4: Predictive SPF.

Every node computes the shared forecast topology and weights from the catalog.
Owned ISLs follow the node's own measurement (a locally detected failure removes the
edge, a measured weight replaces w~). No remote corrections are ever sent; the only
control traffic is the shared HELLO neighbour liveness.
"""

from __future__ import annotations

from orbilink.routing.base import RoutingProtocol


class PredictiveSpfProtocol(RoutingProtocol):
    protocol_name = "predictive_spf"
    uses_flooding = False
    uses_forecast = True

    def _remote_estimate(self, e: int) -> float | None:
        forecast = self.view.forecast
        if not forecast.avail(e):
            return None

        return forecast.weight(e)
