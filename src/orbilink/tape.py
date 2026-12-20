"""Event tape: everything exogenous to the routing method, built once per (scenario, seed).

The tape holds payload generation, ISL and satellite failures with recoveries,
interference episodes and the true-vs-catalog orbit error. Every method of a scenario
and seed reads the same tape; queues, control traffic and routes are never on it.

Separate RNG streams (seed, stream): traffic 1, orbit error 2, interference 3,
failures 4, protocol 5, metric snapshots 18. A stream depends on the seed only, so the same failure times
are reused across load levels with equal failure rates (common random numbers).
A phase window uses the same streams with a fragment index; fragment 0 keeps the original draws.

Traffic is a deterministic stream, not a stored list: chunk k covers
[k * chunk_s, (k + 1) * chunk_s) and draws from its own generator (seed, 1, k), so a run
of any length holds one chunk in memory and every method sees identical packets.

Load: rho = lambda_node * N * L * E[h_ref] / sum(C_ref), with C_ref and h_ref from the
forecast graph at t = 0. A scenario either sets rho or fixes lambda_node directly; the
tape records the resulting rho in both cases. Bursts keep the mean rate: during the on
fraction 1/b of each burst period the rate is b * lambda, outside it is zero; bursts are
network-wide. Failures: hazard per candidate physical link (or satellite) per orbital
period, exponential durations with the given mean fraction of the period; overlapping
intervals of the same element are merged into one.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from orbilink.config import ScenarioConfig
from orbilink.provenance import to_jsonable

STREAM_TRAFFIC = 1
STREAM_ORBIT = 2
STREAM_INTERFERENCE = 3
STREAM_FAILURES = 4
STREAM_PROTOCOL = 5
STREAM_SNAPSHOT = 18
TRAFFIC_CHUNK_S = 10.0


@dataclass
class EventTape:
    scenario_id: str
    seed: int
    traffic: "TrafficStream"
    isl_failures: np.ndarray
    sat_failures: np.ndarray
    interference: np.ndarray
    arg_lat_offset: np.ndarray
    meta: dict = field(default_factory=dict)
    _hash: str | None = None

    @property
    def tape_hash(self) -> str:
        if self._hash is None:
            digest = hashlib.sha256()
            for arr in (*self.traffic.chunk(0), self.isl_failures, self.sat_failures, self.interference, self.arg_lat_offset):
                digest.update(np.ascontiguousarray(arr).tobytes())

            digest.update(json.dumps(to_jsonable({**self.meta, "traffic": self.traffic.definition()}), sort_keys=True).encode())
            self._hash = digest.hexdigest()[:16]

        return self._hash

    def summary(self) -> dict:
        return {
            "tape_hash": self.tape_hash,
            "scenario_id": self.scenario_id,
            "seed": self.seed,
            "traffic": self.traffic.definition(),
            "expected_packets": self.traffic.expected_packets(),
            "isl_failure_intervals": int(len(self.isl_failures)),
            "sat_failure_intervals": int(len(self.sat_failures)),
            "interference_episodes": int(len(self.interference)),
            **self.meta,
        }

    def save(self, directory: Path) -> Path:
        # Failures, interference and orbit offsets as arrays; traffic by its definition.
        directory.mkdir(parents=True, exist_ok=True)
        base = directory / self.tape_hash
        if not base.with_suffix(".npz").exists():
            np.savez_compressed(
                base.with_suffix(".npz"),
                isl_failures=self.isl_failures,
                sat_failures=self.sat_failures,
                interference=self.interference,
                arg_lat_offset=self.arg_lat_offset,
            )

        with open(base.with_suffix(".json"), "w", encoding="utf-8") as fh:
            json.dump(to_jsonable(self.summary()), fh, indent=2)

        return base


class TrafficStream:
    """Payload arrivals (time, source, destination) in deterministic chunks."""

    def __init__(self, seed: int, n: int, lam_node: float, gen_end_s: float, burst_multiplier: float, burst_period_s: float,
                 profile: str, hotspot_fraction: float, hotspot_count: int, chunk_s: float = TRAFFIC_CHUNK_S,
                 fragment: int = 0) -> None:
        self.seed = seed
        self.n = n
        self.lam_node = lam_node
        self.gen_end_s = gen_end_s
        self.burst_multiplier = burst_multiplier
        self.burst_period_s = burst_period_s
        self.profile = profile
        self.hotspot_fraction = hotspot_fraction
        self.chunk_s = chunk_s
        self.fragment = int(fragment)
        self.num_chunks = int(math.ceil(gen_end_s / chunk_s)) if gen_end_s > 0 else 0
        hot_key = 1_000_000 if self.fragment == 0 else 1_000_000 + self.fragment * 10_000_000
        hot_rng = np.random.default_rng([int(seed), STREAM_TRAFFIC, hot_key])
        self.hotspots = np.sort(hot_rng.choice(n, size=min(hotspot_count, n), replace=False)) if profile == "hotspot" else np.zeros(0, dtype=int)

    def chunk(self, k: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        a = k * self.chunk_s
        b = min((k + 1) * self.chunk_s, self.gen_end_s)
        if self.lam_node <= 0.0 or k >= self.num_chunks or b <= a:
            return np.zeros(0), np.zeros(0, dtype=np.int32), np.zeros(0, dtype=np.int32)

        # Network-wide count on the "on" clock, uniform times there, mapped back to real time.
        chunk_key = int(k) if self.fragment == 0 else self.fragment * 10_000_000 + int(k)
        rng = np.random.default_rng([int(self.seed), STREAM_TRAFFIC, chunk_key])
        mult = self.burst_multiplier
        on_a, on_b = self._on_clock(a), self._on_clock(b)
        count = rng.poisson(self.lam_node * self.n * mult * (on_b - on_a))
        on_times = np.sort(rng.uniform(on_a, on_b, count))
        on_len = self.burst_period_s / mult
        cycles = np.floor(on_times / on_len)
        times = cycles * self.burst_period_s + (on_times - cycles * on_len)

        # Sources uniform (superposed per-node Poisson); destinations uniform or hotspot.
        src = rng.integers(0, self.n, count).astype(np.int32)
        dst = rng.integers(0, self.n - 1, count).astype(np.int32)
        dst = dst + (dst >= src)
        if self.profile == "hotspot" and count:
            pick = self.hotspots[rng.integers(0, self.hotspots.size, count)]
            to_hot = (rng.random(count) < self.hotspot_fraction) & (pick != src)
            dst = np.where(to_hot, pick, dst).astype(np.int32)

        return times, src, dst

    def expected_packets(self) -> float:
        return self.lam_node * self.n * self.gen_end_s

    def definition(self) -> dict:
        return {
            "seed": self.seed,
            "n": self.n,
            "lambda_node_pkt_s": self.lam_node,
            "gen_end_s": self.gen_end_s,
            "burst_multiplier": self.burst_multiplier,
            "burst_period_s": self.burst_period_s,
            "profile": self.profile,
            "hotspot_fraction": self.hotspot_fraction,
            "hotspots": self.hotspots.tolist(),
            "chunk_s": self.chunk_s,
            "fragment": self.fragment,
        }

    def _on_clock(self, t: float) -> float:
        # Elapsed "on" time up to t: full cycles plus the on part of the current one.
        period = self.burst_period_s
        on_len = period / self.burst_multiplier
        cycles = math.floor(t / period)
        return cycles * on_len + min(t - cycles * period, on_len)


def build_tape(scenario: ScenarioConfig, seed: int, *, n: int, num_links: int, period_s: float, warmup_s: float, gen_end_s: float,
               t_end_s: float, packet_bits: int, reference: dict, active_links_at=None) -> EventTape:
    # Per-node Poisson intensity: given directly, or from the normalised offered load.
    rho_scale = reference["sum_capacity_bps"] / (n * packet_bits * reference["mean_hops"])
    lam_node = scenario.lambda_node_pkt_s if scenario.lambda_node_pkt_s is not None else scenario.rho * rho_scale
    fragment = int(getattr(scenario, "window_index", 0) or 0)
    traffic = TrafficStream(seed, n, lam_node, gen_end_s, scenario.burst_multiplier, scenario.burst_period_s,
                            scenario.traffic_profile, scenario.hotspot_fraction, scenario.hotspot_count, fragment=fragment)

    # Unplanned failures from hazards, plus explicitly scheduled ones.
    failures_rng = rng_stream(seed, STREAM_FAILURES) if fragment == 0 else np.random.default_rng([int(seed), STREAM_FAILURES, fragment])
    isl = _poisson_intervals(failures_rng, num_links, scenario.isl_failure_rate_per_orbit / period_s,
                             scenario.isl_failure_duration_frac * period_s, t_end_s)
    sat = _poisson_intervals(failures_rng, n, scenario.sat_failure_rate_per_orbit / period_s,
                             scenario.sat_failure_duration_frac * period_s, t_end_s)
    window = (warmup_s, gen_end_s - warmup_s)
    isl = _merge(np.vstack([isl, _scheduled(scenario.scheduled_isl_failures, failures_rng, num_links, active_links_at, "isl", window)]))
    sat = _merge(np.vstack([sat, _scheduled(scenario.scheduled_sat_failures, failures_rng, n, None, "sat", window)]))

    # If a failure scenario produced no ISL event inside the measurement window, use the backup.
    if scenario.isl_failure_rate_per_orbit > 0.0 and not scenario.scheduled_isl_failures:
        measure_end = gen_end_s
        overlaps = any(start < measure_end and end > warmup_s for start, end, _link in isl)
        if not overlaps:
            duration = min(scenario.isl_failure_duration_frac * period_s, max(1.0, 0.3 * (measure_end - warmup_s)))
            backup = ({"start_frac": 0.3, "duration_s": duration, "pick": "active"},)
            isl = _merge(np.vstack([isl, _scheduled(backup, failures_rng, num_links, active_links_at, "isl", window)]))

    # Interference episodes on directed edges; ratios add when they overlap.
    interference_rng = rng_stream(seed, STREAM_INTERFERENCE)
    episodes = _poisson_intervals(interference_rng, 2 * num_links, scenario.interference_rate_per_orbit / period_s,
                                  scenario.interference_duration_frac * period_s, t_end_s)
    interference = np.column_stack([episodes, np.full(len(episodes), scenario.interference_ratio)]) if len(episodes) else np.zeros((0, 4))

    # True orbits differ from the catalog only in the sensitivity profile.
    orbit_rng = rng_stream(seed, STREAM_ORBIT)
    offset = orbit_rng.normal(0.0, scenario.orbit_error_rad, n) if scenario.orbit_error_rad > 0 else np.zeros(n)

    meta = {
        "lambda_node_pkt_s": lam_node,
        "offered_load_bps": lam_node * n * packet_bits,
        "rho": lam_node / rho_scale,
        "reference_sum_capacity_bps": reference["sum_capacity_bps"],
        "reference_mean_hops": reference["mean_hops"],
        "packet_bits": packet_bits,
        "gen_end_s": gen_end_s,
        "t_end_s": t_end_s,
    }
    return EventTape(scenario.id, seed, traffic, isl, sat, interference, offset, meta)


def rng_stream(seed: int, stream: int) -> np.random.Generator:
    return np.random.default_rng([int(seed), int(stream)])


def _poisson_intervals(rng, count: int, rate_per_s: float, mean_duration_s: float, t_end_s: float) -> np.ndarray:
    if rate_per_s <= 0.0 or count == 0:
        return np.zeros((0, 3))

    # Event counts per element, uniform start times, exponential durations.
    k = rng.poisson(rate_per_s * t_end_s, count)
    element = np.repeat(np.arange(count), k).astype(float)
    start = rng.uniform(0.0, t_end_s, element.size)
    duration = rng.exponential(mean_duration_s, element.size)
    return np.column_stack([start, start + duration, element])


def _scheduled(specs: tuple, rng, count: int, active_links_at, kind: str, window: tuple) -> np.ndarray:
    rows = []
    for spec in specs:
        start = float(spec["start_s"]) if "start_s" in spec else window[0] + float(spec["start_frac"]) * window[1]
        duration = float(spec["duration_s"])
        pick = str(spec.get("pick", "random"))

        # Explicit id, an element active at the start time, or a random element.
        if ":" in pick:
            element = int(pick.split(":", 1)[1])
        elif pick == "active" and kind == "isl" and active_links_at is not None:
            active = np.flatnonzero(active_links_at(start))
            element = int(active[rng.integers(0, active.size)])
        else:
            element = int(rng.integers(0, count))

        rows.append((start, start + duration, element))

    return np.array(rows, dtype=float).reshape(-1, 3)


def _merge(intervals: np.ndarray) -> np.ndarray:
    if len(intervals) == 0:
        return np.zeros((0, 3))

    # Union of overlapping intervals per element, sorted by (element, start).
    intervals = intervals[np.lexsort((intervals[:, 0], intervals[:, 2]))]
    merged = []
    for start, end, element in intervals:
        if merged and merged[-1][2] == element and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end, element])

    out = np.array(merged, dtype=float)
    return out[np.argsort(out[:, 0], kind="stable")]
