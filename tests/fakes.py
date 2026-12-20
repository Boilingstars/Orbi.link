"""A hand-driven ``NodeView`` and forecast for protocol unit tests.

``FakeView`` offers exactly the local surface of ``orbilink.node.NodeView``; it has no
attribute that reaches the true graph, so a protocol that tried would fail here.
Messages a protocol originates are captured instead of being flooded.
"""

from __future__ import annotations

from collections import Counter

from orbilink.config import FloodingConfig, MethodConfig
from orbilink.topology import PotentialGraph

FLOODING = FloodingConfig(ack_timeout_s=0.2, max_retries=3, default_hop_limit=64, dedup_window=64)


class FakeForecast:
    def __init__(self, num_edges: int, weight: float = 0.25, distance_m: float = 1.0e6) -> None:
        self.available = [True] * num_edges
        self.weights: list = [weight] * num_edges
        self.distances = [distance_m] * num_edges
        self.interval_ids = [0] * num_edges
        self.version = 1
        self.step = 0

    def avail(self, e: int) -> bool:
        return self.available[e]

    def weight(self, e: int):
        return self.weights[e]

    def distance(self, e: int) -> float:
        return self.distances[e]

    def interval_id(self, e: int) -> int:
        return self.interval_ids[e]


class FakeView:
    def __init__(self, graph: PotentialGraph, node: int, forecast: FakeForecast | None = None, buffer_bits: float = 8.0e6) -> None:
        self.graph = graph
        self.node = node
        self.epoch = 0
        self.forecast = forecast or FakeForecast(graph.num_edges)
        self.own_edges = list(graph.out_edges[node])
        self.num_nodes = graph.n
        self.framing_profile = "abstract"
        self.model_version = 1
        self.spf_min_interval = 0.0
        self.buffer_bits = buffer_bits
        self.packet_bits = 11424
        self.processing_s = 1.0e-4
        self.orbi_coalesce = False
        self.timers: dict = {}
        self.t = 0.0
        self.up = {e: True for e in self.own_edges}
        self.w = {e: self.forecast.weights[e] for e in self.own_edges}
        self.queue = {e: 0.0 for e in self.own_edges}
        self.sent: list = []
        self.counts: Counter = Counter()
        self.times: dict = {}

    def now(self) -> float:
        return self.t

    def local_up(self, e: int) -> bool:
        return self.up[e]

    def measured_weight(self, e: int):
        return self.w[e] if self.up[e] else None

    def queue_bits(self, e: int) -> float:
        return self.queue[e]

    def send_control(self, e: int, pkt) -> bool:
        self.sent.append((e, pkt))
        return True

    def set_timer(self, delay_s: float, key) -> None:
        self.timers[key] = self.t + delay_s

    def cancel_timer(self, key) -> None:
        self.timers.pop(key, None)

    def count(self, name: str, k: float = 1) -> None:
        self.counts[name] += k

    def count_once(self, key, name: str) -> None:
        self.counts[name] += 1

    def record_time(self, name: str, seconds: float) -> None:
        self.times.setdefault(name, []).append(seconds)

    def notify_estimate(self, edges: list[int]) -> None:
        pass


def orbilink_method(theta: dict | None = None, period_s: float = 5.0, **extra) -> MethodConfig:
    params = {"period_s": period_s, "expiry_factor": 3.0, "threshold": theta or {"kind": "fixed", "theta_s": 0.0625}}
    params.update(extra)
    return MethodConfig("O1", "orbilink", "proposed", params)


def capture_originations(protocol) -> list:
    sent = []
    protocol.flooder.originate = lambda msg, hop_limit=None: sent.append(msg)
    return sent
