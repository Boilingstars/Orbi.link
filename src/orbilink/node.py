"""What a protocol on one satellite may see and do.

``NodeView`` exposes the shared catalog forecast, the node's own outgoing ISL
measurements, its own transmit backlog, control sending, timers and counters.
Any attempt to read another node's link state raises ``PermissionError``; there is no
method that returns a remote true SNR, distance or queue. ``OracleView`` adds the
true graph and is handed to B7 only.
"""

from __future__ import annotations


class NodeView:
    def __init__(self, sim, node: int, epoch: int, rng) -> None:
        self._sim = sim
        self.node = node
        self.epoch = epoch
        self.rng = rng
        self.graph = sim.graph
        self.forecast = sim.forecast
        self.own_edges = list(sim.graph.out_edges[node])
        self._own_set = frozenset(self.own_edges)
        self.num_nodes = sim.graph.n
        self.framing_profile = sim.cfg.framing_profile
        self.model_version = sim.cfg.model_version
        self.spf_min_interval = sim.cfg.spf_min_interval_s
        self.buffer_bits = sim.buffer_bits
        self.packet_bits = sim.packet_bits_ref
        self.processing_s = sim.processing_s
        self.orbi_coalesce = bool(sim.cfg.orbi_coalesce)
        self.timers: dict = {}

    def now(self) -> float:
        return self._sim.t

    def local_up(self, e: int) -> bool:
        self._check_own(e)
        return self._sim.local_up[e]

    def measured_weight(self, e: int) -> float | None:
        self._check_own(e)
        return self._sim.measured_w[e]

    def queue_bits(self, e: int) -> float:
        self._check_own(e)
        return self._sim.tx[e].backlog_bits(self._sim.t)

    def send_control(self, e: int, pkt) -> bool:
        self._check_own(e)
        return self._sim.send_control(self.node, e, pkt)

    def set_timer(self, delay_s: float, key) -> None:
        token = self._sim.schedule_timer(self.node, self.epoch, delay_s, key)
        self.timers[key] = token

    def cancel_timer(self, key) -> None:
        self.timers.pop(key, None)

    def count(self, name: str, k: float = 1) -> None:
        self._sim.observer.count(name, k, self._sim.t)

    def count_once(self, key, name: str) -> None:
        self._sim.observer.count_once(key, name, self._sim.t)

    def record_time(self, name: str, seconds: float) -> None:
        self._sim.observer.record_time(name, seconds)

    def notify_estimate(self, edges: list[int]) -> None:
        self._sim.observer.on_estimate_update(self.node, edges)

    def _check_own(self, e: int) -> None:
        if e not in self._own_set:
            raise PermissionError(f"node {self.node} may not read edge {e}: it is not an owned outgoing ISL")


class OracleView(NodeView):
    """B7 only: the true graph of its own run."""

    @property
    def truth_version(self) -> int:
        return self._sim.truth_weight_version

    def true_up(self, e: int) -> bool:
        return self._sim.truth.up[e]

    def true_weight(self, e: int) -> float | None:
        return self._sim.true_w[e]
