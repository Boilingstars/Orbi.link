"""The one metric collector and the one statistics helper for every run and table.

``MetricObserver`` has privileged access to the true graph (as the Oracle has); no
protocol ever reads from it. It collects:

* delivery, delay, hops on one cohort: payload generated inside the measurement
  window, followed through warm-up-independent drain;
* goodput, throughput, utilization and control traffic from events inside the
  measurement window only;
* route stretch on snapshots: the source's planned path from its own estimate,
  scored with the shared true cost of this run (its own queues), over the Oracle
  optimum on the same snapshot; unfound or invalid paths count as +inf;
* topology accuracy, weight error and age of information on sampled nodes;
* convergence after unplanned changes, from the physical event and from detection.

A metric that does not apply is ``None`` with a reason in ``na_reasons``; it is never 0.
"""

from __future__ import annotations

import math
import time
import random
from collections import defaultdict, deque

import numpy as np

from orbilink.events import Ev
from orbilink.packets import LOSS_REASONS
from orbilink.provenance import peak_rss_bytes
from orbilink.routing.spf import shortest_paths
from orbilink.tape import rng_stream
from orbilink.topology import CAUSE_GEOMETRY, Forecast

STREAM_OBSERVER = 6
STRETCH_EPSILONS = (0.05, 0.1, 0.2)
CONVERGENCE_LEVELS = (0.9, 0.95, 1.0)
STRETCH_TOL = 1e-9


def stretch_violation_fraction(finite, inf_count: int, eps: float) -> float | None:
    samples = len(finite) + int(inf_count)
    if samples <= 0:
        return None

    full = np.concatenate([np.asarray(finite, dtype=float), np.full(int(inf_count), np.inf)])
    return float((full > 1.0 + eps).mean())

PRIMARY_METRICS = (
    "stretch_violation_eps0.1",
    "stretch_mean",
    "stretch_p95",
    "pdr",
    "delay_mean_ms",
    "delay_p95_ms",
    "control_traffic_bps",
    "control_traffic_bps_per_node",
    "control_overhead_ratio",
    "lost_loop_share",
)


