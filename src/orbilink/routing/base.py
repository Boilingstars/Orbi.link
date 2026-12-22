"""Protocol interface and the machinery every method shares.

The simulator talks to a protocol only through ``on_init``, ``on_local_observation``,
``on_control_message``, ``on_timer`` and ``next_hop``. A protocol sees the network
only through its ``NodeView``.

Shared rules, identical for all methods:
* an owned outgoing ISL is taken from the node's own measurement, never from the LSDB;
* SPF is lazy and rate limited by ``spf_min_interval_s``;
* if the chosen first hop is locally known to be down, SPF is recomputed at once.
"""

from __future__ import annotations

import math
import time
from dataclasses import MISSING, fields

from orbilink.config import ConfigError, FloodingConfig, MethodConfig
from orbilink.control.flooding import Flooder
from orbilink.routing.spf import SpfResult, shortest_paths

ROUTING_ENTRY_BYTES = 8
CATALOG_ENTRY_BYTES = 48


class RoutingProtocol:
    protocol_name = "base"
    uses_flooding = True
    uses_forecast = False
    uses_hello = True
    estimates_delay = True
    Params = None

    def __init__(self, view, method: MethodConfig, flooding: FloodingConfig) -> None:
        self.view = view
        self.method = method
        self.params = parse_params(self.Params, method.params, method.method_id)
        self.graph = view.graph
        self.flooder = Flooder(view, flooding) if self.uses_flooding else None
        self.seq = 0
        self._spf: SpfResult | None = None
        self._spf_time = -math.inf
        self._dirty = True
        self._forecast_version = -1

    @classmethod
    def sim_overrides(cls, params: dict) -> dict:
        return {}

    def on_init(self) -> None:
        pass

    def on_local_observation(self, edges: list[int], reason: str) -> None:
        self.mark_dirty(edges)

    def on_control_message(self, msg, in_edge: int) -> None:
        pass

    def on_timer(self, key) -> None:
        if self.flooder is not None:
            self.flooder.on_timer(key)

    def next_hop(self, dst: int) -> int | None:
        spf = self._spf
        if spf is None or self._spf_needed():
            spf = self._routing_tree()

        e = spf.first_edge[dst]

        # A first hop the node itself has seen fail forces an immediate SPF.
        if e >= 0 and not self._first_hop_usable(e):
            spf = self._routing_tree(force=True)
            e = spf.first_edge[dst]

        return e if e >= 0 else None

    def receive_control(self, pkt, in_edge: int) -> None:
        if pkt.kind == "ack":
            self.flooder.on_ack(pkt.msg, in_edge)
            return

        msg = self.flooder.receive(pkt, in_edge)
        if msg is None:
            return

        # Install the new message and charge its processing time to the LSDB.
        started = time.perf_counter()
        self.on_control_message(msg, in_edge)
        self.view.record_time("lsdb_update_s", time.perf_counter() - started)

    def estimate(self, e: int) -> float | None:
        if self.graph.tail[e] == self.view.node:
            return self._own_estimate(e)

        return self._remote_estimate(e)

    def delay_estimate(self, e: int) -> float | None:
        return self.estimate(e) if self.estimates_delay else None

    def info_times(self, e: int) -> tuple[float | None, float | None]:
        return None, None

    def planned_tree(self) -> SpfResult:
        graph = self.graph
        return shortest_paths(self.view.node, graph.n, graph.out_edges, graph.head, self.estimate)

    def logical_memory_bytes(self) -> int:
        n = self.graph.n
        flooder = self.flooder.seen_count() * 8 if self.flooder is not None else 0
        return n * ROUTING_ENTRY_BYTES + n * CATALOG_ENTRY_BYTES + flooder + self._state_bytes()

    def mark_dirty(self, edges: list[int] | None = None) -> None:
        self._dirty = True
        if edges:
            self.view.notify_estimate(edges)

    def criterion(self, e: int, delay_weight: float) -> float:
        return delay_weight

    def next_seq(self) -> int:
        self.seq += 1
        return self.seq

    def _own_estimate(self, e: int) -> float | None:
        if not self.view.local_up(e):
            return None

        w = self.view.measured_weight(e)
        if w is None:
            return None

        return self.criterion(e, w)

    def _remote_estimate(self, e: int) -> float | None:
        raise NotImplementedError

    def _state_bytes(self) -> int:
        return 0

    def _first_hop_usable(self, e: int) -> bool:
        return self.view.local_up(e)

    def _spf_needed(self) -> bool:
        if self.uses_forecast and self._forecast_version != self.view.forecast.version:
            self._dirty = True

        return self._dirty

    def _routing_tree(self, force: bool = False) -> SpfResult:
        now = self.view.now()
        due = self._spf is None or force or (self._spf_needed() and now - self._spf_time >= self.view.spf_min_interval)
        if not due:
            return self._spf

        # Recompute the whole tree once and time it as on-board work.
        started = time.perf_counter()
        self._forecast_version = self.view.forecast.version
        self._dirty = False
        self._spf = self.planned_tree()
        self._spf_time = now
        self.view.record_time("spf_s", time.perf_counter() - started)
        return self._spf


def parse_params(params_cls, raw: dict, where: str):
    if params_cls is None:
        if raw:
            raise ConfigError(f"{where}: this method takes no params, got {sorted(raw)}")

        return None

    names = {f.name for f in fields(params_cls)}
    meta = {"analytical_family", "analytical_mode", "theta_ref_s", "t_n_s", "epsilon"}
    unknown = set(raw) - names - meta
    if unknown:
        raise ConfigError(f"{where}: unknown params {sorted(unknown)}")

    missing = [f.name for f in fields(params_cls) if f.default is MISSING and f.default_factory is MISSING and f.name not in raw]
    if missing:
        raise ConfigError(f"{where}: missing params {missing}")

    return params_cls(**{k: v for k, v in raw.items() if k in names})
