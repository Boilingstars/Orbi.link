"""Discrete-event RF-ISL network simulator.

Packets move by events: enqueue, start and end of serialization, propagation plus
processing, arrival. Geometry and the forecast change every orbit step; serialization
and propagation times are never rounded to that step. Payload and control packets
share the per-direction FIFO, buffer and link rate.

Link loss rules, the same for every method:
* a packet started on a truly dead ISL is lost as ``link_down`` and its bits are only
  "attempted", never counted as transmitted;
* if the ISL breaks between the start of serialization and the arrival, the packet is
  lost as ``link_break``; the occupied air time is not returned;
* payload is never retransmitted; control has its own ACK mechanism in flooding;
* the owner learns a change only after a detection delay: 0 for planned geometry or
  schedule switches (the terminal executes them), ``detect_*_delay_s`` otherwise;
  on detection of a loss the queued payload of that ISL is rerouted by the same node.

Conservation: generated = delivered + lost (by reason) + unfinished at the end.
"""

from __future__ import annotations

import itertools
import math

import numpy as np

from orbilink.config import MethodConfig, ProtocolSet, ScenarioConfig, SimConfig
from orbilink.control.messages import HelloMessage
from orbilink.control.wire_format import data_packet_bits, message_bits
from orbilink.events import Ev, EventQueue
from orbilink.node import NodeView, OracleView
from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.packets import ControlPacket, DataPacket, FluidChunk
from orbilink.queues import LinkTransmitter
from orbilink.routing import protocol_class
from orbilink.routing.weights import link_weight
from orbilink.fluid import fluid_step, fluid_step_cpp
from orbilink.tape import STREAM_PROBE, STREAM_PROTOCOL, STREAM_SNAPSHOT, EventTape, rng_stream
from orbilink.topology import CAUSE_GEOMETRY, Forecast, PotentialGraph, TrueNetwork