class MetricObserver:
    def __init__(self, seed: int, *, convergence_nodes: int = 128, convergence_max_active: int = 64, keep_trace: int = 0,
                 reservoir_size: int = 20000) -> None:
        self.seed = seed
        self.rng = rng_stream(seed, STREAM_OBSERVER)
        self.reservoir_size = reservoir_size
        self.convergence_nodes = convergence_nodes
        self.convergence_max_active = convergence_max_active
        self.keep_trace = keep_trace
        self.started_wall = time.perf_counter()

        self.total = defaultdict(float)
        self.window = defaultdict(float)
        self._once: set = set()
        self.timings: dict[str, Reservoir] = {}

        # Cohort accounting.
        self.generated = 0
        self.generated_bits = 0
        self.generated_ends_up = 0
        self.delivered_ends_up = 0
        self.lost = defaultdict(int)
        self.lost_all = defaultdict(int)
        self.loop_samples: list = []
        self.loop_drops = 0
        self.delivered = 0
        self.delay_sum = 0.0
        self.delay_max = 0.0
        self.delay_sample = Reservoir(reservoir_size, seed, 8)
        self.hop_sum = 0
        self.hop_sample = Reservoir(reservoir_size, seed, 9)
        self._last_delay: dict = {}
        self.jitter_sum = 0.0
        self.jitter_pairs = 0
        self.part_sums = defaultdict(float)
        self.trace: list = []

        # Window transmission accounting.
        self.data_tx_count = 0
        self.data_tx_bits = 0
        self.tx_count = defaultdict(int)
        self.tx_bits = defaultdict(int)
        self.retx_count = defaultdict(int)
        self.attempted_bits = 0
        self.busy_s = 0.0
        self.control_bits_phase = defaultdict(int)
        self.control_drops = defaultdict(int)
        self.control_rx = defaultdict(int)
        self.offered_bits = 0
        self.goodput_bits = 0

        # Snapshot accumulators.
        self.stretch_finite: list[float] = []
        self.installed_finite: list[float] = []
        self.installed_inf = 0
        self.stretch_inf = 0
        self.stretch_not_found = 0
        self.stretch_invalid = 0
        self.stretch_unreachable = 0
        self.stretch_below_one = 0
        self.route_changes = 0
        self.route_observations = 0
        self._last_paths: dict = {}
        self.jaccard: list[float] = []
        self.precision: list[float] = []
        self.recall: list[float] = []
        self.fp_rate: list[float] = []
        self.fn_rate: list[float] = []
        self.weight_abs_err = Reservoir(reservoir_size, seed, 10)
        self.weight_rel_err = Reservoir(reservoir_size, seed, 11)
        self.weight_coverage: list[float] = []
        self.aoi_avail = Reservoir(reservoir_size, seed, 12)
        self.aoi_weight = Reservoir(reservoir_size, seed, 13)
        self.aoi_missing_avail = 0
        self.aoi_missing_weight = 0
        self.aoi_population = 0
        self.queue_bits = Reservoir(reservoir_size, seed, 14)
        self.queue_pkts = Reservoir(reservoir_size, seed, 15)
        self.snr_db = Reservoir(reservoir_size, seed, 16)
        self.capacity_bps = Reservoir(reservoir_size, seed, 17)
        self.active_isl: list[int] = []
        self.snapshots = 0
        self.timeseries: list[dict] = []
        self._ts_last_control_bits = 0
        self._ts_last_t = 0.0
        self._ts_bucket = -1

        # Event and convergence accounting.
        self.events: list[dict] = []
        self.trackers: dict[int, ConvergenceTracker] = {}
        self.finished_trackers: list[ConvergenceTracker] = []
        self.planned_changes = 0
        self.unplanned_changes = 0
        self.forecast_changes = 0

    def attach(self, sim) -> None:
        self._sim = sim
        n = sim.graph.n
        self.warmup_end = sim.warmup_end
        self.measure_end = sim.measure_end
        self.measure_s = max(sim.measure_end - sim.warmup_end, 1e-12)
        self.edge_control_bits = [0] * sim.graph.num_edges
        self.edge_total_bits = [0] * sim.graph.num_edges

        # Fixed observation samples, independent of the routing method.
        cfg = sim.cfg
        if n <= 16:
            self.sources = list(range(n))
            self.dests = {s: [d for d in range(n) if d != s] for s in self.sources}
        else:
            self.sources = sorted(self.rng.choice(n, size=min(cfg.stretch_sources, n), replace=False).tolist())
            self.dests = {}
            for s in self.sources:
                others = np.array([d for d in range(n) if d != s])
                self.dests[s] = sorted(self.rng.choice(others, size=min(cfg.stretch_destinations, n - 1), replace=False).tolist())

        self.accuracy_nodes = sorted(self.rng.choice(n, size=min(cfg.accuracy_nodes, n), replace=False).tolist())
        self.conv_sample = set(range(n)) if n <= self.convergence_nodes else set(self.rng.choice(n, size=self.convergence_nodes, replace=False).tolist())

        # On-board forecast cost for one node with no cross-node cache.
        fresh = Forecast(sim.graph, sim.forecast.geometry, sim.forecast.radio, sim.forecast.orbit_step_s, sim.packet_bits_ref, sim.processing_s)
        started = time.perf_counter()
        fresh.advance(0.0)
        self.forecast_single_node_s = time.perf_counter() - started

    def count(self, name: str, k: float, t: float) -> None:
        self.total[name] += k
        if self.warmup_end <= t < self.measure_end:
            self.window[name] += k

    def count_once(self, key, name: str, t: float) -> None:
        if key in self._once:
            return

        self._once.add(key)
        self.count(name, 1, t)

    def record_time(self, name: str, seconds: float) -> None:
        reservoir = self.timings.get(name)
        if reservoir is None:
            reservoir = self.timings[name] = Reservoir(self.reservoir_size, self.seed, 20 + len(self.timings))

        reservoir.add(seconds)

    def on_generated(self, pkt) -> None:
        if not pkt.cohort:
            return

        self.generated += 1
        self.generated_bits += pkt.payload_bits
        self.offered_bits += pkt.payload_bits
        if pkt.ends_up:
            self.generated_ends_up += 1

    def on_delivered(self, pkt, t: float) -> None:
        if self.warmup_end <= t < self.measure_end:
            self.goodput_bits += pkt.payload_bits

        if not pkt.cohort:
            return

        # Streaming delay and hop statistics of the cohort.
        delay = t - pkt.birth
        self.delivered += 1
        self.delay_sum += delay
        if delay > self.delay_max:
            self.delay_max = delay

        self.delay_sample.add(delay)
        self.hop_sum += pkt.hops
        self.hop_sample.add(pkt.hops)

        # Jitter: |D_i - D_(i-1)| between consecutive deliveries of the same flow.
        flow = (pkt.src, pkt.dst)
        last = self._last_delay.get(flow)
        if last is not None:
            self.jitter_sum += abs(delay - last)
            self.jitter_pairs += 1

        self._last_delay[flow] = delay
        self.part_sums["queue"] += pkt.queue_s
        self.part_sums["serialization"] += pkt.ser_s
        self.part_sums["propagation"] += pkt.prop_s
        self.part_sums["processing"] += pkt.proc_s
        if pkt.ends_up:
            self.delivered_ends_up += 1

        if len(self.trace) < self.keep_trace:
            self.trace.append({"pid": pkt.pid, "src": pkt.src, "dst": pkt.dst, "birth_s": pkt.birth, "delivered_s": t, "path": list(pkt.path)})

    def on_lost(self, pkt, reason: str, t: float) -> None:
        self.lost_all[reason] += 1
        if pkt.cohort:
            self.lost[reason] += 1

    def on_loop_revisit(self, sim, pkt, node: int, next_edge, visits: int, dropped: bool, hops_before: int) -> None:
        if dropped:
            self.loop_drops += 1

        limit = int(getattr(sim.cfg, "loop_sample_limit", 0) or 0)
        if limit <= 0 or len(self.loop_samples) >= limit:
            return

        protocol = sim.protocols[node]
        next_hop = None if next_edge is None else int(sim.graph.head[next_edge])
        table_age = None
        weight_now = None
        if next_edge is not None and protocol is not None:
            times = protocol.info_times(next_edge) if hasattr(protocol, "info_times") else (None, None)
            stamp = times[1] if times[1] is not None else times[0]
            table_age = None if stamp is None else sim.t - stamp
            weight_now = protocol.estimate(next_edge) if hasattr(protocol, "estimate") else None

        self.loop_samples.append({
            "t": sim.t,
            "pid": pkt.pid,
            "node": node,
            "path": list(pkt.path),
            "next_hop": next_hop,
            "visits": visits,
            "hops": hops_before,
            "ttl": pkt.ttl,
            "age_s": sim.t - pkt.birth,
            "table_age_s": table_age,
            "weight": weight_now,
            "dropped": dropped,
            "local_requeue": hops_before == pkt.hops,
        })

    def on_transmitted(self, e: int, pkt, start_t: float, end_t: float) -> None:
        in_window = self.warmup_end <= end_t < self.measure_end
        bits = pkt.bits

        # Payload: the hot path, window counters only.
        if not pkt.is_control:
            if not in_window:
                return

            if pkt.start_ok:
                self.data_tx_count += 1
                self.data_tx_bits += bits
                self.busy_s += end_t - start_t
                self.edge_total_bits[e] += bits
            else:
                self.attempted_bits += bits
                self.tx_count["attempt_data"] += 1

            return

        # Control bits by run phase, including warm-up and drain, for the init/steady split.
        name = pkt.type_name
        if pkt.start_ok:
            phase = "warmup" if end_t < self.warmup_end else ("measure" if in_window else "drain")
            self.control_bits_phase[phase] += bits

        if not in_window:
            return

        # Bits that never left on a live link are attempts, not transmissions.
        if not pkt.start_ok:
            self.attempted_bits += bits
            self.tx_count[f"attempt_{name}"] += 1
            return

        self.tx_count[name] += 1
        self.tx_bits[name] += bits
        if pkt.retransmission:
            self.retx_count[name] += 1

        self.busy_s += end_t - start_t
        self.edge_total_bits[e] += bits
        self.edge_control_bits[e] += bits

    def on_control_drop(self, pkt, reason: str, t: float) -> None:
        if self.warmup_end <= t < self.measure_end:
            self.control_drops[f"{pkt.type_name}:{reason}"] += 1

    def on_control_received(self, pkt, t: float) -> None:
        if self.warmup_end <= t < self.measure_end:
            self.control_rx[pkt.type_name] += 1

    def on_failure_event(self, sim, kind: str, element: int, starting: bool) -> None:
        # Log tape failures with whether the element was active when it hit.
        if kind == "isl":
            active = bool(sim.truth.up[2 * element] or sim.truth.up[2 * element + 1])
        else:
            active = bool(sim.node_up[element])

        self.events.append({
            "row_type": f"{kind}_failure_{'start' if starting else 'end'}",
            "t_s": sim.t,
            "element": element,
            "active_before": active,
            "phase": sim.phase(sim.t),
        })

        # A scheduled failure of an element that is already down does not break service.
        if starting and active:
            self.total[f"{kind}_failure_on_active"] += 1

    def on_true_change(self, sim, e: int, up: bool, cause: str) -> None:
        in_window = self.warmup_end <= sim.t < self.measure_end
        self._retire(sim)

        # A planned switch closes a tracker whose target state is no longer the goal.
        if cause == CAUSE_GEOMETRY:
            if in_window:
                self.planned_changes += 1

            old = self.trackers.pop(e, None)
            if old is not None:
                old.close(sim.t, superseded=True)
                self.finished_trackers.append(old)

            return

        if in_window:
            self.unplanned_changes += 1

        # A new change on a tracked edge closes the previous tracker as superseded.
        old = self.trackers.pop(e, None)
        if old is not None:
            old.close(sim.t, superseded=True)
            self.finished_trackers.append(old)

        if not in_window:
            return

        if len(self.trackers) >= self.convergence_max_active:
            self.count("convergence_skipped", 1, sim.t)
            return

        # Reachability over every live node; the observer sample is taken afterwards.
        reachable, partitioned = self._component(sim, sim.graph.tail[e])
        nodes = reachable & self.conv_sample
        if not nodes:
            self.count("convergence_without_observers", 1, sim.t)
            return

        tracker = ConvergenceTracker(e, up, cause, sim.t, sim.graph.tail[e], nodes, partitioned)
        self.trackers[e] = tracker
        for k in tracker.nodes:
            tracker.update(k, self._matches(sim, k, e, up), sim.t)

        self._retire(sim)

    def on_detect(self, sim, e: int, up: bool) -> None:
        tracker = self.trackers.get(e)
        if tracker is not None and tracker.up == up and tracker.t_detect is None:
            tracker.t_detect = sim.t

    def on_estimate_update(self, node: int, edges: list[int]) -> None:
        if not self.trackers:
            return

        sim = self._sim
        for e in edges:
            tracker = self.trackers.get(e)
            if tracker is not None and node in tracker.nodes:
                tracker.update(node, self._matches(sim, node, e, tracker.up), sim.t)

        self._retire(sim)

    def on_orbit_step(self, sim) -> None:
        self._sim = sim
        self.forecast_changes += len(sim.forecast.changed)
        self.record_time("forecast_step_s", sim.forecast.compute_time_s)

        # Forecast-driven estimates may change on any node at a step.
        for e, tracker in list(self.trackers.items()):
            for k in tracker.nodes:
                tracker.update(k, self._matches(sim, k, e, tracker.up), sim.t)

        self._retire(sim)

    def snapshot(self, sim) -> None:
        self._sim = sim
        t = sim.t
        graph = sim.graph
        tail = graph.tail
        self.snapshots += 1

        # True cost of every live edge with this run's own queues.
        w_true = sim.true_weights()
        w_list = [None if math.isnan(x) else x for x in w_true.tolist()]
        weight_of = w_list.__getitem__
        snap_violations = 0
        snap_samples = 0

        for s in self.sources:
            proto = sim.protocols[s]
            if proto is None:
                continue

            true_tree = shortest_paths(s, graph.n, graph.out_edges, graph.head, weight_of)
            plan_tree = proto.planned_tree()
            for d in self.dests[s]:
                path = plan_tree.path_edges(d, tail)
                key = (s, d)
                if self.warmup_end <= t:
                    self.route_observations += 1
                    if key in self._last_paths and self._last_paths[key] != (tuple(path) if path else None):
                        self.route_changes += 1

                self._last_paths[key] = tuple(path) if path else None

                # A pair without a true path is excluded from the stretch denominator.
                if true_tree.first_edge[d] < 0:
                    self.stretch_unreachable += 1
                    continue

                # stretch_* scores a fresh SPF. The installed tree can lag behind it.
                self._note_installed(proto, d, tail, true_tree.dist[d], w_list)
                snap_samples += 1
                if path is None:
                    self.stretch_not_found += 1
                    self.stretch_inf += 1
                    snap_violations += 1
                    continue

                cost = 0.0
                for e in path:
                    w = w_list[e]
                    if w is None:
                        cost = math.inf
                        break

                    cost += w

                if math.isinf(cost):
                    self.stretch_invalid += 1
                    self.stretch_inf += 1
                    snap_violations += 1
                    continue

                stretch = cost / true_tree.dist[d]
                if stretch < 1.0 - STRETCH_TOL:
                    self.stretch_below_one += 1

                self.stretch_finite.append(max(stretch, 1.0))
                if stretch > 1.1:
                    snap_violations += 1

        self._snapshot_accuracy(sim, w_list)
        self._snapshot_queues(sim)
        self._note_timeseries(sim, snap_violations, snap_samples)

    def finalize(self, sim) -> None:
        self._sim = sim
        for tracker in self.trackers.values():
            tracker.close(sim.t, superseded=False)
            self.finished_trackers.append(tracker)

        self.trackers = {}
        self.result, self.na_reasons = self._build_result(sim)
        self.control_rows = self._control_rows()
        self.event_rows = self.events + [tr.row() for tr in self.finished_trackers]
        self.timeseries_rows = self.timeseries

    def _matches(self, sim, k: int, e: int, up: bool) -> bool:
        proto = sim.protocols[k]
        if proto is None:
            return False

        return (proto.estimate(e) is not None) == up

    def _component(self, sim, owner: int) -> tuple[set, bool]:
        """Live nodes reachable from the owner, and whether any live node is outside that set."""
        if not sim.node_up[owner]:
            return set(), True

        graph = sim.graph
        seen = {owner}
        queue = deque([owner])
        while queue:
            u = queue.popleft()
            for e in graph.out_edges[u]:
                v = graph.head[e]
                if sim.truth.up[e] and sim.node_up[v] and v not in seen:
                    seen.add(v)
                    queue.append(v)

        live = sum(1 for up in sim.node_up if up)
        return seen, len(seen) < live

    def _retire(self, sim) -> None:
        """Free a tracker once it has reached 100%, or when the measurement window ends."""
        if sim.t >= self.measure_end:
            for tracker in self.trackers.values():
                tracker.close(self.measure_end, superseded=False)
                self.finished_trackers.append(tracker)

            self.trackers.clear()
            return

        for e, tracker in list(self.trackers.items()):
            if tracker.times[1.0] is not None:
                tracker.close(sim.t, superseded=False)
                self.finished_trackers.append(tracker)
                del self.trackers[e]

    def _note_installed(self, proto, dst: int, tail: list, true_dist: float, w_list: list) -> None:
        cached = proto._spf
        if cached is None:
            return

        path = cached.path_edges(dst, tail)
        if path is None:
            self.installed_inf += 1
            return

        cost = 0.0
        for e in path:
            w = w_list[e]
            if w is None:
                self.installed_inf += 1
                return

            cost += w

        self.installed_finite.append(max(cost / true_dist, 1.0))

    def _note_timeseries(self, sim, violations: int, samples: int) -> None:
        # Metric snapshots can be denser than the CSV series.
        step = sim.cfg.timeseries_interval_s
        bucket = int(math.floor((sim.t - self.warmup_end) / step + 1e-9))
        if bucket == self._ts_bucket:
            return

        self._ts_bucket = bucket
        self._timeseries_row(sim, violations, samples)

    def _packets_in_system(self, sim) -> int:
        """Cohort packets still queued, on the air, or in a future arrival."""
        held = 0
        for tx in sim.tx:
            pkts = [tx.current] if tx.current is not None else []
            pkts.extend(tx.fifo)
            pkts.extend(tx.ctrl)
            held += sum(1 for pkt in pkts if not pkt.is_control and pkt.cohort and not getattr(pkt, "fluid", False))

        for event in sim.queue._heap:
            kind, pkt = event[3], event[5]
            if kind == Ev.ARRIVE and pkt is not None and not pkt.is_control and pkt.cohort and not getattr(pkt, "fluid", False):
                held += 1

        return held

    def _physical_outages(self) -> list[float]:
        """Durations of failures that hit an element while it was actually up."""
        opened: dict = {}
        durations = []
        for event in self.events:
            kind = event["row_type"]
            if "_failure_" not in kind:
                continue

            key = (kind.split("_")[0], event["element"])
            if kind.endswith("_start") and event["active_before"]:
                opened[key] = event["t_s"]
            elif kind.endswith("_end") and key in opened:
                durations.append(event["t_s"] - opened.pop(key))

        return durations

    def _snapshot_accuracy(self, sim, w_list: list) -> None:
        graph = sim.graph
        truth_up = sim.truth.up
        t = sim.t
        estimates_delay = None

        for k in self.accuracy_nodes:
            proto = sim.protocols[k]
            if proto is None:
                continue

            estimates_delay = proto.estimates_delay
            tp = fp = fn = 0
            abs_err, rel_err, age_avail, age_weight = [], [], [], []
            for e in range(graph.num_edges):
                est = proto.estimate(e)
                actual = truth_up[e]
                if est is not None and actual:
                    tp += 1
                    if estimates_delay:
                        dw = abs(est - w_list[e])
                        abs_err.append(dw)
                        rel_err.append(dw / w_list[e])
                elif est is not None:
                    fp += 1
                elif actual:
                    fn += 1

                # Age of information of remote live edges, availability and weight apart.
                if actual and graph.tail[e] != k:
                    self.aoi_population += 1
                    t_avail, t_weight = proto.info_times(e)
                    if t_avail is None:
                        self.aoi_missing_avail += 1
                    else:
                        age_avail.append(t - t_avail)

                    if t_weight is None:
                        self.aoi_missing_weight += 1
                    else:
                        age_weight.append(t - t_weight)

            self.weight_abs_err.add_many(abs_err)
            self.weight_rel_err.add_many(rel_err)
            self.aoi_avail.add_many(age_avail)
            self.aoi_weight.add_many(age_weight)
            both = len(abs_err)
            union = tp + fp + fn
            true_count = tp + fn
            negatives = graph.num_edges - true_count
            self.jaccard.append(tp / union if union else 1.0)
            self.precision.append(tp / (tp + fp) if tp + fp else 1.0)
            self.recall.append(tp / true_count if true_count else 1.0)
            self.fp_rate.append(fp / negatives if negatives else 0.0)
            self.fn_rate.append(fn / true_count if true_count else 0.0)
            if estimates_delay:
                self.weight_coverage.append(both / true_count if true_count else 0.0)

        self._estimates_delay = estimates_delay

    def _snapshot_queues(self, sim) -> None:
        up = np.asarray(sim.truth.up)
        backlog = sim.backlog_bits()
        packets = np.array([tx.queued_packets + (1 if tx.busy else 0) for tx in sim.tx], dtype=float)
        self._last_queue_mean = float(backlog[up].mean()) if up.any() else None
        self.queue_bits.add_many(backlog[up])
        self.queue_pkts.add_many(packets[up])
        snr = np.asarray(sim.truth.snr)[up]
        self.snr_db.add_many(10.0 * np.log10(np.maximum(snr, 1e-30)))
        self.capacity_bps.add_many(np.asarray(sim.truth.capacity)[up])
        self.active_isl.append(int(up.sum()))

    def _timeseries_row(self, sim, violations: int, samples: int) -> None:
        control_bits = sum(self.tx_bits.values())
        dt = sim.t - self._ts_last_t
        rate = (control_bits - self._ts_last_control_bits) / dt if dt > 0 and sim.t > self.warmup_end else None
        self._ts_last_control_bits = control_bits
        self._ts_last_t = sim.t
        self.timeseries.append({
            "t_s": round(sim.t, 6),
            "phase": sim.phase(sim.t),
            "stretch_violation_eps0.1": violations / samples if samples else None,
            "stretch_samples": samples,
            "jaccard_mean": float(np.mean(self.jaccard[-len(self.accuracy_nodes):])) if self.jaccard else None,
            "control_traffic_bps": rate,
            "delivered_cohort": self.delivered,
            "queue_bits_mean": self._last_queue_mean,
            "active_directed_isl": self.active_isl[-1] if self.active_isl else None,
        })

    def _build_result(self, sim) -> tuple[dict, dict]:
        r: dict = {}
        na: dict = {}
        window = self.measure_s

        # Delivery on the cohort.
        delivered = self.delivered
        lost_total = sum(self.lost.values())
        unfinished = self.generated - delivered - lost_total
        r["generated"] = self.generated
        r["delivered"] = delivered
        r["lost"] = lost_total
        r["unfinished"] = unfinished
        r["duplicates_delivered"] = 0
        r["packets_in_system"] = 0
        r["pdr"] = delivered / self.generated if self.generated else None
        r["plr"] = lost_total / self.generated if self.generated else None
        r["pdr_ends_up"] = self.delivered_ends_up / self.generated_ends_up if self.generated_ends_up else None
        for reason in LOSS_REASONS:
            r[f"lost_{reason}"] = self.lost.get(reason, 0)

        r["lost_loop_share"] = (self.lost.get("loop", 0) / self.generated) if self.generated else None

        if not self.generated:
            for key in ("pdr", "plr", "pdr_ends_up", "lost_loop_share"):
                na[key] = "no_packets_in_cohort"

        # Delay of delivered cohort packets in ms: exact mean and max, quantiles from the sample.
        r["delay_mean_ms"] = 1e3 * self.delay_sum / delivered if delivered else None
        r["delay_median_ms"] = _scaled(self.delay_sample.quantile(50), 1e3)
        r["delay_p95_ms"] = _scaled(self.delay_sample.quantile(95), 1e3)
        r["delay_p99_ms"] = _scaled(self.delay_sample.quantile(99), 1e3)
        r["delay_max_ms"] = 1e3 * self.delay_max if delivered else None
        r["delay_quantiles_exact"] = delivered <= self.reservoir_size
        r["jitter_ms"] = 1e3 * self.jitter_sum / self.jitter_pairs if self.jitter_pairs else None
        r["jitter_pairs"] = self.jitter_pairs
        for part in ("queue", "serialization", "propagation", "processing"):
            r[f"delay_{part}_mean_ms"] = 1e3 * self.part_sums[part] / delivered if delivered else None

        if not delivered:
            for key in [k for k in r if k.startswith("delay_") or k == "jitter_ms"]:
                na[key] = "no_delivered_packets"

        r["hop_count_mean"] = self.hop_sum / delivered if delivered else None
        r["hop_count_p95"] = self.hop_sample.quantile(95)

        # Throughput and control traffic inside the measurement window.
        data_bits = self.data_tx_bits
        control_bits = sum(self.tx_bits.values())
        all_bits = data_bits + control_bits
        control_packets = sum(v for k, v in self.tx_count.items() if not k.startswith("attempt_"))
        r["offered_load_bps"] = self.offered_bits / window
        r["goodput_bps"] = self.goodput_bits / window
        r["transmit_throughput_bps"] = all_bits / window
        r["data_tx_bps"] = data_bits / window
        r["control_traffic_bps"] = control_bits / window
        r["control_traffic_bps_per_node"] = control_bits / window / sim.graph.n
        r["control_packets_tx_per_s"] = control_packets / window
        r["control_overhead_ratio"] = control_bits / all_bits if all_bits else None
        r["control_bits_per_delivered_bit"] = control_bits / self.goodput_bits if self.goodput_bits else None
        r["total_bits_per_delivered_bit"] = all_bits / self.goodput_bits if self.goodput_bits else None
        r["attempted_bits_dead_link"] = self.attempted_bits
        mean_active = float(np.mean(self.active_isl)) if self.active_isl else 0.0
        r["utilization"] = self.busy_s / (mean_active * window) if mean_active else None
        if not all_bits:
            na["control_overhead_ratio"] = "no_transmissions"

        if not self.goodput_bits:
            na["control_bits_per_delivered_bit"] = na["total_bits_per_delivered_bit"] = "no_goodput"

        # Control traffic per directed ISL (only links active at some snapshot count).
        per_link = np.asarray(self.edge_control_bits, dtype=float) / window
        active_mask = np.asarray(self.edge_total_bits) > 0
        r["control_bps_per_link_mean"] = float(per_link[active_mask].mean()) if active_mask.any() else None
        r["control_bps_per_link_p95"] = float(np.percentile(per_link[active_mask], 95)) if active_mask.any() else None
        r["control_bps_per_link_max"] = float(per_link.max()) if per_link.size else None
        r["control_bits_warmup"] = self.control_bits_phase.get("warmup", 0)
        r["control_bits_measure"] = self.control_bits_phase.get("measure", 0)
        r["control_bits_drain"] = self.control_bits_phase.get("drain", 0)

        # Protocol counters in the window.
        w = self.window
        r["updates_initiated_per_s"] = w.get("updates_initiated", 0) / window
        r["records_initiated_per_s"] = w.get("records_initiated", 0) / window
        for cause in ("init", "interval", "avail_change", "avail_confirm", "threshold", "period"):
            r[f"origination_{cause}"] = int(w.get(f"origination_reason_{cause}", 0))
        r["forwarded_update_copies"] = int(w.get("flood_forwarded_copies", 0))
        r["retransmissions"] = int(w.get("flood_retransmissions", 0))
        r["duplicate_updates"] = int(w.get("flood_duplicates", 0))
        r["lost_updates"] = int(w.get("flood_lost_updates", 0))
        r["abandoned_updates_link_down"] = int(w.get("flood_abandoned_link_down", 0))
        r["hello_packets"] = self.tx_count.get("hello", 0)
        r["ack_packets"] = self.tx_count.get("ack", 0)
        r["control_dropped_packets"] = int(sum(self.control_drops.values()))
        r["control_not_sent"] = int(w.get("control_not_sent", 0))
        r["orbi_weight_clamped"] = int(self.total.get("orbi_weight_clamped", 0))
        r["orbi_weight_fallback"] = int(self.total.get("orbi_weight_fallback", 0))
        r["orbi_incompatible_version"] = int(self.total.get("orbi_incompatible_version", 0))
        r["loop_revisits"] = int(w.get("loop_revisits", 0))
        r["loop_drops"] = int(self.loop_drops)
        r["rerouted_on_detection"] = int(w.get("rerouted_on_detection", 0))

        # Route stretch over snapshots with a true path.
        samples = len(self.stretch_finite) + self.stretch_inf
        finite = np.asarray(self.stretch_finite)
        r["stretch_samples"] = samples
        r["stretch_inf_count"] = self.stretch_inf
        r["stretch_unreachable_pairs"] = self.stretch_unreachable
        r["stretch_below_one_count"] = self.stretch_below_one
        r["path_not_found_fraction"] = self.stretch_not_found / samples if samples else None
        r["path_invalid_fraction"] = self.stretch_invalid / samples if samples else None
        r["stretch_finite_mean"] = float(finite.mean()) if finite.size else None
        r["stretch_finite_median"] = float(np.median(finite)) if finite.size else None
        r["stretch_finite_p95"] = float(np.percentile(finite, 95)) if finite.size else None
        r["stretch_finite_p99"] = float(np.percentile(finite, 99)) if finite.size else None
        full = np.concatenate([finite, np.full(self.stretch_inf, np.inf)]) if samples else np.zeros(0)
        r["stretch_mean"] = float(full.mean()) if samples else None
        r["stretch_median"] = float(np.median(full)) if samples else None
        r["stretch_p95"] = float(np.percentile(full, 95, method="higher")) if samples else None
        r["stretch_p99"] = float(np.percentile(full, 99, method="higher")) if samples else None
        for eps in STRETCH_EPSILONS:
            r[f"stretch_violation_eps{eps}"] = stretch_violation_fraction(self.stretch_finite, self.stretch_inf, eps)

        if not samples:
            for key in [k for k in r if k.startswith("stretch_") and r[k] is None]:
                na[key] = "no_stretch_samples"

        installed = len(self.installed_finite) + self.installed_inf
        installed_full = np.concatenate([self.installed_finite, np.full(self.installed_inf, np.inf)]) if installed else np.zeros(0)
        r["stretch_installed_samples"] = installed
        r["stretch_installed_mean"] = float(installed_full.mean()) if installed else None
        r["stretch_installed_violation_eps0.1"] = float((installed_full > 1.1).mean()) if installed else None
        if not installed:
            na["stretch_installed_mean"] = na["stretch_installed_violation_eps0.1"] = "no_forwarding_tree_yet"

        r["route_changes_per_pair_s"] = self.route_changes / self.route_observations / sim.cfg.snapshot_interval_s if self.route_observations else None
        r["route_change_pairs"] = sum(len(v) for v in self.dests.values())

        # State accuracy and age of information.
        r["topology_jaccard_mean"] = _mean(self.jaccard)
        r["topology_precision_mean"] = _mean(self.precision)
        r["topology_recall_mean"] = _mean(self.recall)
        r["topology_fp_rate_mean"] = _mean(self.fp_rate)
        r["topology_fn_rate_mean"] = _mean(self.fn_rate)
        if self._estimates_flag():
            r["weight_mae_ms"] = _scaled(self.weight_abs_err.mean(), 1e3)
            r["weight_rmse_ms"] = _scaled(self.weight_abs_err.rms(), 1e3)
            r["weight_rel_err_mean"] = _mean(self.weight_rel_err)
            r["weight_coverage_mean"] = _mean(self.weight_coverage)
        else:
            for key in ("weight_mae_ms", "weight_rmse_ms", "weight_rel_err_mean", "weight_coverage_mean"):
                r[key] = None
                na[key] = "criterion_is_not_delay"

        r["aoi_avail_mean_s"] = _mean(self.aoi_avail)
        r["aoi_avail_p95_s"] = _pct(self.aoi_avail, 95)
        r["aoi_weight_mean_s"] = _mean(self.aoi_weight)
        r["aoi_weight_p95_s"] = _pct(self.aoi_weight, 95)
        r["aoi_missing_avail_fraction"] = self.aoi_missing_avail / self.aoi_population if self.aoi_population else None
        r["aoi_missing_weight_fraction"] = self.aoi_missing_weight / self.aoi_population if self.aoi_population else None
        for key in ("aoi_avail_mean_s", "aoi_avail_p95_s"):
            if r[key] is None:
                na[key] = "forecast_only_no_remote_measurements"

        for key in ("aoi_weight_mean_s", "aoi_weight_p95_s"):
            if r[key] is None:
                na[key] = "no_remote_weight_information"

        # Queues and channels.
        r["queue_bits_mean"] = _mean(self.queue_bits)
        r["queue_bits_p95"] = _pct(self.queue_bits, 95)
        r["queue_bits_max"] = self.queue_bits.maximum
        r["queue_pkts_mean"] = _mean(self.queue_pkts)
        r["queue_pkts_p95"] = _pct(self.queue_pkts, 95)
        r["buffer_drops"] = self.lost.get("buffer_overflow", 0)
        r["queue_wait_mean_ms"] = r["delay_queue_mean_ms"]
        r["snr_db_p5"] = _pct(self.snr_db, 5)
        r["snr_db_median"] = _pct(self.snr_db, 50)
        r["snr_db_p95"] = _pct(self.snr_db, 95)
        r["capacity_mbps_mean"] = _scaled(self.capacity_bps.mean(), 1e-6)
        r["active_directed_isl_mean"] = mean_active if self.active_isl else None
        r["isl_failures_hitting_active"] = int(self.total.get("isl_failure_on_active", 0))
        r["sat_failures_hitting_active"] = int(self.total.get("sat_failure_on_active", 0))
        r["planned_link_changes"] = self.planned_changes
        r["forecast_link_changes"] = self.forecast_changes
        r["unplanned_link_changes"] = self.unplanned_changes

        # Convergence after unplanned changes.
        r.update(self._convergence_summary(na))

        # Computation and memory.
        for name in ("spf_s", "lsdb_update_s", "forecast_step_s", "threshold_update_s"):
            res = self.timings.get(name)
            r[f"{name}_count"] = res.count if res else 0
            r[f"{name}_mean"] = res.mean() if res else None
            r[f"{name}_p95"] = res.quantile(95) if res else None
            if res is None:
                na[f"{name}_mean"] = na[f"{name}_p95"] = "not_performed_by_method"

        run_s = max(sim.t, 1e-12)
        r["spf_per_s_per_node"] = (self.timings["spf_s"].count / run_s / sim.graph.n) if "spf_s" in self.timings else 0.0
        r["forecast_single_node_s"] = self.forecast_single_node_s
        alive = [p for p in sim.protocols if p is not None]
        r["logical_memory_bytes_per_node"] = float(np.mean([p.logical_memory_bytes() for p in alive])) if alive else None
        r["peak_rss_bytes"] = peak_rss_bytes()
        r["wall_clock_s"] = time.perf_counter() - self.started_wall
        r["events_processed"] = sim.queue.processed
        r["sim_time_s"] = sim.t

        # Conservation from where packets actually are, not from the residual alone.
        residing = self._packets_in_system(sim)
        extra = delivered + lost_total + residing - self.generated
        r["packets_in_system"] = residing
        r["duplicates_delivered"] = extra if extra > 0 else 0
        r["conservation_ok"] = extra == 0
        return r, na

    def _estimates_flag(self) -> bool:
        return bool(getattr(self, "_estimates_delay", True))

    def _convergence_summary(self, na: dict) -> dict:
        r = {}
        trackers = self.finished_trackers
        r["convergence_events"] = len(trackers)
        r["convergence_censored"] = sum(1 for tr in trackers if tr.times[1.0] is None)
        r["convergence_partitioning_events"] = sum(1 for tr in trackers if tr.partition)
        r["convergence_without_observers"] = int(self.window.get("convergence_without_observers", 0))
        for level in CONVERGENCE_LEVELS:
            tag = int(round(level * 100))
            from_event = [tr.times[level] for tr in trackers if tr.times[level] is not None]
            from_detect = [tr.times[level] - (tr.t_detect - tr.t0) for tr in trackers if tr.times[level] is not None and tr.t_detect is not None]
            r[f"convergence{tag}_mean_s"] = _mean(from_event)
            r[f"convergence{tag}_p95_s"] = _pct(from_event, 95)
            r[f"convergence{tag}_from_detect_mean_s"] = _mean([max(0.0, x) for x in from_detect])

        detect = [tr.t_detect - tr.t0 for tr in trackers if tr.t_detect is not None]
        r["detection_latency_mean_s"] = _mean(detect)
        r["convergence_skipped"] = int(self.total.get("convergence_skipped", 0))
        outages = self._physical_outages()
        r["physical_outage_mean_s"] = float(np.mean(outages)) if outages else None
        r["service_loss_window_mean_s"] = None
        if not trackers:
            for key in [k for k in r if r[k] is None and k != "physical_outage_mean_s"]:
                na[key] = "no_unplanned_change_in_window"

        if r["physical_outage_mean_s"] is None:
            na["physical_outage_mean_s"] = "no_failure_of_an_active_element"

        na["service_loss_window_mean_s"] = "split into physical_outage_mean_s, detection_latency_mean_s and convergence100_mean_s"
        return r

    def _control_rows(self) -> list[dict]:
        names = sorted({k for k in self.tx_count if not k.startswith("attempt_")} | {k.split(":")[0] for k in self.control_drops} | set(self.control_rx))
        rows = []
        for name in names:
            rows.append({
                "message_type": name,
                "transmissions": self.tx_count.get(name, 0),
                "bits": self.tx_bits.get(name, 0),
                "bits_per_s": self.tx_bits.get(name, 0) / self.measure_s,
                "retransmissions": self.retx_count.get(name, 0),
                "received": self.control_rx.get(name, 0),
                "dropped": sum(v for k, v in self.control_drops.items() if k.split(":")[0] == name),
                "attempts_on_dead_link": self.tx_count.get(f"attempt_{name}", 0),
                "initiated": int(self.window.get(f"initiated_{name}", 0)),
            })

        return rows


