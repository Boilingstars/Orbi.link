"""B7: Oracle SPF, an unreachable ideal and not a protocol.

Reads the true graph of its own run through ``OracleView``. Availability and the
true weight, including this run's queues, are taken at the moment of the routing
decision and again for every stretch snapshot. It sends no HELLO and no updates.
Its packets still pass through the real queues, links, breaks and failures.
"""

from __future__ import annotations

from orbilink.routing.base import RoutingProtocol


class OracleProtocol(RoutingProtocol):
    protocol_name = "oracle"
    uses_flooding = False
    uses_hello = False

    def __init__(self, view, method, flooding) -> None:
        super().__init__(view, method, flooding)
        self._truth_version = -1

    def next_hop(self, dst: int) -> int | None:
        self._refresh()
        self._spf = None
        return super().next_hop(dst)

    def planned_tree(self):
        self._refresh()
        return super().planned_tree()

    def estimate(self, e: int) -> float | None:
        return self.view.true_weight(e)

    def _refresh(self) -> None:
        self.view._sim._refresh_true_weights()

    def info_times(self, e: int) -> tuple[float | None, float | None]:
        now = self.view.now()
        return now, now

    def _first_hop_usable(self, e: int) -> bool:
        return self.view.true_up(e)

    def _spf_needed(self) -> bool:
        if self._truth_version != self.view.truth_version:
            self._truth_version = self.view.truth_version
            self._dirty = True

        return self._dirty

    def _routing_tree(self, force: bool = False):
        return super()._routing_tree(force=force or self._spf_needed())
