"""ISL id space, the one availability evaluation, the forecast G~(t) and the hidden truth G(t).

Directed edge ``2*l`` is ``u -> v`` of physical link ``l``, edge ``2*l + 1`` is ``v -> u``.
The tail of a directed edge owns it: only the tail measures and announces it.

``Forecast`` is computed from the shared catalog and is the same for every node; one
array per process is a read-only cache, not on-board compute or traffic.
``TrueNetwork`` holds real geometry, failures and interference. Only the simulator,
the Oracle and the metric observer may read it.
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass

import numpy as np

from orbilink.constellation import LINK_INTER, Constellation
from orbilink.orbit import EARTH_RADIUS_M
from orbilink.rf_channel import RadioModel
from orbilink.routing.weights import link_weight

CAUSE_GEOMETRY = "geometry"
CAUSE_ISL_FAILURE = "isl_failure"
CAUSE_SAT_FAILURE = "sat_failure"
CAUSE_INTERFERENCE = "interference"


class PotentialGraph:
    """Static space of potential directed ISLs; never contains a link outside the neighbour rule."""

    def __init__(self, n: int, pairs: list[tuple[int, int]], kinds: list[int] | None = None, physical: bool = True) -> None:
        self.n = n
        self.physical = physical
        self.num_links = len(pairs)
        self.num_edges = 2 * len(pairs)
        self.link_kind = list(kinds) if kinds is not None else [0] * len(pairs)

        # Two directed edges per physical link.
        self.tail: list[int] = []
        self.head: list[int] = []
        for u, v in pairs:
            self.tail.extend((u, v))
            self.head.extend((v, u))

        # Outgoing lists sorted by head id keep iteration order deterministic.
        self.out_edges: list[list[int]] = [[] for _ in range(n)]
        for e in range(self.num_edges):
            self.out_edges[self.tail[e]].append(e)

        for node in range(n):
            self.out_edges[node].sort(key=lambda e: self.head[e])

        self.edge_index = {(self.tail[e], self.head[e]): e for e in range(self.num_edges)}
        self.tail_arr = np.array(self.tail, dtype=np.int64)
        self.head_arr = np.array(self.head, dtype=np.int64)

    @classmethod
    def from_constellation(cls, constellation: Constellation) -> "PotentialGraph":
        pairs = [(link.u, link.v) for link in constellation.links]
        kinds = [link.kind for link in constellation.links]
        return cls(constellation.n, pairs, kinds, physical=True)

    @staticmethod
    def reverse(e: int) -> int:
        return e ^ 1

    @staticmethod
    def link_of(e: int) -> int:
        return e >> 1

    def edge(self, u: int, v: int) -> int:
        return self.edge_index[(u, v)]


@dataclass
class LinkSnapshot:
    """Per directed edge geometry and radio state at one instant."""

    distance: np.ndarray
    los_ok: np.ndarray
    range_ok: np.ndarray
    schedule_ok: np.ndarray
    doppler_ok: np.ndarray
    snr_clear: np.ndarray
    min_ray_distance: np.ndarray

    @property
    def geometric_ok(self) -> np.ndarray:
        return self.los_ok & self.range_ok & self.schedule_ok & self.doppler_ok


class OrbitalGeometry:
    """Geometry source driven by a propagator; static scenarios freeze it at t = 0."""

    def __init__(self, graph: PotentialGraph, constellation: Constellation, radio: RadioModel, propagator, dynamic: bool = True) -> None:
        self.graph = graph
        self.constellation = constellation
        self.radio = radio
        self.propagator = propagator
        self.dynamic = dynamic
        self.max_lat_rad = math.radians(constellation.spec.interplane_max_abs_lat_deg)
        self.inter_link = np.repeat(np.array(graph.link_kind) == LINK_INTER, 2)
        self._snap_cache: dict = {}
        self._forecast_cache: dict = {}

    def snapshot(self, t: float) -> LinkSnapshot:
        t_eval = t if self.dynamic else 0.0
        cached = self._snap_cache.get(t_eval)
        if cached is not None:
            return cached

        snap = self._snapshot_uncached(t_eval)
        if len(self._snap_cache) > 8000:
            self._snap_cache.clear()

        self._snap_cache[t_eval] = snap
        return snap

    def _snapshot_uncached(self, t_eval: float) -> LinkSnapshot:
        pos = self.propagator.positions(t_eval)
        tail, head = self.graph.tail_arr, self.graph.head_arr
        cfg = self.radio.cfg

        # Range and line of sight: closest point of the segment to the Earth centre.
        r_u, r_v = pos[tail], pos[head]
        seg = r_v - r_u
        distance = np.linalg.norm(seg, axis=1)
        s = np.clip(-np.einsum("ij,ij->i", r_u, seg) / np.maximum(distance**2, 1e-9), 0.0, 1.0)
        closest = np.linalg.norm(r_u + s[:, None] * seg, axis=1)
        los_ok = closest >= EARTH_RADIUS_M + cfg.los_margin_m
        range_ok = distance <= cfg.max_range_m

        # Agreed schedule: cross-plane terminals are off above the latitude limit.
        lat = np.abs(self.propagator.latitudes(t_eval))
        schedule_ok = ~self.inter_link | ((lat[tail] <= self.max_lat_rad) & (lat[head] <= self.max_lat_rad))

        # Optional Doppler limit along the line of sight.
        doppler_ok = np.ones_like(los_ok)
        if cfg.max_doppler_hz is not None:
            vel = self.propagator.velocities(t_eval)
            unit = seg / np.maximum(distance, 1e-9)[:, None]
            radial = np.einsum("ij,ij->i", vel[head] - vel[tail], unit)
            doppler_ok = np.abs(self.radio.doppler_hz(radial)) <= cfg.max_doppler_hz

        return LinkSnapshot(
            distance=distance,
            los_ok=los_ok,
            range_ok=range_ok,
            schedule_ok=schedule_ok,
            doppler_ok=doppler_ok,
            snr_clear=self.radio.snr(distance),
            min_ray_distance=closest,
        )


class FixtureGeometry:
    """Non-physical fixed graph for unit and integration fixtures; marked physical=False."""

    def __init__(self, graph: PotentialGraph, distance_m: list[float], radio: RadioModel) -> None:
        self.graph = graph
        self.radio = radio
        self.dynamic = False
        self.distance = np.repeat(np.asarray(distance_m, dtype=float), 2)

    def snapshot(self, t: float) -> LinkSnapshot:
        ones = np.ones(self.graph.num_edges, dtype=bool)
        return LinkSnapshot(
            distance=self.distance.copy(),
            los_ok=ones,
            range_ok=ones.copy(),
            schedule_ok=ones.copy(),
            doppler_ok=ones.copy(),
            snr_clear=self.radio.snr(self.distance),
            min_ray_distance=np.full(self.graph.num_edges, np.inf),
        )


class Forecast:
    """Predicted availability a~ and weight w~ per directed edge, piecewise constant per orbit step."""

    def __init__(self, graph: PotentialGraph, geometry, radio: RadioModel, orbit_step_s: float, packet_bits: float, processing_s: float) -> None:
        self.graph = graph
        self.geometry = geometry
        self.radio = radio
        self.orbit_step_s = orbit_step_s
        self.packet_bits = packet_bits
        self.processing_s = processing_s
        self.step = -1
        self.version = 0
        self.changed: list[int] = []
        self.compute_time_s = 0.0
        self.available: list[bool] = []
        self.weights: list = []
        self.distances: list[float] = []
        self.capacities: list[float] = []
        self.interval_ids = [0] * graph.num_edges
        self._avail_arr = None

    def advance(self, t: float) -> bool:
        step = int(math.floor(t / self.orbit_step_s + 1e-9)) if self.geometry.dynamic else 0
        if step == self.step:
            return False

        started = time.perf_counter()
        cached = self._cached_forecast(step)
        if cached is None:
            snap = self.geometry.snapshot(step * self.orbit_step_s)

            # Nominal radio and zero queue: a~ and w~ for every potential edge.
            capacity = self.radio.capacity(snap.snr_clear)
            avail = snap.geometric_ok & self.radio.snr_ok(snap.snr_clear) & (capacity > 0.0)
            weight = link_weight(snap.distance, capacity, self.packet_bits, 0.0, self.processing_s)
            distances = snap.distance
            capacities = capacity
        else:
            avail, weight, distances, capacities = cached

        # A flip of a~ opens a new prediction interval for that edge.
        if self._avail_arr is None:
            self.changed = []
        else:
            self.changed = np.flatnonzero(avail != self._avail_arr).tolist()
            for e in self.changed:
                self.interval_ids[e] += 1

        self._avail_arr = avail
        self.available = avail.tolist()
        self.weights = [None if math.isnan(w) else w for w in weight.tolist()]
        self.distances = distances.tolist() if hasattr(distances, "tolist") else list(distances)
        self.capacities = capacities.tolist() if hasattr(capacities, "tolist") else list(capacities)
        self.step = step
        self.version += 1
        self.compute_time_s = time.perf_counter() - started
        self._store_forecast(step, avail, weight, distances, capacities)
        return True

    def _cached_forecast(self, step: int):
        cache = getattr(self.geometry, "_forecast_cache", None)
        if cache is None:
            return None

        return cache.get((step, self.packet_bits, self.processing_s))

    def _store_forecast(self, step: int, avail, weight, distances, capacities) -> None:
        cache = getattr(self.geometry, "_forecast_cache", None)
        if cache is None:
            return

        cache[(step, self.packet_bits, self.processing_s)] = (avail, weight, distances, capacities)

    def avail(self, e: int) -> bool:
        return self.available[e]

    def weight(self, e: int):
        return self.weights[e]

    def distance(self, e: int) -> float:
        return self.distances[e]

    def interval_id(self, e: int) -> int:
        return self.interval_ids[e]


class TrueNetwork:
    """Hidden ground truth: real geometry, radio with interference, ISL and satellite failures."""

    def __init__(self, graph: PotentialGraph, geometry, radio: RadioModel, orbit_step_s: float) -> None:
        self.graph = graph
        self.geometry = geometry
        self.radio = radio
        self.orbit_step_s = orbit_step_s
        self.version = 0
        self.step = -1
        num_edges = graph.num_edges

        self.link_failed = np.zeros(graph.num_links, dtype=np.int32)
        self.node_failed = np.zeros(graph.n, dtype=bool)
        self.background_interference = np.zeros(num_edges)
        self.episode_interference = np.zeros(num_edges)
        self._snap: LinkSnapshot | None = None
        self._clear_ok = np.zeros(num_edges, dtype=bool)
        self._up = np.zeros(num_edges, dtype=bool)

        self.up: list[bool] = [False] * num_edges
        self.distance: list[float] = [0.0] * num_edges
        self.capacity: list[float] = [0.0] * num_edges
        self.snr: list[float] = [0.0] * num_edges

    def update_geometry(self, t: float) -> list[tuple[int, bool, str]]:
        step = int(math.floor(t / self.orbit_step_s + 1e-9)) if self.geometry.dynamic else 0
        if step == self.step:
            return []

        self.step = step
        self._snap = self.geometry.snapshot(step * self.orbit_step_s)
        return self._recompute(geometry_step=True)

    def set_link_failure(self, link: int, failed: bool) -> list[tuple[int, bool, str]]:
        self.link_failed[link] += 1 if failed else -1
        return self._recompute(cause=CAUSE_ISL_FAILURE)

    def set_node_failure(self, node: int, failed: bool) -> list[tuple[int, bool, str]]:
        self.node_failed[node] = failed
        return self._recompute(cause=CAUSE_SAT_FAILURE)

    def set_background_interference(self, ratio: float) -> list[tuple[int, bool, str]]:
        self.background_interference[:] = ratio
        return self._recompute(cause=CAUSE_INTERFERENCE)

    def add_interference(self, edge: int, ratio: float) -> list[tuple[int, bool, str]]:
        self.episode_interference[edge] = max(0.0, self.episode_interference[edge] + ratio)
        return self._recompute(cause=CAUSE_INTERFERENCE)

    def snapshot_arrays(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return self._up.copy(), np.asarray(self.distance), np.asarray(self.capacity)

    def _recompute(self, cause: str = CAUSE_GEOMETRY, geometry_step: bool = False) -> list[tuple[int, bool, str]]:
        snap = self._snap
        graph = self.graph

        # Actual SINR and rate on every directed edge.
        interference = self.background_interference + self.episode_interference
        snr = self.radio.snr(snap.distance, interference)
        capacity = self.radio.capacity(snr)
        clear_ok = snap.geometric_ok & self.radio.snr_ok(snap.snr_clear)

        # A link is up only if geometry, SINR, the link and both satellites are healthy.
        link_ok = np.repeat(self.link_failed == 0, 2)
        nodes_ok = ~self.node_failed[graph.tail_arr] & ~self.node_failed[graph.head_arr]
        up = snap.geometric_ok & self.radio.snr_ok(snr) & (capacity > 0.0) & link_ok & nodes_ok

        # Label each flip by what changed: clear-sky geometry is the planned part.
        changes = []
        for e in np.flatnonzero(up != self._up).tolist():
            if geometry_step and clear_ok[e] != self._clear_ok[e]:
                label = CAUSE_GEOMETRY
            elif geometry_step:
                label = CAUSE_INTERFERENCE
            else:
                label = cause

            changes.append((e, bool(up[e]), label))

        self._clear_ok = clear_ok
        self._up = up
        self.up = up.tolist()
        self.distance = snap.distance.tolist()
        self.capacity = capacity.tolist()
        self.snr = snr.tolist()
        if changes or geometry_step:
            self.version += 1

        return changes


def graph_statistics(n: int, up: list[bool], graph: PotentialGraph, max_sources: int | None = None) -> dict:
    """Connectivity, degree and path statistics of a directed snapshot."""
    adjacency = [[] for _ in range(n)]
    undirected = [[] for _ in range(n)]
    for e in range(graph.num_edges):
        if up[e]:
            adjacency[graph.tail[e]].append(graph.head[e])

    # A physical link counts when both directions are up.
    degree = [0] * n
    physical_links = 0
    for link in range(graph.num_links):
        if up[2 * link] and up[2 * link + 1]:
            u, v = graph.tail[2 * link], graph.head[2 * link]
            degree[u] += 1
            degree[v] += 1
            physical_links += 1

        if up[2 * link] or up[2 * link + 1]:
            u, v = graph.tail[2 * link], graph.head[2 * link]
            undirected[u].append(v)
            undirected[v].append(u)

    weak = _components(n, undirected)
    strong = _strong_components(n, adjacency)
    largest_strong = max(strong, key=len) if strong else []
    largest_weak = max(weak, key=len) if weak else []

    # Directed hop distances from (sampled) sources inside the largest strong component.
    sources = sorted(largest_strong)
    sampled = max_sources is not None and len(sources) > max_sources
    if sampled:
        step = len(sources) / max_sources
        sources = [sources[int(i * step)] for i in range(max_sources)]

    member = set(largest_strong)
    reach_pairs = 0
    diameter = 0
    hop_sum = 0
    hop_count = 0
    for s in sources:
        dist = _bfs(n, adjacency, s)
        for v, d in enumerate(dist):
            if v != s and d >= 0 and v in member:
                diameter = max(diameter, d)
                hop_sum += d
                hop_count += 1

    # Reachable ordered pairs over the whole graph (sampled sources when large).
    all_sources = list(range(n))
    if max_sources is not None and n > max_sources:
        step = n / max_sources
        all_sources = [int(i * step) for i in range(max_sources)]

    for s in all_sources:
        dist = _bfs(n, adjacency, s)
        reach_pairs += sum(1 for v, d in enumerate(dist) if v != s and d >= 0)

    pair_denominator = len(all_sources) * (n - 1)
    return {
        "degree_mean": float(np.mean(degree)) if n else 0.0,
        "degree_min": int(min(degree)) if n else 0,
        "degree_max": int(max(degree)) if n else 0,
        "degree_hist": {str(k): int(degree.count(k)) for k in range(5)},
        "physical_links_up": physical_links,
        "directed_edges_up": int(sum(up)),
        "weak_components": len(weak),
        "strong_components": len(strong),
        "largest_weak_fraction": len(largest_weak) / n if n else 0.0,
        "largest_strong_fraction": len(largest_strong) / n if n else 0.0,
        "isolated_fraction": sum(1 for d in degree if d == 0) / n if n else 0.0,
        "reachable_pair_fraction": reach_pairs / pair_denominator if pair_denominator else 0.0,
        "fully_connected": len(strong) == 1,
        "diameter_hops_largest_scc": diameter,
        "mean_hops_largest_scc": hop_sum / hop_count if hop_count else None,
        "path_stats_sampled": sampled,
        "path_definition": "directed hop count inside the largest strongly connected component",
    }


def _bfs(n: int, adjacency: list, source: int) -> list[int]:
    dist = [-1] * n
    dist[source] = 0
    queue = deque([source])
    while queue:
        u = queue.popleft()
        for v in adjacency[u]:
            if dist[v] < 0:
                dist[v] = dist[u] + 1
                queue.append(v)

    return dist


def _components(n: int, undirected: list) -> list[list[int]]:
    seen = [False] * n
    out = []
    for start in range(n):
        if seen[start]:
            continue

        seen[start] = True
        comp = [start]
        queue = deque([start])
        while queue:
            u = queue.popleft()
            for v in undirected[u]:
                if not seen[v]:
                    seen[v] = True
                    comp.append(v)
                    queue.append(v)

        out.append(comp)

    return out


def _strong_components(n: int, adjacency: list) -> list[list[int]]:
    # Kosaraju with explicit stacks: finish order, then the reversed graph.
    order = []
    seen = [False] * n
    for start in range(n):
        if seen[start]:
            continue

        seen[start] = True
        stack = [(start, iter(adjacency[start]))]
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                stack.pop()
                order.append(node)
            elif not seen[nxt]:
                seen[nxt] = True
                stack.append((nxt, iter(adjacency[nxt])))

    reverse = [[] for _ in range(n)]
    for u in range(n):
        for v in adjacency[u]:
            reverse[v].append(u)

    comp_of = [-1] * n
    out = []
    for start in reversed(order):
        if comp_of[start] >= 0:
            continue

        comp_of[start] = len(out)
        comp = [start]
        stack = [start]
        while stack:
            u = stack.pop()
            for v in reverse[u]:
                if comp_of[v] < 0:
                    comp_of[v] = len(out)
                    comp.append(v)
                    stack.append(v)

        out.append(comp)

    return out