class ConvergenceTracker:
    """Spread of one unplanned change of a directed ISL over sampled reachable nodes."""

    def __init__(self, edge: int, up: bool, cause: str, t0: float, owner: int, nodes: set, partitioned: bool) -> None:
        self.edge = edge
        self.up = up
        self.cause = cause
        self.t0 = t0
        self.owner = owner
        self.nodes = nodes
        self.partition = partitioned
        self.ok: set = set()
        self.t_detect: float | None = None
        self.times = {level: None for level in CONVERGENCE_LEVELS}
        self.closed_at: float | None = None
        self.superseded = False

    def update(self, node: int, matches: bool, t: float) -> None:
        if self.closed_at is not None:
            return

        if matches:
            self.ok.add(node)
        else:
            self.ok.discard(node)

        # First time each agreement level is reached, measured from the physical event.
        share = len(self.ok) / len(self.nodes) if self.nodes else 1.0
        for level in CONVERGENCE_LEVELS:
            if self.times[level] is None and share >= level - 1e-12:
                self.times[level] = t - self.t0

    def close(self, t: float, superseded: bool) -> None:
        self.closed_at = t
        self.superseded = superseded

    def row(self) -> dict:
        return {
            "row_type": "convergence",
            "t_s": self.t0,
            "element": self.edge,
            "owner": self.owner,
            "change": "up" if self.up else "down",
            "cause": self.cause,
            "sampled_reachable_nodes": len(self.nodes),
            "partition": self.partition,
            "detection_latency_s": None if self.t_detect is None else self.t_detect - self.t0,
            "conv90_s": self.times[0.9],
            "conv95_s": self.times[0.95],
            "conv100_s": self.times[1.0],
            "censored": self.times[1.0] is None,
            "superseded": self.superseded,
            "closed_at_s": self.closed_at,
        }


