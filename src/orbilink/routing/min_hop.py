"""B1: Minimum-Hop SPF over the topology learned from Link-State announcements.

Availability comes from the same router-LSAs, flooding, refresh and timers as B3;
the LSAs carry no weights (5-byte entries) and every live edge costs 1. The node never
reads the true global graph. Paths are still scored with the shared delay cost by the
observer, so stretch compares like with like.
"""

from __future__ import annotations

from orbilink.routing.link_state import LinkStateProtocol


class MinHopProtocol(LinkStateProtocol):
    protocol_name = "min_hop"
    announce_weights = False
    estimates_delay = False

    def criterion(self, e: int, delay_weight: float | None) -> float:
        return 1.0