class Simulator:
    def __init__(self, *, graph: PotentialGraph, truth: TrueNetwork, forecast: Forecast, sim_cfg: SimConfig,
                 scenario: ScenarioConfig, tape: EventTape, method: MethodConfig, protocols: ProtocolSet,
                 observer, warmup_s: float, measure_s: float, drain_s: float, seed: int) -> None:
        self.graph = graph
        self.truth = truth
        self.forecast = forecast
        self.cfg = sim_cfg
        self.scenario = scenario
        self.tape = tape
        self.method = method
        self.flooding_cfg = protocols.flooding
        self.observer = observer
        self.seed = seed

        # Measurement windows: warm-up, measurement, drain.
        self.warmup_end = warmup_s
        self.measure_end = warmup_s + measure_s
        self.t_end = warmup_s + measure_s + drain_s
        self.t = 0.0

        # Shared sizes and per-method detection overrides.
        self.protocol_cls = protocol_class(method.protocol)
        overrides = self.protocol_cls.sim_overrides(method.params)
        self.payload_bits = 8 * sim_cfg.payload_bytes
        self.data_bits = data_packet_bits(sim_cfg.payload_bytes, sim_cfg.framing_profile)
        self.packet_bits_ref = self.data_bits
        self.processing_s = truth.radio.cfg.processing_delay_s
        self.buffer_bits = 8 * (scenario.buffer_bytes or sim_cfg.buffer_bytes)
        self.detect_down_s = overrides.get("detect_down_delay_s", sim_cfg.detect_down_delay_s)
        self.detect_up_s = sim_cfg.detect_up_delay_s
        self.detect_geometry_s = sim_cfg.detect_geometry_delay_s
        self.hello_interval_s = overrides.get("hello_interval_s", sim_cfg.hello_interval_s)
        self.hello_on = sim_cfg.hello_enabled and self.protocol_cls.uses_hello
        self.hello_bits = message_bits(HelloMessage(0, 0, 0), sim_cfg.framing_profile)
        self.nominal_rate = 1e6

        # Per directed edge state.
        num_edges = graph.num_edges
        self.tx = [LinkTransmitter(e, self.buffer_bits) for e in range(num_edges)]
        self.local_up = [False] * num_edges
        self.measured_w: list = [None] * num_edges
        self.measured_c = [0.0] * num_edges
        self.detect_token = [0] * num_edges
        self.edge_epoch = [0] * num_edges
        self.true_w: list = [None] * num_edges
        self.truth_weight_version = 0

        # Per node state.
        self.node_up = [True] * graph.n
        self.node_epoch = [0] * graph.n
        self.views: list = [None] * graph.n
        self.protocols: list = [None] * graph.n
        self.protocol_rng = rng_stream(seed, STREAM_PROTOCOL)
        self._traffic: tuple = ((), (), ())
        self._probe = ()
        self._probe_done: set = set()
        self._bg_done: set = set()
        self._pending_bg: list = []
        self._pending_pos: list = []
        self._traffic_chunk = -1
        self._next_pid = 0
        self._traffic_cursor = 0
        self.phase_s = float(getattr(scenario, "phase_s", 0.0) or 0.0)
        self.hybrid = sim_cfg.traffic_model == "hybrid" and sim_cfg.probe_fraction < 1.0
        self._fluid_step = fluid_step_cpp if sim_cfg.backend == "cpp" else fluid_step
        if sim_cfg.backend == "cpp":
            from orbilink.fluid import require_cpp

            require_cpp()
        self.queue = EventQueue()
        self._timer_tokens = itertools.count(1)
        self._handlers = {
            Ev.ORBIT: self._on_orbit,
            Ev.LINK_FAIL: self._on_link_fail,
            Ev.LINK_RECOVER: self._on_link_recover,
            Ev.NODE_FAIL: self._on_node_fail,
            Ev.NODE_RECOVER: self._on_node_recover,
            Ev.INTERFERENCE: self._on_interference,
            Ev.DETECT: self._on_detect,
            Ev.OBSERVE: self._on_observe,
            Ev.ARRIVE: self._on_arrive,
            Ev.TIMER: self._on_timer,
            Ev.HELLO: self._on_hello,
            Ev.TX_END: self._on_tx_end,
            Ev.GENERATE: self._on_generate,
            Ev.SNAPSHOT: self._on_snapshot,
            Ev.END: self._on_end,
            Ev.FLUID: self._on_fluid,
        }

    def run(self) -> None:
        self.start()
        self.advance()
        self.finish()

    def start(self) -> None:
        self._initialise()
        self.running = True

    def advance(self, until: float = math.inf) -> None:
        # Events in (time, priority, insertion) order until the end marker or ``until``.
        self.queue.dispatch([self._handlers[kind] for kind in Ev], self, until)

    def finish(self) -> None:
        self.observer.finalize(self)

    def send_control(self, node: int, e: int, pkt: ControlPacket) -> bool:
        if not self.node_up[node] or not self.local_up[e]:
            return False

        return self._enqueue(e, pkt)

    def schedule_timer(self, node: int, epoch: int, delay_s: float, key) -> int:
        token = next(self._timer_tokens)
        self.queue.push(self.t + max(0.0, delay_s), Ev.TIMER, node, (epoch, token), key)
        return token

    def phase(self, t: float) -> str:
        if t < self.warmup_end:
            return "warmup"

        if t < self.measure_end:
            return "measure"

        return "drain"

    def backlog_bits(self) -> np.ndarray:
        t = self.t
        return np.fromiter((tx.backlog_bits(t) for tx in self.tx), dtype=float, count=len(self.tx))

    def true_weights(self) -> np.ndarray:
        up, distance, capacity = self.truth.snapshot_arrays()
        w = link_weight(distance, capacity, self.packet_bits_ref, self.backlog_bits(), self.processing_s)
        return np.where(up, w, np.nan)

    def _initialise(self) -> None:
        truth, forecast, graph = self.truth, self.forecast, self.graph

        # Initial geometry and forecast; neighbour discovery is complete at t = 0.
        truth.update_geometry(self.phase_s)
        forecast.advance(self.phase_s)
        if self.scenario.background_interference_ratio > 0.0:
            truth.set_background_interference(self.scenario.background_interference_ratio)

        positive = [c for c in forecast.capacities if c > 0]
        if positive:
            self.nominal_rate = float(np.median(positive))

        self.local_up = list(truth.up)
        for e in range(graph.num_edges):
            self._measure(e)

        self._refresh_true_weights()
        self.observer.attach(self)

        # Protocols start in node order.
        for node in range(graph.n):
            self._start_protocol(node)

        self._schedule_exogenous()

    def _schedule_exogenous(self) -> None:
        q, tape, cfg = self.queue, self.tape, self.cfg

        if self.truth.geometry.dynamic:
            q.push(cfg.orbit_step_s, Ev.ORBIT)

        q.push(cfg.observation_interval_s, Ev.OBSERVE)
        if self.hello_on:
            q.push(self.hello_interval_s, Ev.HELLO)

        self._load_traffic_chunk(0)
        for start, end, link in tape.isl_failures:
            q.push(float(start), Ev.LINK_FAIL, int(link))
            q.push(float(end), Ev.LINK_RECOVER, int(link))

        for start, end, node in tape.sat_failures:
            q.push(float(start), Ev.NODE_FAIL, int(node))
            q.push(float(end), Ev.NODE_RECOVER, int(node))

        for start, end, edge, ratio in tape.interference:
            q.push(float(start), Ev.INTERFERENCE, int(edge), float(ratio))
            q.push(float(end), Ev.INTERFERENCE, int(edge), -float(ratio))

        self._schedule_snapshots()
        q.push(self.t_end, Ev.END)

    def _schedule_snapshots(self) -> None:
        interval = self.cfg.snapshot_interval_s
        start, end = self.warmup_end, self.measure_end
        if interval <= 0.0 or end <= start:
            return

        # One uniform draw in each bin. The stream depends on the seed only, so every
        # method of a scenario sees the same moments and none are locked to the burst phase.
        rng = rng_stream(self.seed, STREAM_SNAPSHOT)
        t = start
        while t < end - 1e-15:
            hi = min(t + interval, end)
            self.queue.push(t + float(rng.random()) * (hi - t), Ev.SNAPSHOT)
            t = hi

    def _start_protocol(self, node: int) -> None:
        view_cls = OracleView if self.protocol_cls.protocol_name == "oracle" else NodeView
        view = view_cls(self, node, self.node_epoch[node], self.protocol_rng)
        protocol = self.protocol_cls(view, self.method, self.flooding_cfg)
        self.views[node] = view
        self.protocols[node] = protocol
        protocol.on_init()

    def _on_orbit(self, a, b, c) -> None:
        changes = self.truth.update_geometry(self.phase_s + self.t)
        self.forecast.advance(self.phase_s + self.t)
        self._apply_changes(changes)
        self._refresh_true_weights()
        self.observer.on_orbit_step(self)

        next_t = self.t + self.cfg.orbit_step_s
        if next_t < self.t_end:
            self.queue.push(next_t, Ev.ORBIT)

    def _on_link_fail(self, link, b, c) -> None:
        self.observer.on_failure_event(self, "isl", link, True)
        self._apply_changes(self.truth.set_link_failure(link, True))

    def _on_link_recover(self, link, b, c) -> None:
        self.observer.on_failure_event(self, "isl", link, False)
        self._apply_changes(self.truth.set_link_failure(link, False))

    def _on_interference(self, edge, ratio, c) -> None:
        self._apply_changes(self.truth.add_interference(edge, ratio))

    def _on_node_fail(self, node, b, c) -> None:
        if not self.node_up[node]:
            return

        self.observer.on_failure_event(self, "sat", node, True)
        self.node_up[node] = False
        self.node_epoch[node] += 1
        self.protocols[node] = None
        self.views[node] = None

        # Everything held by the satellite is lost with it.
        for e in self.graph.out_edges[node]:
            tx = self.tx[e]
            if tx.busy:
                tx.token += 1
                tx.busy = False
                self._drop(tx.current, "node_down")
                tx.current = None

            for pkt in tx.flush():
                self._drop(pkt, "node_down")

            self.local_up[e] = False
            self.measured_w[e] = None

        self._apply_changes(self.truth.set_node_failure(node, True))

    def _on_node_recover(self, node, b, c) -> None:
        if self.node_up[node]:
            return

        # A restarted satellite comes back with a new epoch and empty state, then its links return.
        self.observer.on_failure_event(self, "sat", node, False)
        self.node_up[node] = True
        self._start_protocol(node)
        self._apply_changes(self.truth.set_node_failure(node, False))

    def _apply_changes(self, changes: list) -> None:
        if not changes:
            return

        for e, up, cause in changes:
            if not up:
                self.edge_epoch[e] += 1

            # The owner learns the change after the delay of its cause.
            if cause == CAUSE_GEOMETRY:
                delay = self.detect_geometry_s
            else:
                delay = self.detect_down_s if not up else self.detect_up_s

            self.detect_token[e] += 1
            self.queue.push(self.t + delay, Ev.DETECT, e, up, self.detect_token[e])

        # The observer sees the change after the truth (and the Oracle's view) is updated.
        self._refresh_true_weights()
        for e, up, cause in changes:
            self.observer.on_true_change(self, e, up, cause)

    def _on_detect(self, e, up, token) -> None:
        if token != self.detect_token[e]:
            return

        node = self.graph.tail[e]
        if not self.node_up[node] or self.local_up[e] == up:
            return

        self.local_up[e] = up
        self._measure(e)

        # On a detected loss the node reroutes the payload waiting for that ISL.
        if not up:
            for pkt in self.tx[e].flush():
                if pkt.is_control:
                    self.observer.on_control_drop(pkt, "link_down_detected", self.t)
                else:
                    self.observer.count("rerouted_on_detection", 1, self.t)
                    self._forward(pkt, node)

        self.observer.on_detect(self, e, up)
        self.protocols[node].on_local_observation([e], "detect")

    def _on_observe(self, a, b, c) -> None:
        graph = self.graph

        # Every live node measures its own outgoing ISLs, then its protocol reacts.
        for node in range(graph.n):
            if not self.node_up[node]:
                continue

            edges = graph.out_edges[node]
            for e in edges:
                self._measure(e)

            self.protocols[node].on_local_observation(edges, "periodic")

        self._refresh_true_weights()
        next_t = self.t + self.cfg.observation_interval_s
        if next_t < self.t_end:
            self.queue.push(next_t, Ev.OBSERVE)

    def _on_hello(self, a, b, c) -> None:
        graph = self.graph

        # One HELLO per live outgoing ISL as believed by its owner.
        for node in range(graph.n):
            if not self.node_up[node]:
                continue

            msg = HelloMessage(node, self.node_epoch[node], int(self.t / self.hello_interval_s))
            for e in graph.out_edges[node]:
                if self.local_up[e]:
                    self._enqueue(e, ControlPacket("hello", msg, self.hello_bits, "hello"))

        next_t = self.t + self.hello_interval_s
        if next_t < self.t_end:
            self.queue.push(next_t, Ev.HELLO)

    def _on_timer(self, node, stamp, key) -> None:
        epoch, token = stamp
        if not self.node_up[node] or self.node_epoch[node] != epoch:
            return

        view = self.views[node]
        if view.timers.get(key) != token:
            # Cancelled or replaced timers stay in the heap until this check.
            self.queue.skipped += 1
            return

        del view.timers[key]
        self.protocols[node].on_timer(key)

    def _on_fluid(self, until_t, b, c) -> None:
        self._flush_background(float(until_t))
        times, _, _ = self._traffic
        if self._traffic_cursor >= len(times):
            self._load_traffic_chunk(self._traffic_chunk + 1)

    def _on_generate(self, index, b, c) -> None:
        times, sources, destinations = self._traffic
        src, dst = sources[index], destinations[index]

        if self.hybrid:
            # Only this source flushes: a probe must not split every other source's window.
            self._flush_background(self.t, sources[index])

        # Create the payload packet and tag it with its measurement cohort.
        pkt = DataPacket(self._next_pid, src, dst, self.data_bits, self.payload_bits, self.t, self.cfg.ttl_hops)
        self._next_pid += 1
        pkt.cohort = self.warmup_end <= self.t < self.measure_end
        pkt.ends_up = self.node_up[src] and self.node_up[dst]
        self.observer.on_generated(pkt)

        if not self.node_up[src]:
            self._drop(pkt, "src_down")
        else:
            self._forward(pkt, src)

        if self.hybrid:
            self._probe_done.add(index)
            self._advance_traffic_cursor()
            if self._traffic_cursor >= len(times):
                self._load_traffic_chunk(self._traffic_chunk + 1)
        elif index + 1 < len(times):
            self.queue.push(times[index + 1], Ev.GENERATE, index + 1)
        else:
            self._load_traffic_chunk(self._traffic_chunk + 1)

    def _load_traffic_chunk(self, k: int) -> None:
        traffic = self.tape.traffic
        while k < traffic.num_chunks:
            times, sources, destinations = traffic.chunk(k)
            if times.size:
                self._traffic = (times.tolist(), sources.tolist(), destinations.tolist())
                self._probe = self._probe_mask(k, times.size)
                self._probe_done = set()
                self._bg_done = set()
                self._pending_bg = [[] for _ in range(self.graph.n)]
                self._pending_pos = [0] * self.graph.n
                for i, src in enumerate(self._traffic[1]):
                    if not self._probe[i]:
                        self._pending_bg[src].append(i)

                self._traffic_chunk = k
                self._traffic_cursor = 0
                if self.hybrid:
                    self._schedule_hybrid_chunk()
                else:
                    self.queue.push(self._traffic[0][0], Ev.GENERATE, 0)
                return

            k += 1

    def _schedule_hybrid_chunk(self) -> None:
        times, _, _ = self._traffic
        if not times:
            self._load_traffic_chunk(self._traffic_chunk + 1)
            return

        # Probes stay on their own times. Background of one window is flushed together.
        for i, t in enumerate(times):
            if self._probe[i]:
                self.queue.push(t, Ev.GENERATE, i)

        window = math.floor(times[0] / self.cfg.aggregation_s)
        last = times[0]
        for t in times[1:]:
            current = math.floor(t / self.cfg.aggregation_s)
            if current != window:
                self.queue.push(last, Ev.FLUID, last)
                window = current

            last = t

        self.queue.push(last, Ev.FLUID, last)

    def _flush_background(self, until_t: float, src: int | None = None) -> None:
        times, _, _ = self._traffic
        sources = [src] if src is not None else range(self.graph.n)
        ids = []
        for node in sources:
            pos = self._pending_pos[node]
            pending = self._pending_bg[node]
            while pos < len(pending) and times[pending[pos]] <= until_t + 1e-15:
                ids.append(pending[pos])
                pos += 1

            self._pending_pos[node] = pos

        if ids:
            self._inject_indices(ids)
            self._bg_done.update(ids)

        self._advance_traffic_cursor()

    def _advance_traffic_cursor(self) -> None:
        times, _, _ = self._traffic
        cursor = self._traffic_cursor
        while cursor < len(times) and ((self._probe[cursor] and cursor in self._probe_done) or cursor in self._bg_done):
            cursor += 1

        self._traffic_cursor = cursor

    def _probe_mask(self, chunk: int, count: int) -> tuple:
        if not self.hybrid:
            return (True,) * count

        # Dedicated probe stream: the traffic tape itself is unchanged.
        rng = np.random.default_rng([int(self.seed), STREAM_PROBE, int(chunk)])
        return tuple(bool(x) for x in (rng.random(count) < self.cfg.probe_fraction))

    def _inject_background(self, start: int, end: int) -> None:
        self._inject_indices([i for i in range(start, end) if not self._probe[i]])

    def _inject_indices(self, ids: list) -> None:
        times, sources, destinations = self._traffic
        by_src: dict = {}
        for i in ids:
            by_src.setdefault(sources[i], []).append(i)

        for src, ids in by_src.items():
            birth = times[ids[0]]
            cohort = self.warmup_end <= birth < self.measure_end
            payload = self.payload_bits * len(ids)
            bits = self.data_bits * len(ids)
            volumes: dict = {}
            for i in ids:
                volumes[destinations[i]] = volumes.get(destinations[i], 0.0) + self.payload_bits

            chunk = FluidChunk(src, volumes, bits, payload, birth, self.cfg.ttl_hops, cohort)
            self.observer.on_fluid_generated(chunk)
            if not self.node_up[src]:
                self._drop_fluid(chunk, "src_down")
            else:
                self._forward_fluid(chunk, src)

    def _forward_fluid(self, chunk: FluidChunk, node: int) -> None:
        if self.t - chunk.birth > self.cfg.max_packet_age_s:
            self._drop_fluid(chunk, "max_age")
            return

        if chunk.ttl <= 0:
            self._drop_fluid(chunk, "ttl")
            return

        # Split the chunk by the next hop chosen locally for each destination.
        by_edge: dict = {}
        for dst, payload in chunk.volumes.items():
            if dst == node:
                self.observer.on_fluid_delivered(chunk, payload, self.t)
                continue

            edge = self.protocols[node].next_hop(dst)
            if edge is None:
                self._drop_fluid_part(chunk, payload, "no_route")
                continue

            by_edge.setdefault(edge, {})[dst] = payload

        chunk.ttl -= 1
        for edge, volumes in by_edge.items():
            payload = sum(volumes.values())
            bits = chunk.bits * payload / chunk.payload_bits if chunk.payload_bits else 0.0
            piece = FluidChunk(chunk.src, volumes, bits, payload, chunk.birth, chunk.ttl, chunk.cohort)
            piece.hops = chunk.hops
            self._enqueue(edge, piece)

    def _drop_fluid(self, chunk: FluidChunk, reason: str) -> None:
        self.observer.on_fluid_lost(chunk, chunk.payload_bits, reason, self.t)

    def _drop_fluid_part(self, chunk: FluidChunk, payload: float, reason: str) -> None:
        self.observer.on_fluid_lost(chunk, payload, reason, self.t)

    def _forward(self, pkt: DataPacket, node: int) -> None:
        if self.t - pkt.birth > self.cfg.max_packet_age_s:
            self._drop(pkt, "max_age")
            return

        if pkt.ttl <= 0:
            self._drop(pkt, "ttl")
            return

        # A revisit is a loop event; too many visits to one node drop the packet.
        visits = pkt.path.count(node)
        if visits > 1:
            self.observer.count("loop_revisits", 1, self.t)

        if visits > self.cfg.max_visits_per_node:
            self._drop(pkt, "loop")
            return

        e = self.protocols[node].next_hop(pkt.dst)
        if e is None:
            self._drop(pkt, "no_route")
            return

        pkt.ttl -= 1
        self._enqueue(e, pkt)

    def _enqueue(self, e: int, pkt) -> bool:
        tx = self.tx[e]
        pkt.enq_t = self.t

        # An idle transmitter with an empty buffer puts the packet straight on the air.
        if not tx.busy and not tx.queued_packets:
            if self._expired(pkt):
                self._drop(pkt, "max_age")
                return True

            self._transmit(e, tx, pkt)
            return True

        if not tx.offer(pkt, self.cfg.control_priority):
            if pkt.is_control:
                self.observer.on_control_drop(pkt, "buffer_overflow", self.t)
            else:
                self._drop(pkt, "buffer_overflow")

            return False

        if not tx.busy:
            self._start_tx(e)

        return True

    def _start_tx(self, e: int) -> None:
        tx = self.tx[e]
        while True:
            pkt = tx.pop()
            if pkt is None:
                return

            # A packet that aged in the queue is dropped once, before it takes the air.
            if self._expired(pkt):
                self._drop(pkt, "max_age")
                continue

            self._transmit(e, tx, pkt)
            return

    def _transmit(self, e: int, tx: LinkTransmitter, pkt) -> None:
        # Serialize at the true rate; a dead link the owner has not seen yet burns air time.
        up = self.truth.up[e]
        rate = self.truth.capacity[e] if up else (self.measured_c[e] or self.nominal_rate)
        duration = pkt.bits / rate
        pkt.start_ok = up
        pkt.tx_epoch = self.edge_epoch[e]
        if not pkt.is_control:
            pkt.queue_s += self.t - pkt.enq_t
            pkt.ser_s += duration

        # Background volume drains by the analytic queue step over the same air time.
        if getattr(pkt, "fluid", False):
            self._fluid_step(0.0, rate, float(pkt.bits), float(self.buffer_bits), duration)

        tx.busy = True
        tx.current = pkt
        tx.rate = rate
        tx.start_t = self.t
        tx.end_t = self.t + duration
        tx.token += 1
        self.queue.push(tx.end_t, Ev.TX_END, e, tx.token)

    def _on_tx_end(self, e, token, c) -> None:
        tx = self.tx[e]
        if token != tx.token:
            return

        pkt = tx.current
        tx.busy = False
        tx.current = None
        self.observer.on_transmitted(e, pkt, tx.start_t, self.t)

        # Propagation over the current true distance, then per-hop processing.
        prop = self.truth.distance[e] / SPEED_OF_LIGHT_M_S
        if not pkt.is_control:
            pkt.prop_s += prop
            pkt.proc_s += self.processing_s

        self.queue.push(self.t + prop + self.processing_s, Ev.ARRIVE, e, pkt)
        self._start_tx(e)

    def _on_arrive(self, e, pkt, c) -> None:
        v = self.graph.head[e]

        # The copy survives only if the ISL was up at the start and never broke since.
        if not pkt.start_ok:
            reason = "link_down"
        elif self.edge_epoch[e] != pkt.tx_epoch:
            reason = "link_break"
        elif not self.node_up[v]:
            reason = "node_down"
        else:
            reason = None

        if reason is not None:
            if pkt.is_control:
                self.observer.on_control_drop(pkt, reason, self.t)
            else:
                self._drop(pkt, reason)

            return

        if pkt.is_control:
            self._receive_control(v, e, pkt)
            return

        if getattr(pkt, "fluid", False):
            self._arrive_fluid(pkt, v)
            return

        pkt.hops += 1
        pkt.path.append(v)
        if v == pkt.dst:
            # The deadline is arrival at the destination, not the previous hop.
            if self._expired(pkt):
                self._drop(pkt, "max_age")
            else:
                self.observer.on_delivered(pkt, self.t)
        else:
            self._forward(pkt, v)

    def _receive_control(self, node: int, e: int, pkt: ControlPacket) -> None:
        self.observer.on_control_received(pkt, self.t)

        # HELLO is counted traffic. Failure detection is the delay model, not loss of HELLOs.
        if pkt.kind == "hello":
            return

        self.protocols[node].receive_control(pkt, e)

    def _on_snapshot(self, a, b, c) -> None:
        self.observer.snapshot(self)

    def _on_end(self, a, b, c) -> None:
        self.running = False

    def _expired(self, pkt) -> bool:
        return (not pkt.is_control) and self.t - pkt.birth > self.cfg.max_packet_age_s

    def _arrive_fluid(self, chunk: FluidChunk, node: int) -> None:
        chunk.hops += 1
        self._forward_fluid(chunk, node)

    def _drop(self, pkt, reason: str) -> None:
        if pkt.is_control:
            self.observer.on_control_drop(pkt, reason, self.t)
            return

        if getattr(pkt, "fluid", False):
            self._drop_fluid(pkt, reason)
            return

        self.observer.on_lost(pkt, reason, self.t)

    def _measure(self, e: int) -> None:
        if not self.local_up[e]:
            self.measured_w[e] = None
            return

        # An undetected dead ISL keeps its last measurement: the owner cannot know.
        if not self.truth.up[e]:
            return

        capacity = self.truth.capacity[e]
        backlog = self.tx[e].backlog_bits(self.t)
        w = link_weight(self.truth.distance[e], capacity, self.packet_bits_ref, backlog, self.processing_s)
        self.measured_c[e] = capacity
        self.measured_w[e] = None if math.isnan(w) else w

    def _refresh_true_weights(self) -> None:
        if self.protocol_cls.protocol_name != "oracle":
            return

        w = self.true_weights()
        self.true_w = [None if math.isnan(x) else x for x in w.tolist()]
        self.truth_weight_version += 1