class Reservoir:
    """Bounded deterministic uniform sample (algorithm R) with exact count, mean, RMS and max.

    Quantiles are exact while ``count <= size`` and estimated from the sample beyond it.
    """

    def __init__(self, size: int, seed: int, stream: int = 7) -> None:
        self.size = size
        self.values = np.empty(size)
        self.filled = 0
        self.count = 0
        self.total = 0.0
        self.total_sq = 0.0
        self.maximum: float | None = None
        self._py_rng = random.Random(seed * 1009 + stream)
        self._np_rng = np.random.default_rng([seed, stream])

    def add(self, x: float) -> None:
        self.count += 1
        self.total += x
        self.total_sq += x * x
        if self.maximum is None or x > self.maximum:
            self.maximum = float(x)

        if self.filled < self.size:
            self.values[self.filled] = x
            self.filled += 1
            return

        j = self._py_rng.randrange(self.count)
        if j < self.size:
            self.values[j] = x

    def add_many(self, xs) -> None:
        xs = np.asarray(xs, dtype=float)
        if xs.size == 0:
            return

        # Exact moments, then fill the free slots, then algorithm R for the rest.
        start = self.count
        self.count += xs.size
        self.total += float(xs.sum())
        self.total_sq += float((xs * xs).sum())
        top = float(xs.max())
        self.maximum = top if self.maximum is None else max(self.maximum, top)
        take = min(self.size - self.filled, xs.size)
        self.values[self.filled:self.filled + take] = xs[:take]
        self.filled += take
        rest = xs[take:]
        if rest.size:
            seen = start + take + np.arange(1, rest.size + 1)
            j = (self._np_rng.random(rest.size) * seen).astype(np.int64)
            keep = j < self.size
            self.values[j[keep]] = rest[keep]

    def mean(self) -> float | None:
        return self.total / self.count if self.count else None

    def rms(self) -> float | None:
        return math.sqrt(self.total_sq / self.count) if self.count else None

    def quantile(self, q: float) -> float | None:
        return float(np.percentile(self.values[:self.filled], q)) if self.filled else None

    def __len__(self) -> int:
        return self.count


