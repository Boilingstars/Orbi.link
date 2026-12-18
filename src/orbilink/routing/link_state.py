"""B3: classical Link-State, OSPF-like abstraction (not an RFC 2328 implementation).

Each satellite floods a router-LSA with the absolute state of its live outgoing ISLs
and their delay weights. A new LSA is originated on an availability change, on a
weight change larger than ``weight_threshold_s`` against the last announced value,
every ``periodic_s`` (periodic profile) and every ``refresh_s`` (LSRefreshTime-like).
Originations are rate limited by ``min_ls_interval_s`` (MinLSInterval-like). Remote
nodes keep the newest LSA per author until ``max_age_s``.

Implemented from RFC 2328: router-LSA per node, sequence numbers, reliable flooding
with per-link ACK and retransmission, refresh, MaxAge, SPF on the LSDB. Not
implemented: areas, DR/BDR, database exchange, LSA checksums aging, adjacency state
machine; HELLO is a shared liveness packet and detection uses the shared delay model.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from orbilink.control.lsdb import RouterLsdb
from orbilink.control.messages import MSG_LSA, FloodMessage, LsEntry
from orbilink.control.timers import TIMER_HOLD, TIMER_PERIODIC, TIMER_REFRESH, start_periodic
from orbilink.routing.base import RoutingProtocol


@dataclass(frozen=True)
class LinkStateParams:
    refresh_s: float = 30.0
    periodic_s: float | None = None
    weight_threshold_s: float | None = 0.002
    min_ls_interval_s: float = 0.5
    max_age_s: float = 120.0


class LinkStateProtocol(RoutingProtocol):
    protocol_name = "link_state"
    Params = LinkStateParams
    announce_weights = True

    def __init__(self, view, method, flooding) -> None:
        super().__init__(view, method, flooding)
        self.lsdb = RouterLsdb()
        self._announced: dict[int, float | None] = {}
        self._last_origination = -math.inf
        self._hold = False

    def on_init(self) -> None:
        self._originate("init")
        start_periodic(self.view, TIMER_REFRESH, self.params.refresh_s)
        start_periodic(self.view, TIMER_PERIODIC, self.params.periodic_s)

    def on_local_observation(self, edges: list[int], reason: str) -> None:
        self.mark_dirty(edges)
        if self._needs_update(edges):
            self._request_origination()

    def on_control_message(self, msg: FloodMessage, in_edge: int) -> None:
        if msg.msg_type != MSG_LSA:
            return

        touched = self.lsdb.install(msg, self.view.now())
        if touched:
            self.mark_dirty(touched)

    def on_timer(self, key) -> None:
        if key == TIMER_REFRESH:
            self._originate("refresh")
            start_periodic(self.view, TIMER_REFRESH, self.params.refresh_s)
        elif key == TIMER_PERIODIC:
            self._originate("periodic")
            start_periodic(self.view, TIMER_PERIODIC, self.params.periodic_s)
        elif key == TIMER_HOLD:
            self._hold = False
            self._originate("event")
        else:
            super().on_timer(key)

    def info_times(self, e: int) -> tuple[float | None, float | None]:
        rec = self.lsdb.lookup(self.graph.tail[e])
        if rec is None or self.view.now() - rec.t_gen > self.params.max_age_s:
            return None, None

        return rec.t_gen, rec.t_gen if self.announce_weights else None

    def _remote_estimate(self, e: int) -> float | None:
        rec = self.lsdb.lookup(self.graph.tail[e])
        if rec is None or self.view.now() - rec.t_gen > self.params.max_age_s:
            return None

        entry = rec.entries.get(e)
        if entry is None or not entry.up:
            return None

        return self.criterion(e, entry.weight)

    def _needs_update(self, edges: list[int]) -> bool:
        threshold = self.params.weight_threshold_s
        for e in edges:
            up = self.view.local_up(e)
            announced = e in self._announced

            # Any availability change is announced without a threshold.
            if up != announced:
                return True

            if not up or not self.announce_weights or threshold is None:
                continue

            w = self.view.measured_weight(e)
            if w is not None and abs(w - self._announced[e]) > threshold:
                return True

        return False

    def _request_origination(self) -> None:
        if self._hold:
            return

        # Respect the minimum interval between originations of this node.
        wait = self.params.min_ls_interval_s - (self.view.now() - self._last_origination)
        if wait > 0.0:
            self._hold = True
            self.view.set_timer(wait, TIMER_HOLD)
            return

        self._originate("event")

    def _originate(self, reason: str) -> None:
        view = self.view

        # Absolute state of every live owned ISL; absence means down.
        entries = []
        announced = {}
        for e in view.own_edges:
            if not view.local_up(e):
                continue

            w = view.measured_weight(e) if self.announce_weights else None
            entries.append(LsEntry(e, True, w))
            announced[e] = w

        msg = FloodMessage(MSG_LSA, view.node, view.epoch, self.next_seq(), view.model_version, 0, view.now(), tuple(entries))
        self._announced = announced
        self._last_origination = view.now()
        view.count(f"origination_reason_{reason}")
        self.flooder.originate(msg)

    def _state_bytes(self) -> int:
        return self.lsdb.size_bytes()
