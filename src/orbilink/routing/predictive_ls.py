"""B5: Predictive Link-State, OPSPF-like (engineering approximation, not the published code).

Planned switches are computed on board from the forecast and are never flooded.
An unplanned availability deviation of an owned ISL is flooded immediately as an
absolute state, and its return to the forecast is flooded as a reset. Dynamic weights
are flooded as absolute values periodically (``weight_period_s``) and when they move
more than ``weight_threshold_s`` from the last announced value. Remote nodes keep the
last absolute value for ``weight_validity_s`` and then fall back to w~; they never
rebuild a weight as forecast plus residual.

The same class serves B6 (LoFi-like) and B8 (SATNET-OSPF-like) through parameters:
separate hop limits for weight and availability updates, and disabled weight updates.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from orbilink.control.lsdb import EdgeLsdb
from orbilink.control.messages import MSG_AVAIL, WEIGHT_ABSOLUTE, WEIGHT_NONE, EdgeEntry, FloodMessage
from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.routing.base import RoutingProtocol


@dataclass(frozen=True)
class PredictiveLsParams:
    weight_threshold_s: float | None = 0.002
    weight_period_s: float | None = 5.0
    weight_validity_s: float = 15.0
    avail_refresh_s: float | None = 30.0
    avail_hop_limit: int | None = None
    weight_hop_limit: int | None = None
    announce_weights: bool = True
    detect_down_delay_s: float | None = None
    hello_interval_s: float | None = None


@dataclass(slots=True)
class _OwnEdge:
    interval: int = -1
    avail: int | None = None
    t_avail: float = -math.inf
    weight: float | None = None
    t_weight: float = -math.inf


class PredictiveLinkStateProtocol(RoutingProtocol):
    protocol_name = "predictive_ls"
    uses_forecast = True
    Params = PredictiveLsParams

    def __init__(self, view, method, flooding) -> None:
        super().__init__(view, method, flooding)
        self.lsdb = EdgeLsdb()
        self._own = {e: _OwnEdge() for e in view.own_edges}
        self._fallbacks: set = set()

    @classmethod
    def sim_overrides(cls, params: dict) -> dict:
        overrides = {}
        for key in ("detect_down_delay_s", "hello_interval_s"):
            if params.get(key) is not None:
                overrides[key] = params[key]

        return overrides

    def on_init(self) -> None:
        self.on_local_observation(list(self.view.own_edges), "init")

    def on_local_observation(self, edges: list[int], reason: str) -> None:
        self.mark_dirty(edges)
        view, forecast, p = self.view, self.view.forecast, self.params
        now = view.now()
        avail_entries, weight_entries = [], []

        for e in edges:
            st = self._own[e]
            a = 1 if view.local_up(e) else 0
            a_pred = 1 if forecast.avail(e) else 0
            interval = forecast.interval_id(e)

            # A planned switch opens a new interval; old deviations no longer apply.
            if st.interval != interval:
                st.interval = interval
                st.avail = None

            # Flood a deviation, its reset, or a refresh of a standing deviation.
            standing = st.avail is not None and st.avail != a_pred
            changed = (a != a_pred and st.avail != a) or (a == a_pred and standing)
            refresh = a != a_pred and p.avail_refresh_s is not None and now - st.t_avail >= p.avail_refresh_s
            send_avail = changed or refresh

            # Absolute weight on threshold or period, only for a live owned ISL.
            w = view.measured_weight(e) if a else None
            send_weight = False
            if p.announce_weights and w is not None:
                moved = p.weight_threshold_s is not None and (st.weight is None or abs(w - st.weight) > p.weight_threshold_s)
                due = p.weight_period_s is not None and now - st.t_weight >= p.weight_period_s
                send_weight = moved or due

            if send_avail:
                st.avail, st.t_avail = a, now

            if send_weight:
                st.weight, st.t_weight = w, now

            if send_avail or send_weight:
                carry = p.announce_weights and w is not None and (send_weight or p.avail_hop_limit == p.weight_hop_limit)
                entry = EdgeEntry(e, a, WEIGHT_ABSOLUTE if carry else WEIGHT_NONE, interval, w if carry else 0.0)
                (avail_entries if send_avail or p.avail_hop_limit == p.weight_hop_limit else weight_entries).append(entry)

        self._flood(avail_entries, p.avail_hop_limit, "avail")
        self._flood(weight_entries, p.weight_hop_limit, "weight")

    def on_control_message(self, msg: FloodMessage, in_edge: int) -> None:
        if msg.msg_type != MSG_AVAIL:
            return

        changed = self.lsdb.install(msg, self.view.now())
        if changed:
            self.mark_dirty(changed)

    def info_times(self, e: int) -> tuple[float | None, float | None]:
        rec = self.lsdb.get(e)
        if rec is None:
            return None, None

        t_avail = rec.t_gen if self._avail_record_valid(rec, e) else None
        t_weight = rec.t_gen if self._weight_record_valid(rec) else None
        return t_avail, t_weight

    def _remote_estimate(self, e: int) -> float | None:
        forecast = self.view.forecast
        rec = self.lsdb.get(e)

        # Availability: a valid deviation record of this interval, otherwise a~.
        up = forecast.avail(e)
        if rec is not None and self._avail_record_valid(rec, e):
            up = bool(rec.entry.avail)

        if not up:
            return None

        # Weight: the last absolute value while it is valid, otherwise w~.
        if rec is not None and self._weight_record_valid(rec):
            return rec.entry.value

        w = forecast.weight(e)
        if w is None:
            self._fallbacks.add(e)
            return forecast.distance(e) / SPEED_OF_LIGHT_M_S + self.view.processing_s

        return w

    def _avail_record_valid(self, rec, e: int) -> bool:
        if rec.entry.interval_id != self.view.forecast.interval_id(e):
            return False

        refresh = self.params.avail_refresh_s
        return refresh is None or self.view.now() - rec.t_gen <= 3.0 * refresh

    def _weight_record_valid(self, rec) -> bool:
        entry = rec.entry
        return entry.weight_kind == WEIGHT_ABSOLUTE and entry.avail == 1 and self.view.now() - rec.t_gen <= self.params.weight_validity_s

    def _flood(self, entries: list, hop_limit: int | None, reason: str) -> None:
        if not entries:
            return

        view = self.view
        msg = FloodMessage(MSG_AVAIL, view.node, view.epoch, self.next_seq(), view.model_version, 0, view.now(), tuple(entries))
        view.count(f"origination_reason_{reason}")
        self.flooder.originate(msg, hop_limit)

    def _state_bytes(self) -> int:
        return self.lsdb.size_bytes()