def aggregate(rows: list[dict], group_keys: list[str], metric_keys: list[str]) -> list[dict]:
    """Mean, std, median and a t-based 95% CI over independent runs of each group."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[tuple(row.get(k) for k in group_keys)].append(row)

    out = []
    for key, members in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        done = [m for m in members if m.get("status") == "ok"]
        agg = dict(zip(group_keys, key))
        agg["runs_planned"] = len(members)
        agg["runs_completed"] = len(done)
        for metric in metric_keys:
            values = [m.get(metric) for m in done]
            values = [float(v) for v in values if isinstance(v, (int, float)) and not isinstance(v, bool) and v is not None]
            finite = [v for v in values if math.isfinite(v)]
            agg[f"{metric}__n"] = len(values)
            if not values:
                continue

            if len(finite) < len(values):
                agg[f"{metric}__inf_runs"] = len(values) - len(finite)

            arr = np.asarray(values)
            agg[f"{metric}__mean"] = float(arr.mean())
            agg[f"{metric}__median"] = float(np.median(arr))
            if len(finite) >= 2 and len(finite) == len(values):
                std = float(arr.std(ddof=1))
                half = _t95(len(arr)) * std / math.sqrt(len(arr))
                agg[f"{metric}__std"] = std
                agg[f"{metric}__ci95_low"] = float(arr.mean() - half)
                agg[f"{metric}__ci95_high"] = float(arr.mean() + half)

        out.append(agg)

    return out


def _scaled(value: float | None, factor: float) -> float | None:
    return None if value is None else factor * value


def _mean(values) -> float | None:
    if isinstance(values, Reservoir):
        return values.mean()

    return float(np.mean(values)) if len(values) else None


def _pct(values, q: float) -> float | None:
    if isinstance(values, Reservoir):
        return values.quantile(q)

    return float(np.percentile(values, q)) if len(values) else None


def _t95(n: int) -> float:
    # Two-sided 97.5% Student quantile for n - 1 degrees of freedom; Cornish-Fisher beyond 30.
    df = n - 1
    if df <= len(_T975):
        return _T975[df - 1]

    return 1.959964 + 2.372 / df


_T975 = (
    12.7062, 4.3027, 3.1824, 2.7764, 2.5706, 2.4469, 2.3646, 2.3060, 2.2622, 2.2281,
    2.2010, 2.1788, 2.1604, 2.1448, 2.1314, 2.1199, 2.1098, 2.1009, 2.0930, 2.0860,
    2.0796, 2.0739, 2.0687, 2.0639, 2.0595, 2.0555, 2.0518, 2.0484, 2.0452, 2.0423,
)
