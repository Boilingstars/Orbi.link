"""Campaigns, single runs, constellation validation and result tables.

A campaign expands ``configs/experiments/<name>.yaml`` into runs (scenario x method x
seed), writes a manifest with a resource estimate, executes the runs (optionally in
parallel worker processes) and rebuilds the series tables. Every run is identified
by the hash of the sources, its configs, scenario, method parameters, seed and
profile; ``--resume`` skips runs whose status is ``ok`` under that id.

Layout under ``--out`` (default ``results``):

    campaign_manifest.json
    tapes/<tape_hash>.json
    validation/<profile>/{constellations.csv, topology_timeseries.csv, report.md}
    <experiment>/<profile>/
        manifest.json  runs.csv  aggregate.csv  control_breakdown.csv
        events.csv  metrics_timeseries.csv  summary.md
        runs/<run_id>/{metrics.json, status.json, control.csv, events.csv, timeseries.csv}
        logs/<run_id>.log
    exp6/<profile>/{hyperparameter_candidates.csv, feasible_candidates.csv,
                    selection_report.md, frozen_protocols.yaml}
"""

from __future__ import annotations

import copy
import csv
import itertools
import json
import math
import os
import threading
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

from orbilink.analytical import load_analytical, resolve_method, runtime_stats
from orbilink.config import (
    ConfigError,
    MethodConfig,
    ProfileTiming,
    ProtocolSet,
    ScenarioConfig,
    SimConfig,
    config_dir,
    load_constellations,
    load_experiment,
    load_protocols,
    load_radio,
    load_sim,
)
from orbilink.constellation import Constellation
from orbilink.control.wire_format import data_packet_bits
from orbilink.metrics import PRIMARY_METRICS, MetricObserver, aggregate, stretch_violation_fraction
from orbilink.orbit import EARTH_RADIUS_M
from orbilink.provenance import environment, read_json, source_hash, stable_hash, to_jsonable, write_json
from orbilink.rf_channel import RadioModel
from orbilink.routing.weights import link_weight
from orbilink.simulator import Simulator
from orbilink.tape import EventTape, build_tape
from orbilink.topology import Forecast, OrbitalGeometry, PotentialGraph, TrueNetwork, graph_statistics

ID_COLUMNS = (
    "experiment", "profile", "phase", "run_id", "status", "scenario", "series", "level", "n", "method", "protocol",
    "method_status", "tuned", "protocol_config_id", "seed", "tape_hash", "radio", "dynamic", "rho", "burst_multiplier",
    "traffic_profile", "interference_ratio", "background_interference_ratio", "interference_rate_per_orbit",
    "isl_failure_rate_per_orbit", "sat_failure_rate_per_orbit", "orbit_error_rad", "buffer_bytes",
    "lambda_node_pkt_s", "tape_offered_load_bps", "isl_failure_intervals", "sat_failure_intervals",
    "interference_episodes", "warmup_s", "measure_s", "drain_s", "orbital_period_s", "error",
)

# Rough cost model of this implementation from smoke runs on a 4-core machine (see README);
# check it on new hardware with tests/perf before trusting full-campaign estimates.
COST_PER_PACKET_HOP_S = 4.0e-5
COST_PER_NODE_SECOND_S = 2.5e-4
COST_PER_SNAPSHOT_NODE_S = 2.0e-3
BYTES_PER_PACKET = 120
BYTES_PER_NODE = 60_000
BYTES_PER_FLOW = 150
MIN_SEPARATION_M = 1.0


def run_campaign(*, name: str, profile: str, out_root: Path, configs: Path | None = None, protocols_path: str | None = None,
                 seeds=None, sizes=None, methods=None, scenarios=None, resume: bool = False, dry_run: bool = False,
                 jobs: int = 1, reuse_from=None) -> dict:
    campaign = Campaign(name, profile, Path(out_root), configs, protocols_path, seeds, sizes, methods, scenarios, resume, jobs,
                        dry_run=dry_run, reuse_from=reuse_from)
    if dry_run:
        return campaign.dry_run()

    return campaign.run()


EXP3_PRIORITY = ("U0.3_N48", "BU0.3_N96", "BU0.3_N128", "RF3_N128", "H0.7_N128")
EXP3_REUSE_METHODS = ("B5", "B6")
EXP3_NEW_METHODS = ("B3", "B4", "O3")


EXP0_TOLERANCE = {
    "pdr": ("pp", 0.5),
    "delay_mean_ms": ("rel", 0.05),
    "delay_p95_ms": ("rel", 0.10),
    "stretch_mean": ("rel", 0.02),
    "stretch_violation_eps0.1": ("pp", 0.5),
    "control_traffic_bps": ("rel", 0.05),
    "updates_initiated": ("rel", 0.05),
}


def _write_exp0_pairs(out_root: Path, profile: str) -> None:
    packet_path = out_root / "exp0" / profile / "runs.csv"
    hybrid_path = out_root / "exp0" / f"{profile}_hybrid" / "runs.csv"
    packet_rows = {(r.get("scenario"), r.get("method")): r for r in read_csv(packet_path)} if packet_path.exists() else {}
    hybrid_rows = read_csv(hybrid_path) if hybrid_path.exists() else []
    rows = []
    for row in hybrid_rows:
        ref = packet_rows.get((row.get("scenario"), row.get("method")), {})
        for metric, (kind, limit) in EXP0_TOLERANCE.items():
            packet_v = _as_float(ref.get(metric))
            hybrid_v = _as_float(row.get(metric))
            sample = row.get("delivered") or row.get("generated")
            status, delta, reason = _pair_status(packet_v, hybrid_v, kind, limit, sample)
            rows.append({
                "scenario": row.get("scenario"),
                "method": row.get("method"),
                "metric": metric,
                "packet": packet_v,
                "hybrid": hybrid_v,
                "delta": delta,
                "tolerance": limit,
                "sample": sample,
                "status": status,
                "reason": reason,
            })

    write_csv(out_root / "exp0" / profile / "paired_comparison.csv", rows)


def _as_float(value):
    if value in (None, "", "NA", "null"):
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _pair_status(packet_v, hybrid_v, kind: str, limit: float, sample) -> tuple[str, float | None, str]:
    if packet_v is None or hybrid_v is None:
        return "inconclusive", None, "missing metric; absence is not treated as zero error"

    if sample in (None, "", "0", 0, 0.0):
        return "inconclusive", None, "not enough observations to claim equivalence"

    if packet_v == 0.0:
        delta = abs(hybrid_v - packet_v)
        ok = delta <= (limit / 100.0 if kind == "pp" else limit)
        return ("pass" if ok else "fail"), delta, "zero reference; absolute difference"

    if kind == "pp":
        delta = abs(hybrid_v - packet_v) * (100.0 if abs(packet_v) <= 1.0 and abs(hybrid_v) <= 1.0 else 1.0)
    else:
        delta = abs(hybrid_v - packet_v) / abs(packet_v)

    return ("pass" if delta <= limit else "fail"), delta, "paired screening on one seed"


class Context:
    """All configuration a run needs, loadable again inside a worker process."""

    def __init__(self, configs: Path, protocols_path: Path) -> None:
        self.configs = Path(configs)
        self.protocols_path = Path(protocols_path)
        self.sim: SimConfig = load_sim(self.configs / "sim.yaml")
        self.radios = {"rf": load_radio(self.configs / "radio_rf.yaml"), "nominal": load_radio(self.configs / "radio_nominal.yaml")}
        self.constellations = load_constellations(self.configs / "constellations.yaml")
        self.protocols: ProtocolSet = load_protocols(self.protocols_path)
        self._worlds: dict = {}

    def paths(self) -> dict:
        return {
            "configs": str(self.configs),
            "protocols": str(self.protocols_path),
        }

    def config_hash(self, scenario: ScenarioConfig) -> str:
        return stable_hash({
            "sim": self.sim,
            "radio": self.radios[scenario.radio],
            "constellation": self.constellations[scenario.n],
            "flooding": self.protocols.flooding,
        })

    def world(self, scenario: ScenarioConfig) -> "World":
        key = (scenario.n, scenario.radio, scenario.dynamic)
        if key not in self._worlds:
            if scenario.n not in self.constellations:
                raise ConfigError(f"no constellation layout for N={scenario.n}")

            constellation = Constellation(self.constellations[scenario.n])
            radio = RadioModel(self.radios[scenario.radio])
            self._worlds[key] = World.orbital(constellation, radio, scenario.dynamic)

        return self._worlds[key]


@dataclass
class World:
    """Candidate graph and the catalog geometry of one constellation and radio profile."""

    graph: PotentialGraph
    radio: RadioModel
    catalog: object
    period_s: float
    constellation: Constellation | None = None
    _reference: dict = field(default_factory=dict)

    @classmethod
    def orbital(cls, constellation: Constellation, radio: RadioModel, dynamic: bool) -> "World":
        graph = PotentialGraph.from_constellation(constellation)
        catalog = OrbitalGeometry(graph, constellation, radio, constellation.propagator(), dynamic)
        return cls(graph, radio, catalog, constellation.period_s, constellation)

    def true_geometry(self, arg_lat_offset: np.ndarray):
        if self.constellation is None or not np.any(arg_lat_offset):
            return self.catalog

        return OrbitalGeometry(self.graph, self.constellation, self.radio, self.constellation.propagator(arg_lat_offset), self.catalog.dynamic)

    def reference(self, packet_bits: int, processing_s: float, phase_s: float = 0.0) -> dict:
        key = (packet_bits, processing_s, phase_s)
        if key not in self._reference:
            # Nominal capacity and mean hop count of the forecast graph at the window epoch.
            forecast = Forecast(self.graph, self.catalog, self.radio, 1.0, packet_bits, processing_s)
            forecast.advance(phase_s)
            stats = graph_statistics(self.graph.n, forecast.available, self.graph, max_sources=64)
            self._reference[key] = {
                "sum_capacity_bps": float(sum(c for c, a in zip(forecast.capacities, forecast.available) if a)),
                "mean_hops": float(stats["mean_hops_largest_scc"] or 1.0),
            }

        return self._reference[key]

    def active_links_at(self, t: float) -> np.ndarray:
        snap = self.catalog.snapshot(t)
        ok = snap.geometric_ok & self.radio.snr_ok(snap.snr_clear)
        return ok[0::2] & ok[1::2]


@dataclass(frozen=True)
class RunSpec:
    experiment: str
    profile: str
    scenario: ScenarioConfig
    method: MethodConfig
    seed: int
    timing: ProfileTiming
    phase: str = "main"

    def identity(self, ctx: Context, source: str) -> dict:
        return {
            "source": source,
            "config": ctx.config_hash(self.scenario),
            "experiment": self.experiment,
            "profile": self.profile,
            "phase": self.phase,
            "scenario": self.scenario,
            "protocol": self.method.protocol,
            "params": self.method.params,
            "seed": self.seed,
            "timing": self.timing,
        }

    def run_id(self, ctx: Context, source: str) -> str:
        return f"{self.scenario.id}__{self.method.method_id.replace('#', '-')}__s{self.seed}__{stable_hash(self.identity(ctx, source))[:10]}"


def run_single(ctx: Context, spec: RunSpec, *, keep_trace: int = 0) -> dict:
    """Build the tape and the simulator of one run, run it and return its tables."""
    scenario = spec.scenario
    spec = replace(spec, method=resolve_method(spec.method, scenario.n, load_analytical(ctx.configs / "analytical.yaml")))
    world = ctx.world(scenario)
    warmup, measure, drain = resolve_timing(spec.timing, scenario, world.period_s)
    tape = make_tape(ctx.sim, world, scenario, spec.seed, warmup, warmup + measure, warmup + measure + drain)
    sim = build_simulator(world, tape, ctx.sim, scenario, spec.method, ctx.protocols, (warmup, measure, drain), spec.seed, keep_trace=keep_trace)
    sim.run()
    observer = sim.observer

    row = _identity_row(spec, tape, (warmup, measure, drain), world.period_s)
    row.update(observer.result)
    row.update(runtime_stats(sim, spec))
    return {
        "row": row,
        "na_reasons": observer.na_reasons,
        "control_rows": observer.control_rows,
        "event_rows": observer.event_rows,
        "timeseries_rows": observer.timeseries_rows,
        "tape": tape,
        "observer": observer,
    }


def simulate(world: World, tape: EventTape, sim_cfg: SimConfig, scenario: ScenarioConfig, method: MethodConfig,
             protocols: ProtocolSet, windows: tuple, seed: int, *, keep_trace: int = 0) -> MetricObserver:
    sim = build_simulator(world, tape, sim_cfg, scenario, method, protocols, windows, seed, keep_trace=keep_trace)
    sim.run()
    return sim.observer


def build_simulator(world: World, tape: EventTape, sim_cfg: SimConfig, scenario: ScenarioConfig, method: MethodConfig,
                    protocols: ProtocolSet, windows: tuple, seed: int, *, keep_trace: int = 0) -> Simulator:
    graph = world.graph
    data_bits = data_packet_bits(sim_cfg.payload_bytes, sim_cfg.framing_profile)
    processing_s = world.radio.cfg.processing_delay_s

    # Catalog forecast and hidden truth (the truth may follow perturbed orbits).
    forecast = Forecast(graph, world.catalog, world.radio, sim_cfg.orbit_step_s, data_bits, processing_s)
    truth = TrueNetwork(graph, world.true_geometry(tape.arg_lat_offset), world.radio, sim_cfg.orbit_step_s)
    observer = MetricObserver(seed, convergence_nodes=sim_cfg.convergence_nodes, convergence_max_active=sim_cfg.convergence_max_active,
                              keep_trace=keep_trace, reservoir_size=sim_cfg.reservoir_size)

    warmup, measure, drain = windows
    return Simulator(graph=graph, truth=truth, forecast=forecast, sim_cfg=sim_cfg, scenario=scenario, tape=tape, method=method,
                     protocols=protocols, observer=observer, warmup_s=warmup, measure_s=measure, drain_s=drain, seed=seed)


def make_tape(sim_cfg: SimConfig, world: World, scenario: ScenarioConfig, seed: int, warmup_s: float, gen_end_s: float, t_end_s: float) -> EventTape:
    data_bits = data_packet_bits(sim_cfg.payload_bytes, sim_cfg.framing_profile)
    phase_s = float(getattr(scenario, "phase_s", 0.0) or 0.0)
    reference = world.reference(data_bits, world.radio.cfg.processing_delay_s, phase_s)
    return build_tape(scenario, seed, n=world.graph.n, num_links=world.graph.num_links, period_s=world.period_s, warmup_s=warmup_s,
                      gen_end_s=gen_end_s, t_end_s=t_end_s, packet_bits=data_bits, reference=reference,
                      active_links_at=lambda t: world.active_links_at(phase_s + t))


def resolve_timing(timing: ProfileTiming, scenario: ScenarioConfig, period_s: float) -> tuple[float, float, float]:
    failed = bool(scenario.scheduled_isl_failures or scenario.scheduled_sat_failures or scenario.isl_failure_rate_per_orbit or scenario.sat_failure_rate_per_orbit)
    if not scenario.dynamic and failed and timing.static_failure_measure_s is not None:
        measure = timing.static_failure_measure_s
    elif not scenario.dynamic and timing.static_measure_s is not None:
        measure = timing.static_measure_s
    elif failed and timing.failure_measure_s is not None:
        measure = timing.failure_measure_s
    elif timing.measure_s is not None:
        measure = timing.measure_s
    else:
        measure = timing.measure_orbits * period_s

    return timing.warmup_s, float(measure), timing.drain_s


def run_validation(*, constellations_path=None, radio_path=None, profile: str = "full", sizes=None, out_root: Path = Path("results")) -> dict:
    """Constellation and topology diagnostics before any network experiment."""
    configs = config_dir()
    specs = load_constellations(constellations_path or configs / "constellations.yaml")
    radio = RadioModel(load_radio(radio_path or configs / "radio_rf.yaml"))
    sim_cfg = load_sim(configs / "sim.yaml")
    out_dir = Path(out_root) / "validation" / profile
    out_dir.mkdir(parents=True, exist_ok=True)

    summaries, series, failures, notes = [], [], [], []
    for n in sorted(specs):
        if sizes and n not in sizes:
            continue

        if n > 512:
            continue

        summary, rows, problems, warnings = _validate_size(Constellation(specs[n]), radio, sim_cfg, profile)
        summaries.append(summary)
        series.extend(rows)
        failures.extend(f"N={n}: {p}" for p in problems)
        notes.extend(warnings)

    # Tables and the PASS/FAIL report.
    write_csv(out_dir / "constellations.csv", summaries)
    write_csv(out_dir / "topology_timeseries.csv", series)
    status = "FAIL" if failures else "PASS"
    _write_validation_report(out_dir / "report.md", summaries, failures, notes, status, profile)
    _update_campaign_manifest(Path(out_root), "validation", profile, {"status": status, "sizes": [s["n"] for s in summaries]})
    return {"status": status, "summary_line": f"validation {profile}: {status} for N={[s['n'] for s in summaries]} -> {out_dir}", "failures": failures}


def summarize_results(root: Path) -> list[str]:
    lines = []
    for manifest in sorted(Path(root).glob("*/*/manifest.json")):
        series_dir = manifest.parent
        info = summarize_series(series_dir)
        lines.append(f"{series_dir}: {info['ok']}/{info['planned']} ok, {info['failed']} failed, {info['missing']} missing")

    if not lines:
        lines.append(f"no series manifests under {root}")

    return lines


class Campaign:
    def __init__(self, name, profile, out_root: Path, configs, protocols_path, seeds, sizes, methods, scenarios, resume, jobs,
                 dry_run: bool = False, reuse_from=None) -> None:
        self.name = name
        self.profile = profile
        self.out_root = out_root
        self.resume = resume
        self.jobs = max(1, int(jobs or 1))
        self.is_dry_run = dry_run
        self.configs = Path(configs) if configs else config_dir()
        self.exp = load_experiment(self.configs / "experiments" / f"{name}.yaml")
        if profile not in self.exp.profiles:
            raise ConfigError(f"{name}: no profile {profile!r}")

        # Frozen protocols are mandatory for post-calibration series, except dry-run and smoke.
        default_protocols = self.configs / "protocols.yaml"
        self.ctx = Context(self.configs, Path(protocols_path) if protocols_path else default_protocols)
        if self.exp.requires_frozen and profile != "smoke" and not self.is_dry_run:
            _require_usable_frozen(self.ctx.protocols, name, profile, source_hash())

        self.untuned = self.exp.requires_frozen and (not self.ctx.protocols.frozen or self.ctx.protocols.smoke_only)
        self._check_seed_ranges()
        self.filters = {"seeds": seeds, "sizes": sizes, "methods": methods, "scenarios": scenarios}
        self.dir = out_root / name / profile
        self.source = source_hash()
        self.timing = self.exp.profiles[profile]
        self.reuse_from = Path(reuse_from) if reuse_from else None

    def plan(self, methods: list[MethodConfig] | None = None, seeds=None, phase: str = "main", scenarios=None) -> list[RunSpec]:
        f = self.filters
        scenario_list = scenarios if scenarios is not None else self.scenarios()
        seed_list = seeds if seeds is not None else [s for s in self.exp.seeds[self.profile] if not f["seeds"] or s in f["seeds"]]
        method_list = methods if methods is not None else self.methods()

        # Scenario-major order keeps the per-process world and tape caches warm.
        specs = []
        for sc in scenario_list:
            methods_n = self._expand_sweep(method_list, sc.n) if methods is None else method_list
            for seed in seed_list:
                for m in methods_n:
                    specs.append(RunSpec(self.name, self.profile, sc, self._resolved(m, sc.n), seed, self.timing, phase))
        specs = self._expand_research(specs)
        specs = self._drop_scale_aliases(specs)
        specs = self._order_exp3(specs)
        return self._order_scale_threshold(specs)

    def _order_exp3(self, specs: list[RunSpec]) -> list[RunSpec]:
        if self.name != "exp3" or self.profile != "research":
            return specs

        priority, n128, rest = [], [], []
        for spec in specs:
            if spec.scenario.id in EXP3_PRIORITY:
                priority.append(spec)
            elif spec.scenario.n == 128:
                n128.append(spec)
            else:
                rest.append(spec)

        return priority + n128 + rest

    def _resolved(self, method: MethodConfig, n: int) -> MethodConfig:
        path = self.configs / "analytical.yaml"
        if method.params.get("analytical_mode"):
            method = resolve_method(method, n, load_analytical(path))

        if method.params.get("w_ref_mode") != "nominal_median":
            return method

        return resolve_scale_threshold(method, n, self.ctx)

    def _drop_scale_aliases(self, specs: list[RunSpec]) -> list[RunSpec]:
        if self.name != "exp0_scale_threshold":
            return specs

        # At N=96, alpha=0 and alpha=0.5 are the same formula.
        return [spec for spec in specs if not (spec.method.method_id == "O3_norm_a05" and spec.scenario.n == 96)]

    def _order_scale_threshold(self, specs: list[RunSpec]) -> list[RunSpec]:
        if self.name != "exp0_scale_threshold":
            return specs

        seed_rank = {200: 0, 201: 1, 202: 2}
        n_rank = {128: 0, 96: 1, 48: 2}
        method_rank = {"O3_legacy": 0, "O3_norm_a0": 1, "O3_norm_a05": 2, "B5": 3}
        return sorted(specs, key=lambda spec: (
            seed_rank.get(spec.seed, 9),
            n_rank.get(spec.scenario.n, 9),
            method_rank.get(spec.method.method_id, 9),
        ))

    def scenarios(self) -> list[ScenarioConfig]:
        f = self.filters
        out = []
        for sc in self.exp.scenarios(self.profile):
            if f["sizes"] and sc.n not in f["sizes"]:
                continue

            if f["scenarios"] and sc.id not in f["scenarios"] and sc.level not in f["scenarios"]:
                continue

            out.append(sc)

        return out

    def _expand_research(self, specs: list[RunSpec]) -> list[RunSpec]:
        if self.profile != "research":
            return specs

        # B7 stays a full run only up to 48 satellites; stretch still uses true paths.
        kept = [spec for spec in specs if not (spec.method.method_id == "B7" and spec.scenario.n > 48)]
        windows = self.timing.phase_windows or 1
        if self.timing.phase_pairs:
            out = []
            for spec in kept:
                period = self.ctx.world(spec.scenario).period_s
                base = (spec.seed - 200) % 3 if spec.seed >= 200 else (spec.seed - 150) % 3
                for w in (base, base + 3):
                    scenario = replace(spec.scenario, phase_s=w * period / 6.0, window_index=w, id=f"{spec.scenario.id}_W{w}")
                    out.append(replace(spec, scenario=scenario))

            return out

        if windows <= 1:
            return kept

        out = []
        for spec in kept:
            period = self.ctx.world(spec.scenario).period_s
            for w in range(windows):
                scenario = replace(spec.scenario, phase_s=w * period / windows, window_index=w, id=f"{spec.scenario.id}_W{w}")
                out.append(replace(spec, scenario=scenario))

        return out

    def methods(self) -> list[MethodConfig]:
        f = self.filters
        out = []
        for method_id in self.exp.methods:
            if f["methods"] and method_id not in f["methods"] and not self.exp.sweep:
                continue

            method = self.ctx.protocols.method(method_id)
            if self.untuned and method.status != "oracle":
                method = replace(method, status=f"{method.status}_untuned")

            out.append(method)

        return out

    def _expand_sweep(self, methods: list[MethodConfig], n: int) -> list[MethodConfig]:
        sweep = self.exp.sweep
        if not sweep:
            return methods

        if self.profile == "smoke":
            thresholds = list(sweep.get("smoke_thresholds_s") or [])
        else:
            by_n = sweep.get("thresholds_by_n") or {}
            thresholds = list(by_n.get(n) or by_n.get(str(n)) or sweep.get("thresholds_s") or [])

        if not thresholds:
            raise ConfigError(f"{self.name}: no sweep thresholds for N={n}")

        period = float(sweep["period_s"])
        avail = float(sweep.get("avail_period_s", 30.0))
        w_ref = 0.013374362527278517
        expanded = []
        f = self.filters
        for method in methods:
            for theta in thresholds:
                tag = f"th{int(round(float(theta) * 1000)):03d}"
                method_id = f"{method.method_id}_{tag}"
                if f["methods"] and method.method_id not in f["methods"] and method_id not in f["methods"]:
                    continue

                if method.protocol == "predictive_ls":
                    params = {
                        "weight_threshold_s": float(theta),
                        "weight_period_s": period,
                        "weight_validity_s": 3.0 * period,
                        "avail_refresh_s": avail,
                        "theta_ref_s": float(theta),
                        "t_n_s": period,
                    }
                elif method.protocol == "orbilink":
                    params = {
                        "period_s": period,
                        "avail_period_s": avail,
                        "expiry_factor": 3.0,
                        "confirm_live_availability": False,
                        "theta_ref_s": float(theta),
                        "t_n_s": period,
                        "threshold": {
                            "kind": "scaled",
                            "theta0_s": float(theta),
                            "theta_min_s": 0.0,
                            "theta_max_s": 3.0 * float(theta),
                            "w_ref_s": w_ref,
                            "period0_s": period,
                        },
                    }
                else:
                    raise ConfigError(f"{self.name}: sweep supports B5/O3 only, got {method.method_id}")

                expanded.append(replace(method, method_id=method_id, params=params, tuned=True))

        return expanded

    def run(self) -> dict:
        if self.exp.search:
            return HyperparameterSearch(self).run()

        if self.exp.historical:
            raise ConfigError(
                f"{self.name} is a historical series ({self.exp.legacy.get('o3_revision', 'legacy')} O3); "
                "import legacy results instead of rerunning"
            )

        specs = self.plan()
        self._write_manifest(specs)
        if self.reuse_from:
            combine_exp3_results(self.out_root, self.reuse_from, self.profile)

        results = self.execute(specs)
        info = summarize_series(self.dir)
        if self.reuse_from:
            combine_exp3_results(self.out_root, self.reuse_from, self.profile)

        if self.name == "exp0_scale_threshold":
            write_scale_threshold_outputs(self.dir, self.ctx)

        return self._finish(results, info)

    def dry_run(self) -> dict:
        specs = HyperparameterSearch(self).planned_specs() if self.exp.search else self.plan()
        manifest = self._write_manifest(specs, dry_run=True)
        if self.name == "exp0_scale_threshold":
            write_scale_threshold_outputs(self.dir, self.ctx, specs=specs)
        est = manifest["estimate"]
        line = (f"{self.name} {self.profile} dry-run: {len(specs)} runs, est. {est['cpu_hours']:.2f} CPU-h "
                f"({est['wall_hours_at_jobs']:.2f} h at --jobs {self.jobs}), peak ~{est['peak_memory_gb']:.2f} GB per worker -> {self.dir / 'manifest.json'}")
        return {"summary_line": line, "failed": 0}

    def execute(self, specs: list[RunSpec]) -> list[dict]:
        ids = [spec.run_id(self.ctx, self.source) for spec in specs]
        todo = []
        results = []
        for spec, run_id in zip(specs, ids):
            status_path = self.dir / "runs" / run_id / "status.json"
            if self.resume and status_path.exists() and read_json(status_path).get("status") == "ok":
                results.append({"run_id": run_id, "status": "skipped_ok"})
                continue

            todo.append((spec, run_id))

        # Sequential in-process, or independent worker processes.
        on_tick = None
        if self.reuse_from:
            on_tick = lambda: combine_exp3_results(self.out_root, self.reuse_from, self.profile)

        heartbeat = _Heartbeat(self.out_root, self.name, len(todo), self.jobs, on_tick=on_tick)
        heartbeat.start()
        try:
            if self.jobs == 1 or len(todo) <= 1:
                for spec, run_id in todo:
                    _write_progress(self.out_root, {"event": "queued", "experiment": self.name, "run_id": run_id,
                                                    "method": spec.method.method_id, "n": spec.scenario.n, "seed": spec.seed,
                                                    "phase": spec.phase})
                    result = _execute_run(self.ctx, spec, run_id, self.dir, self.out_root)
                    heartbeat.done += 1
                    _write_progress(self.out_root, {"event": result["status"], "experiment": self.name, "run_id": run_id})
                    results.append(result)
            else:
                paths = self.ctx.paths()
                with ProcessPoolExecutor(max_workers=self.jobs) as pool:
                    pending = {}
                    for spec, run_id in todo:
                        _write_progress(self.out_root, {"event": "queued", "experiment": self.name, "run_id": run_id,
                                                        "method": spec.method.method_id, "n": spec.scenario.n, "seed": spec.seed,
                                                        "phase": spec.phase})
                        pending[pool.submit(_worker, paths, spec, run_id, str(self.dir), str(self.out_root))] = run_id

                    for fut in as_completed(pending):
                        result = fut.result()
                        heartbeat.done += 1
                        _write_progress(self.out_root, {"event": result["status"], "experiment": self.name, "run_id": result["run_id"]})
                        results.append(result)
        finally:
            heartbeat.stop()

        return results

    def _write_manifest(self, specs: list[RunSpec], dry_run: bool = False, extra: dict | None = None) -> dict:
        runs = []
        total_s = 0.0
        peak = 0.0
        for spec in specs:
            est_s, mem = self._estimate(spec)
            total_s += est_s
            peak = max(peak, mem)
            runs.append({
                "run_id": spec.run_id(self.ctx, self.source),
                "phase": spec.phase,
                "scenario": spec.scenario.id,
                "n": spec.scenario.n,
                "method": spec.method.method_id,
                "seed": spec.seed,
                "est_cpu_s": round(est_s, 1),
            })

        manifest = {
            "experiment": self.name,
            "profile": self.profile,
            "stage": self.exp.stage,
            "description": self.exp.description,
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "dry_run": dry_run,
            "protocols_file": str(self.ctx.protocols_path),
            "protocols_frozen": self.ctx.protocols.frozen,
            "untuned": self.untuned,
            "timing": self.timing,
            "filters": self.filters,
            "counts": {
                "runs": len(specs),
                "scenarios": len({r["scenario"] for r in runs}),
                "methods": len({r["method"] for r in runs}),
                "seeds": sorted({r["seed"] for r in runs}),
            },
            "estimate": {
                "cpu_hours": total_s / 3600.0,
                "wall_hours_at_jobs": total_s / 3600.0 / self.jobs,
                "peak_memory_gb": peak / 1e9,
                "model": "extrapolated from COST_* constants; not a measurement of this version",
                "measured": False,
            },
            "environment": environment(),
            "runs": runs,
            **(extra or {}),
        }
        write_json(self.dir / "manifest.json", manifest)
        _update_campaign_manifest(self.out_root, self.name, self.profile, {"planned": len(specs), "dry_run": dry_run})
        return manifest

    def _estimate(self, spec: RunSpec) -> tuple[float, float]:
        world = self.ctx.world(spec.scenario)
        warmup, measure, drain = resolve_timing(spec.timing, spec.scenario, world.period_s)
        bits = data_packet_bits(self.ctx.sim.payload_bytes, self.ctx.sim.framing_profile)
        ref = world.reference(bits, world.radio.cfg.processing_delay_s, float(getattr(spec.scenario, "phase_s", 0.0) or 0.0))
        n = spec.scenario.n
        duration = warmup + measure + drain

        # Packets times hops, node-seconds of protocol work, and observer snapshots.
        lam = spec.scenario.lambda_node_pkt_s
        if lam is None:
            lam = spec.scenario.rho * ref["sum_capacity_bps"] / (n * bits * ref["mean_hops"])

        packets = lam * n * (warmup + measure)
        snapshots = measure / self.ctx.sim.snapshot_interval_s
        hop = COST_PER_PACKET_HOP_S
        seconds = (hop * packets * (ref["mean_hops"] + 1) + COST_PER_NODE_SECOND_S * n * duration
                   + COST_PER_SNAPSHOT_NODE_S * snapshots * n)
        # Memory: one traffic chunk, per-node state and the per-flow jitter table.
        chunk_packets = lam * n * 10.0
        memory = BYTES_PER_PACKET * chunk_packets + BYTES_PER_NODE * n + BYTES_PER_FLOW * min(packets, n * (n - 1)) + 2e8
        return seconds, memory

    def _check_seed_ranges(self) -> None:
        with open(self.configs / "seeds.yaml", encoding="utf-8") as fh:
            ranges = yaml.safe_load(fh)

        # Validation seeds of a calibration have their own disjoint range.
        for key, seeds in self.exp.seeds.items():
            if key.endswith("_validation"):
                stage = "validation"
            elif key.endswith("_diagnostic") or key == "diagnostic":
                stage = "diagnostic"
            else:
                stage = self.exp.stage
            lo, hi = ranges[stage]
            outside = [s for s in seeds if not lo <= s <= hi]
            if outside:
                raise ConfigError(f"{self.name}: seeds {outside} of '{key}' are outside the {stage} range [{lo}, {hi}]")

    def _finish(self, results: list[dict], info: dict) -> dict:
        failed = sum(1 for r in results if r["status"] == "failed")
        skipped = sum(1 for r in results if r["status"] == "skipped_ok")
        _update_campaign_manifest(self.out_root, self.name, self.profile, {"planned": info["planned"], "ok": info["ok"], "failed": info["failed"]})
        _write_stage_report(self.dir)
        line = f"{self.name} {self.profile}: {info['ok']}/{info['planned']} ok, {failed} failed, {skipped} resumed -> {self.dir}"
        return {"summary_line": line, "failed": failed}


class HyperparameterSearch:
    """Exp6: candidate grids on calibration tapes, a fixed selection rule, validation, freeze.

    Rule (fixed before any run): a candidate is feasible when, for every calibration
    scenario, the mean over calibration seeds of Pr{S > 1 + eps} is <= delta and all its
    runs finished; among feasible candidates of a family the one with the smallest mean
    over scenarios of the per-scenario mean R_ctrl (control_traffic_bps) wins; ties go
    to the earlier candidate. Without a feasible candidate the family is reported as
    NO_FEASIBLE_CONFIG and the candidate with the smallest worst-scenario violation is
    frozen with that status, never as constraint-satisfying.
    """

    def __init__(self, campaign: Campaign) -> None:
        self.c = campaign
        self.search = campaign.exp.search
        self.objective = self.search.get("objective", "control_traffic_bps")
        self.constraint = self.search.get("constraint_metric", "stretch_violation_eps0.1")
        self.delta = float(self.search.get("delta", 0.05))
        self.report_constraints = dict(self.search.get("report_constraints") or {})
        self.families = list(self.search["families"])
        seeds = campaign.exp.seeds
        self.calibration_seeds = self._filter_seeds(seeds[campaign.profile])
        self.validation_seeds = self._filter_seeds(seeds.get(f"{campaign.profile}_validation", ()))

    def planned_specs(self) -> list[RunSpec]:
        if self.c.profile == "research":
            return self._research_planned_specs()

        # Families that depend on another family's winner are counted with its base point.
        specs = []
        for fam in self.families:
            specs.extend(self.c.plan(self._candidates(fam, winners={}), seeds=self.calibration_seeds, phase="calibration"))

        # One validation run per family winner. Parameters are unknown until calibration;
        # the base method stands in so the budget counts the runs.
        if self.validation_seeds:
            for fam in self.families:
                base = self.c.ctx.protocols.method(fam["base"])
                stand_in = replace(base, method_id=f"{fam['id']}#selected")
                specs.extend(self.c.plan([stand_in], seeds=self.validation_seeds, phase="validation"))

        return specs

    def _research_planned_specs(self) -> list[RunSpec]:
        # Nominal research budget: search, refine, ID, OOD and the early diagnostic.
        old_sizes = self.c.filters["sizes"]
        specs = []
        budget = self.search.get("budget") or {}
        self.c.filters["sizes"] = [96]
        for fam in self.families:
            base = self.c.ctx.protocols.method(fam["base"])
            n_points = int(budget.get(fam["id"], fam.get("budget", 1)))
            for k in range(n_points):
                stand_in = replace(base, method_id=f"{fam['id']}#{k:03d}")
                specs.extend(self.c.plan([stand_in], seeds=self.calibration_seeds, phase="search"))

        refine_seeds = list(self.c.exp.seeds.get("research_refine", ()))
        validate_seeds = list(self.c.exp.seeds.get("research_validation", self.validation_seeds))
        diagnostic_seeds = list(self.c.exp.seeds.get("research_diagnostic", ()))
        self.c.filters["sizes"] = [48, 96, 256]
        refine_timing = replace(self.c.timing, measure_s=240.0, phase_windows=None, phase_pairs=False)
        validate_timing = replace(self.c.timing, warmup_s=30.0, measure_s=60.0, drain_s=5.0, phase_pairs=True, phase_windows=None)
        for fam in self.families:
            base = self.c.ctx.protocols.method(fam["base"])
            for rank in range(2):
                stand_in = replace(base, method_id=f"{fam['id']}#refine{rank}")
                specs.extend(replace(spec, timing=refine_timing) for spec in self.c.plan([stand_in], seeds=refine_seeds, phase="refine"))

            selected = replace(base, method_id=f"{fam['id']}#selected")
            old_timing = self.c.timing
            self.c.timing = validate_timing
            specs.extend(self.c.plan([selected], seeds=validate_seeds, phase="validation"))
            self.c.timing = old_timing

        # Five OOD cells, four frozen families, validation seeds and paired phases.
        self.c.filters["sizes"] = None
        ood_timing = validate_timing
        for fam in self.families:
            selected = replace(self.c.ctx.protocols.method(fam["base"]), method_id=f"{fam['id']}#ood")
            for seed in validate_seeds:
                for scenario in self._ood_scenarios():
                    period = self.c.ctx.world(scenario).period_s
                    base_phase = (seed - 150) % 3
                    for w in (base_phase, base_phase + 3):
                        sc = replace(scenario, phase_s=w * period / 6.0, window_index=w, id=f"{scenario.id}_W{w}")
                        specs.append(RunSpec(self.c.name, self.c.profile, sc, selected, seed, ood_timing, "ood"))

        # Round 1 compares default and current B3/O1. Round 2 compares frozen B3, O1, O2 and O3.
        diag_timing = replace(self.c.timing, warmup_s=30.0, measure_s=120.0, drain_s=5.0, phase_pairs=False)
        for scenario in self._diagnostic_scenarios():
            for seed in diagnostic_seeds:
                if scenario.id.startswith("DIAG1_"):
                    for method_id in ("B3_threshold", "O1"):
                        method = self.c.ctx.protocols.method(method_id)
                        specs.append(RunSpec(self.c.name, self.c.profile, scenario, method, seed, diag_timing, "diagnostic"))
                        specs.append(RunSpec(self.c.name, self.c.profile, scenario, replace(method, method_id=f"{method_id}#tuned1"), seed, diag_timing, "diagnostic"))
                else:
                    for method_id in ("B3_threshold", "O1", "O2", "O3"):
                        method = self.c.ctx.protocols.method(method_id)
                        specs.append(RunSpec(self.c.name, self.c.profile, scenario, replace(method, method_id=f"{method_id}#frozen"), seed, diag_timing, "diagnostic"))

        self.c.filters["sizes"] = old_sizes
        return specs

    def _run_research(self) -> dict:
        c = self.c
        state_path = self.c.dir / "search_state.json"
        elapsed_before = 0.0
        if self.c.resume and state_path.exists():
            elapsed_before = float(read_json(state_path).get("elapsed_s") or 0.0)

        self.started = time.perf_counter() - elapsed_before
        write_json(state_path, {"elapsed_s": elapsed_before, "source_hash": self.c.source})
        winners: dict[str, dict] = {}
        kept: dict[str, list] = {}
        candidates: list[dict] = []
        results: list[dict] = []
        executed: list[RunSpec] = []
        old_sizes = c.filters["sizes"]
        old_timing = c.timing
        planned = self._research_planned_specs()
        c._write_manifest(planned)
        self._write_early_report("Exp6 started", [])
        diagnostic_started = False

        # Starter group first: four O1 and four B3 points, then the early paired check.
        c.filters["sizes"] = [96]
        starter_winners = {}
        for fam_id, limit in (("B3_threshold", 4), ("O1", 4)):
            fam = next(item for item in self.families if item["id"] == fam_id)
            scored, fam_results, fam_specs = self._search_family(fam, winners, limit=limit)
            results.extend(fam_results)
            executed.extend(fam_specs)
            candidates.extend(scored)
            starter_winners[fam_id] = self._select(scored)

        diagnostic_results = self._run_diagnostic(1, starter_winners)
        results.extend(diagnostic_results)
        executed.extend(getattr(self, "_last_diagnostic_specs", []))
        diagnostic_started = True
        self._check_deadline(results)

        for fam in self.families:
            if fam.get("after"):
                continue

            scored, fam_results, fam_specs = self._search_family(fam, winners, skip=4 if fam["id"] in ("O1", "B3_threshold") else 0)
            results.extend(fam_results)
            executed.extend(fam_specs)
            candidates.extend(scored)
            if fam["id"] in starter_winners:
                previous = [row for row in candidates if row["family"] == fam["id"]]
                scored = previous

            scored.sort(key=self._rank_key)
            kept[fam["id"]] = [row for row in scored if row["complete"]][:2]
            winners[fam["id"]] = self._select(scored)
            if winners[fam["id"]]["selection_status"] == "NO_FEASIBLE_CONFIG":
                self._stop_infeasible(fam["id"], scored, results)
                info = summarize_series(c.dir)
                finished = c._finish(results, info)
                finished["failed"] = max(int(finished["failed"]), 1)
                return finished

            self._check_deadline(results)

        # Refine O1, B3 and B5 before O2 inherits the finished O1 point.
        refine_results, refine_specs = self._refine_families([fam for fam in self.families if not fam.get("after")], kept, winners)
        results.extend(refine_results)
        executed.extend(refine_specs)

        for fam in self.families:
            if not fam.get("after"):
                continue

            scored, fam_results, fam_specs = self._search_family(fam, winners)
            results.extend(fam_results)
            executed.extend(fam_specs)
            candidates.extend(scored)
            scored.sort(key=self._rank_key)
            kept[fam["id"]] = [row for row in scored if row["complete"]][:2]
            winners[fam["id"]] = self._select(scored)
            if winners[fam["id"]]["selection_status"] == "NO_FEASIBLE_CONFIG":
                self._stop_infeasible(fam["id"], scored, results)
                info = summarize_series(c.dir)
                finished = c._finish(results, info)
                finished["failed"] = max(int(finished["failed"]), 1)
                return finished

        refine_results, refine_specs = self._refine_families([fam for fam in self.families if fam.get("after")], kept, winners)
        results.extend(refine_results)
        executed.extend(refine_specs)

        # Freeze before the independent check. Diagnostic data never enter selection.
        c.filters["sizes"] = old_sizes
        c.timing = old_timing
        c._write_manifest(planned, extra={"executed": len(executed)})
        self._freeze(candidates, winners, [], [s.run_id(c.ctx, c.source) for s in executed])
        diagnostic_results = self._run_diagnostic(2, winners)
        results.extend(diagnostic_results)
        executed.extend(getattr(self, "_last_diagnostic_specs", []))
        self._write_early_report("after freeze", results)

        validate_seeds = list(c.exp.seeds.get("research_validation", self.validation_seeds))
        validate_timing = replace(old_timing, warmup_s=30.0, measure_s=60.0, drain_s=5.0, phase_pairs=True, phase_windows=None)
        c.filters["sizes"] = [48, 96, 256]
        c.timing = validate_timing
        validation_specs = []
        for fam in self.families:
            method = replace(winners[fam["id"]]["method"], method_id=f"{fam['id']}#selected")
            validation_specs.extend(c.plan([method], seeds=validate_seeds, phase="validation"))

        results.extend(c.execute(validation_specs))
        ood_specs = self._ood_specs(winners, validate_timing, validate_seeds)
        results.extend(c.execute(ood_specs))
        executed.extend(validation_specs)
        executed.extend(ood_specs)
        c._write_manifest(executed)
        c.filters["sizes"] = old_sizes
        c.timing = old_timing
        validation_rows = _load_rows(c.dir, [s.run_id(c.ctx, c.source) for s in validation_specs])
        validation_rows.extend(_load_rows(c.dir, [s.run_id(c.ctx, c.source) for s in ood_specs]))
        self._write_report(candidates, winners, validation_rows)
        info = summarize_series(c.dir)
        return c._finish(results, info)

    def _search_family(self, fam: dict, winners: dict, limit: int | None = None, skip: int = 0) -> tuple[list[dict], list[dict], list[RunSpec]]:
        methods = []
        results = []
        specs_all = []
        self.c.filters["sizes"] = [96]
        preset = self._research_candidates(fam, winners)
        budget = int((self.search.get("budget") or {}).get(fam["id"], len(preset) or 16))
        start = skip
        stop = budget if limit is None else min(budget, skip + limit)
        self._seen = getattr(self, "_seen", {})
        seen = self._seen.setdefault(fam["id"], set())
        cached = self._load_asks(fam["id"]) if self.c.resume else []

        # Full 300 s runs, two candidates at a time, so six scenario jobs can share the pool.
        pending: list[MethodConfig] = []
        for index in range(start, stop):
            if index < len(cached):
                method = cached[index]
            else:
                method = preset[index] if fam["id"] not in ("O1", "O2") else self._ask_candidate(fam, seen)

            if method is None:
                break

            self._store_ask(fam["id"], method)
            if fam["id"] in ("O1", "O2"):
                self._bind_trial(fam, method)

            methods.append(method)
            pending.append(method)
            if len(pending) < 2 and index + 1 < stop:
                continue

            batch_specs = []
            for item in pending:
                batch_specs.extend(self.c.plan([item], seeds=self.calibration_seeds, phase="search"))

            specs_all.extend(batch_specs)
            results.extend(self.c.execute(batch_specs))
            rows = _load_rows(self.c.dir, [s.run_id(self.c.ctx, self.c.source) for s in batch_specs])
            for item in pending:
                scored = self._score(fam, [item], rows)[0]
                self._family_ref = getattr(self, "_family_ref", {})
                if fam["id"] not in self._family_ref and scored["objective_mean"]:
                    self._family_ref[fam["id"]] = float(scored["objective_mean"])

                self._tell_search(fam, item, scored)
                self._log_search(fam, item, scored, "full")
                write_json(self.c.dir / "search_state.json", {"elapsed_s": time.perf_counter() - self.started, "source_hash": self.c.source})

            pending = []

        final_rows = _load_rows(self.c.dir, [s.run_id(self.c.ctx, self.c.source) for s in specs_all])
        return self._score(fam, methods, final_rows), results, specs_all

    def _refine_families(self, families: list[dict], kept: dict, winners: dict) -> list[dict]:
        c = self.c
        old_timing = c.timing
        old_sizes = c.filters["sizes"]
        c.filters["sizes"] = [48, 96, 256]
        refine_timing = replace(old_timing, measure_s=240.0, phase_windows=None, phase_pairs=False)
        refine_seeds = list(c.exp.seeds.get("research_refine", ()))
        results = []
        all_specs = []
        try:
            for fam in families:
                methods = [row["method"] for row in kept[fam["id"]]]
                specs = [replace(spec, timing=refine_timing) for spec in c.plan(methods, seeds=refine_seeds, phase="refine")]
                all_specs.extend(specs)
                results.extend(c.execute(specs))
                rows = _load_rows(c.dir, [s.run_id(c.ctx, c.source) for s in specs])
                scored = self._score(fam, methods, rows)
                scored.sort(key=self._rank_key)
                winners[fam["id"]] = self._select(scored)
        finally:
            c.filters["sizes"] = old_sizes
            c.timing = old_timing

        return results, all_specs

    def _run_diagnostic(self, round_id: int, winners: dict) -> list[dict]:
        planned = [spec for spec in self._research_planned_specs() if spec.phase == "diagnostic" and spec.scenario.id.startswith(f"DIAG{round_id}_")]
        tuned = []
        for spec in planned:
            method = spec.method
            if "#tuned" in method.method_id or method.method_id.endswith("#frozen"):
                base = method.method_id.split("#", 1)[0]
                family = {"B3_threshold": "B3_threshold", "O1": "O1", "O2": "O2", "O3": "O2"}.get(base, base)
                if family in winners:
                    method = replace(winners[family]["method"], method_id=method.method_id)
                if base == "O3" and "O1" in winners and "O2" in winners:
                    method = replace(self._o3_method(winners), method_id=method.method_id)

            tuned.append(replace(spec, method=method))

        self._last_diagnostic_specs = tuned
        results = self.c.execute(tuned)
        self._write_early_pairs(round_id, tuned)
        return results

    def run(self) -> dict:
        if self.c.profile == "research":
            return self._run_research()

        c = self.c
        winners: dict[str, dict] = {}
        candidates: list[dict] = []
        all_specs: list[RunSpec] = []
        results: list[dict] = []

        # Calibration: independent families first, dependent families after their source.
        for stage in (False, True):
            for fam in self.families:
                if bool(fam.get("after")) != stage:
                    continue

                methods = self._candidates(fam, winners)
                specs = c.plan(methods, seeds=self.calibration_seeds, phase="calibration")
                all_specs.extend(specs)
                c._write_manifest(all_specs)
                results.extend(c.execute(specs))
                rows = _load_rows(c.dir, [s.run_id(c.ctx, c.source) for s in specs])
                fam_candidates = self._score(fam, methods, rows)
                candidates.extend(fam_candidates)
                winners[fam["id"]] = self._select(fam_candidates)

        # Validation of each family winner on the validation seeds.
        validation_specs = []
        for fam in self.families:
            win = winners[fam["id"]]
            method = replace(win["method"], method_id=f"{fam['id']}#selected")
            validation_specs.extend(c.plan([method], seeds=self.validation_seeds, phase="validation"))

        all_specs.extend(validation_specs)
        c._write_manifest(all_specs, extra={"selection_rule": HyperparameterSearch.__doc__})
        results.extend(c.execute(validation_specs))
        validation_rows = _load_rows(c.dir, [s.run_id(c.ctx, c.source) for s in validation_specs])

        # Tables, report and the frozen protocol file.
        info = summarize_series(c.dir)
        self._write_outputs(candidates, winners, validation_rows, [s.run_id(c.ctx, c.source) for s in all_specs if s.phase == "calibration"])
        return c._finish(results, info)

    def _filter_seeds(self, seeds) -> list[int]:
        f = self.c.filters["seeds"]
        return [s for s in seeds if not f or s in f]

    def _grid_complete(self) -> tuple[bool, str]:
        """A partial grid must not be written as a finished calibration."""
        reasons = []
        if any(self.c.filters.values()):
            reasons.append("run filters restrict the grid")

        if self.c.profile == "full":
            if list(self.calibration_seeds) != list(self.c.exp.seeds.get(self.c.profile, ())):
                reasons.append("calibration seeds are not the full configured set")

            if list(self.validation_seeds) != list(self.c.exp.seeds.get(f"{self.c.profile}_validation", ())):
                reasons.append("validation seeds are not the full configured set")
        elif not self.validation_seeds:
            reasons.append("validation seed set is empty")

        return (not reasons), "; ".join(reasons)

    def _research_candidates(self, fam: dict, winners: dict) -> list[MethodConfig]:
        # B3 and B5 keep their small grids. O1 and O2 use a seeded TPE budget.
        if fam["id"] in ("B3_threshold", "B5"):
            return self._candidates(fam, winners)[: int((self.search.get("budget") or {}).get(fam["id"], 8))]

        import optuna

        if fam["id"] in getattr(self, "_studies", {}):
            return []

        base = self.c.ctx.protocols.method(fam["base"])
        params = copy.deepcopy(base.params)
        for dst, src in (fam.get("inherit") or {}).items():
            source = winners.get(fam.get("after"))
            if source is not None:
                _set_path(params, dst, _get_path(source["method"].params, src))

        budget = int((self.search.get("budget") or {}).get(fam["id"], fam.get("budget", 16)))
        sampler = optuna.samplers.TPESampler(seed=7, n_startup_trials=4)
        storage = f"sqlite:///{(self.c.dir / f'optuna_{fam['id']}.db').as_posix()}"
        study = optuna.create_study(direction="minimize", sampler=sampler, storage=storage, study_name=fam["id"], load_if_exists=True)
        if fam["id"] == "O1" and not study.trials:
            study.enqueue_trial({"theta_s": 0.001, "period_s": 5.0})
            study.enqueue_trial({"theta_s": 0.0, "period_s": 5.0})
            study.enqueue_trial({"theta_s": 0.01, "period_s": 30.0})
            study.enqueue_trial({"theta_s": 0.003, "period_s": 10.0})
        else:
            if not study.trials:
                study.enqueue_trial({"alpha": 0.0, "beta": 0.0, "gamma": 0.0})
                study.enqueue_trial({"alpha": 1.0, "beta": 0.0, "gamma": 0.0})
                study.enqueue_trial({"alpha": 0.0, "beta": 1.0, "gamma": 0.0})
                study.enqueue_trial({"alpha": 0.0, "beta": 0.0, "gamma": 1.0})

        self._studies = getattr(self, "_studies", {})
        self._studies[fam["id"]] = study
        self._tpe_base = getattr(self, "_tpe_base", {})
        self._tpe_base[fam["id"]] = (base, params, budget)
        return []

    def _ask_candidate(self, fam: dict, seen: set) -> MethodConfig | None:
        study = self._studies[fam["id"]]
        base, params, _budget = self._tpe_base[fam["id"]]
        for _ in range(32):
            trial = study.ask()
            point = copy.deepcopy(params)
            if fam["id"] == "O1":
                if trial.number == 1:
                    theta = 0.0
                    period = 5.0
                else:
                    theta = trial.suggest_float("theta_s", 0.0001, 0.03, log=True)
                    period = trial.suggest_float("period_s", 0.5, 60.0, log=True)

                _set_path(point, "threshold.theta_s", theta)
                _set_path(point, "period_s", period)
                key = (round(theta, 9), round(period, 9))
            else:
                alpha = trial.suggest_float("alpha", 0.0, 2.0)
                beta = trial.suggest_float("beta", 0.0, 2.0)
                gamma = trial.suggest_float("gamma", 0.0, 2.0)
                _set_path(point, "threshold.alpha", alpha)
                _set_path(point, "threshold.beta", beta)
                _set_path(point, "threshold.gamma", gamma)
                key = (round(alpha, 9), round(beta, 9), round(gamma, 9))

            if key in seen:
                study.tell(trial, state=__import__("optuna").trial.TrialState.FAIL)
                continue

            seen.add(key)
            method = MethodConfig(f"{fam['id']}#{trial.number:03d}", base.protocol, "candidate", point, str(key), False)
            self._trials = getattr(self, "_trials", {})
            self._trials[method.method_id] = trial
            return method

        return None

    def _bind_trial(self, fam: dict, method: MethodConfig) -> None:
        # Keep the live Trial from ask(); FrozenTrial cannot be passed to study.tell.
        import optuna

        study = self._studies[fam["id"]]
        self._trials = getattr(self, "_trials", {})
        current = self._trials.get(method.method_id)
        if isinstance(current, optuna.trial.Trial):
            return

        number = int(method.method_id.split("#")[1])
        if number >= len(study.trials):
            return

        frozen = study.trials[number]
        if frozen.state.name != "RUNNING":
            return

        self._trials[method.method_id] = optuna.trial.Trial(study, frozen._trial_id)

    def _tell_search(self, fam: dict, method: MethodConfig, scored: dict) -> None:
        import optuna

        study = getattr(self, "_studies", {}).get(fam["id"])
        if study is None:
            return

        self._bind_trial(fam, method)
        trial = getattr(self, "_trials", {}).get(method.method_id)
        if trial is None:
            return

        frozen = study.trials[trial.number]
        if frozen.state.name != "RUNNING":
            return

        if not scored.get("complete") or scored.get("objective_mean") is None or scored.get("worst_violation") is None:
            study.tell(trial, state=optuna.trial.TrialState.FAIL)
            return

        trial.set_constraint("cells", float(scored["worst_violation"]) - self.delta)
        study.tell(trial, float(scored["objective_mean"]))

    def _rank_score(self, scored: dict) -> float:
        objective = scored["objective_mean"]
        if objective is None:
            return 1e9

        ref = getattr(self, "_family_ref", {}).get(scored.get("family"), 1.0)
        if scored["feasible"]:
            return float(objective) / (float(objective) + ref)

        worst = scored["worst_violation"]
        return 1.0 + max(0.0, (worst or 0.0) - self.delta)

    def _protect_from_prune(self, scored: dict) -> bool:
        if scored["candidate"].endswith("#000") or scored["candidate"].endswith("#001"):
            return True

        if any(not item["complete"] or item["violation"] is None for item in scored["per_scenario"].values()):
            return True

        worst = scored["worst_violation"]
        return worst is not None and abs(worst - self.delta) <= 0.01

    def _advance_search(self, spec: RunSpec, measure_s: float):
        ctx = self.c.ctx
        world = ctx.world(spec.scenario)
        warmup, full_measure, drain = resolve_timing(spec.timing, spec.scenario, world.period_s)
        tape = make_tape(ctx.sim, world, spec.scenario, spec.seed, warmup, warmup + full_measure, warmup + full_measure + drain)
        sim = build_simulator(world, tape, ctx.sim, spec.scenario, spec.method, ctx.protocols, (warmup, full_measure, drain), spec.seed)
        sim.start()
        elapsed = min(measure_s, full_measure)
        sim.advance(warmup + elapsed)
        obs = sim.observer
        pdr = (obs.delivered / obs.generated) if obs.generated else None
        measure_bits = obs.control_bits_phase.get("measure", 0)
        control = measure_bits / max(elapsed, 1e-9) / spec.scenario.n
        row = {
            "method": spec.method.method_id,
            "scenario": spec.scenario.id,
            "status": "ok",
            "pdr": pdr,
            self.constraint: stretch_violation_fraction(obs.stretch_finite, obs.stretch_inf, 0.1),
            self.objective: control,
            "generated": obs.generated,
        }
        return row, {"sim": sim, "tape": tape, "spec": spec, "windows": (warmup, full_measure, drain)}

    def _finish_search(self, spec: RunSpec, handle: dict | None) -> dict:
        if handle is None:
            return self.c.execute([spec])[0]

        sim = handle["sim"]
        sim.advance()
        sim.finish()
        run_id = spec.run_id(self.c.ctx, self.c.source)
        row = _identity_row(spec, handle["tape"], handle["windows"], self.c.ctx.world(spec.scenario).period_s)
        row.update(sim.observer.result)
        row["run_id"] = run_id
        row["status"] = "ok"
        run_dir = self.c.dir / "runs" / run_id
        write_json(run_dir / "metrics.json", {"row": row, "na_reasons": sim.observer.na_reasons, "tape": handle["tape"].summary()})
        write_json(run_dir / "status.json", {"status": "ok"})
        return {"run_id": run_id, "status": "ok"}

    def _store_partial(self, spec: RunSpec, handle: dict | None) -> None:
        run_id = spec.run_id(self.c.ctx, self.c.source)
        path = self.c.dir / "partial" / f"{run_id}.json"
        write_json(path, {"run_id": run_id, "status": "pruned", "method": spec.method.method_id, "scenario": spec.scenario.id})

    def _freeze(self, candidates, winners, validation_rows, calibration_ids) -> None:
        self._write_outputs(candidates, winners, validation_rows, calibration_ids)
        frozen = self.c.dir / "frozen_protocols.yaml"
        if frozen.exists():
            data = yaml.safe_load(frozen.read_text(encoding="utf-8"))
            o1 = data["methods"].get("O1", {})
            o2 = data["methods"].get("O2", {})
            o3 = copy.deepcopy(data["methods"].get("O3") or data["methods"]["O2"])
            o3["params"] = copy.deepcopy(o2.get("params") or o1.get("params") or {})
            o3["params"]["threshold"] = {**(o3["params"].get("threshold") or {}), "kind": "dual",
                                         "period0_s": o3["params"].get("period_s", 5.0),
                                         "w_ref_s": 0.013374362527278517, "period_min_s": 0.5}
            if "threshold" in (o1.get("params") or {}):
                o3["params"]["threshold"]["theta0_s"] = o1["params"]["threshold"].get("theta_s", 0.001)
                o3["params"]["period_s"] = o1["params"].get("period_s", 5.0)
                o3["params"]["threshold"]["period0_s"] = o3["params"]["period_s"]

            data["methods"]["O3"] = o3
            data.setdefault("frozen_metadata", {})["w_ref_s"] = 0.013374362527278517
            data["frozen_metadata"]["model_version"] = 1
            frozen.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def _write_early_pairs(self, round_id: int, specs: list[RunSpec]) -> None:
        rows = _load_rows(self.c.dir, [s.run_id(self.c.ctx, self.c.source) for s in specs])
        out = []
        keys = sorted({(r.get("scenario"), r.get("n"), r.get("seed")) for r in rows})
        for scenario, n, seed in keys:
                pair = [r for r in rows if r.get("scenario") == scenario and r.get("seed") == seed]
                tuned_b3 = next((r for r in pair if r.get("method") in (f"B3_threshold#tuned{round_id}", "B3_threshold#frozen")), None)
                tuned_o1 = next((r for r in pair if r.get("method") in (f"O1#tuned{round_id}", "O1#frozen")), None)
                if tuned_b3 and tuned_o1:
                    r_b3 = tuned_b3.get("control_traffic_bps") or 0.0
                    r_o1 = tuned_o1.get("control_traffic_bps") or 0.0
                    save = None if not r_b3 else 100.0 * (1.0 - r_o1 / r_b3)
                    out.append({"round": round_id, "scenario": scenario, "n": n, "seed": seed, "pair": "tuned", "saving_pct": save,
                                "pdr_b3": tuned_b3.get("pdr"), "pdr_o1": tuned_o1.get("pdr"),
                                "pdr_diff_pp": None if tuned_b3.get("pdr") is None or tuned_o1.get("pdr") is None else 100.0 * (tuned_o1["pdr"] - tuned_b3["pdr"]),
                                "delay_p95_b3": tuned_b3.get("delay_p95_ms"), "delay_p95_o1": tuned_o1.get("delay_p95_ms"),
                                "stretch_b3": tuned_b3.get("stretch_violation_eps0.1"), "stretch_o1": tuned_o1.get("stretch_violation_eps0.1"),
                                "loop_b3": tuned_b3.get("lost_loop"), "loop_o1": tuned_o1.get("lost_loop"),
                                "updates_b3": tuned_b3.get("updates_initiated_per_s"), "updates_o1": tuned_o1.get("updates_initiated_per_s")})

                base_b3 = next((r for r in pair if r.get("method") == "B3_threshold"), None)
                base_o1 = next((r for r in pair if r.get("method") == "O1"), None)
                if round_id == 1 and base_b3 and base_o1:
                    r_b3 = base_b3.get("control_traffic_bps") or 0.0
                    r_o1 = base_o1.get("control_traffic_bps") or 0.0
                    save = None if not r_b3 else 100.0 * (1.0 - r_o1 / r_b3)
                    out.append({"round": round_id, "scenario": scenario, "n": n, "seed": seed, "pair": "baseline", "saving_pct": save,
                                "pdr_b3": base_b3.get("pdr"), "pdr_o1": base_o1.get("pdr"),
                                "pdr_diff_pp": None if base_b3.get("pdr") is None or base_o1.get("pdr") is None else 100.0 * (base_o1["pdr"] - base_b3["pdr"]),
                                "delay_p95_b3": base_b3.get("delay_p95_ms"), "delay_p95_o1": base_o1.get("delay_p95_ms"),
                                "stretch_b3": base_b3.get("stretch_violation_eps0.1"), "stretch_o1": base_o1.get("stretch_violation_eps0.1"),
                                "loop_b3": base_b3.get("lost_loop"), "loop_o1": base_o1.get("lost_loop"),
                                "updates_b3": base_b3.get("updates_initiated_per_s"), "updates_o1": base_o1.get("updates_initiated_per_s")})

                for method_id in ("O2#frozen", "O3#frozen"):
                    extra = next((r for r in pair if r.get("method") == method_id), None)
                    if extra:
                        out.append({"round": round_id, "n": n, "seed": seed, "pair": method_id,
                                    "control_traffic_bps": extra.get("control_traffic_bps"), "pdr": extra.get("pdr"),
                                    "stretch_violation_eps0.1": extra.get("stretch_violation_eps0.1")})

        path = self.c.dir / "early_results.csv"
        previous = read_csv(path) if path.exists() else []
        write_csv(path, previous + out)
        self._write_early_report(f"diagnostic round {round_id}", out)

    def _write_early_report(self, title: str, rows: list) -> None:
        elapsed_h = (time.perf_counter() - getattr(self, "started", time.perf_counter())) / 3600.0
        lines = [f"# Exp6 early report", "", f"Stage: {title}", f"Elapsed: {elapsed_h:.2f} h", ""]
        for row in rows:
            lines.append(str(row))

        if elapsed_h >= 12.0:
            lines.append("Early deadline window: 12 h reached, hard stop at 16 h.")

        (self.c.dir / "selection_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _load_asks(self, family: str) -> list[MethodConfig]:
        path = self.c.dir / f"asks_{family}.json"
        if not path.exists():
            return []

        rows = read_json(path)
        return [MethodConfig(row["method_id"], row["protocol"], row["status"], row["params"], row.get("description", ""), False) for row in rows]

    def _store_ask(self, family: str, method: MethodConfig) -> None:
        path = self.c.dir / f"asks_{family}.json"
        rows = read_json(path) if path.exists() else []
        if any(row["method_id"] == method.method_id for row in rows):
            return

        rows.append({"method_id": method.method_id, "protocol": method.protocol, "status": method.status,
                     "params": method.params, "description": method.description})
        write_json(path, rows)

    def _logged_count(self, family: str) -> int:
        path = self.c.dir / "search_log.jsonl"
        if not path.exists():
            return 0

        return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line and json.loads(line).get("family") == family)

    def _diagnostic_scenarios(self) -> list[ScenarioConfig]:
        by_level = {}
        for scenario in self.c.exp.scenarios("research"):
            if scenario.n in (48, 96) and scenario.level in ("moderate", "high"):
                by_level[(scenario.level, scenario.n)] = scenario

        out = []
        moderate = by_level[("moderate", 48)]
        high = by_level[("high", 96)]
        out.append(replace(moderate, id="DIAG1_moderate_N48"))
        out.append(replace(high, id="DIAG1_high_N96"))
        out.append(replace(high, id="DIAG1_HIST_high_N96", rho=0.7, burst_multiplier=2.0, background_interference_ratio=1.0))
        out.append(replace(moderate, id="DIAG2_moderate_N48"))
        out.append(replace(high, id="DIAG2_high_N96"))
        out.append(replace(high, id="DIAG2_HIST_high_N96", rho=0.7, burst_multiplier=2.0, background_interference_ratio=1.0))
        return out

    def _stop_infeasible(self, family: str, scored: list[dict], results: list) -> None:
        lines = [f"# Exp6 — {family}: NO_FEASIBLE_CONFIG", "",
                 "После полного поискового бюджета нет допустимых точек. Минимально нарушающая точка показана только для диагностики.", ""]
        ranked = sorted([row for row in scored if row.get("complete")], key=self._rank_key)
        if ranked:
            best = ranked[0]
            lines.append(f"Минимальное нарушение: {best['candidate']} worst={best['worst_violation']} objective={best['objective_mean']}")
            for scenario, item in best["per_scenario"].items():
                lines.append(f"- {scenario}: violation={item['violation']} objective={item['objective']} pdr={item['pdr']}")

        (self.c.dir / "selection_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        write_json(self.c.dir / "no_feasible.json", {"family": family, "status": "NO_FEASIBLE_CONFIG"})
        self._write_early_report(f"{family} NO_FEASIBLE_CONFIG", results)

    def _ood_scenarios(self) -> list[ScenarioConfig]:
        return [
            ScenarioConfig(id="OOD_high_k10_N48", n=48, rho=0.7, burst_multiplier=2.0, background_interference_ratio=10.0),
            ScenarioConfig(id="OOD_moderate_rho1.1_N96", n=96, rho=1.1, burst_multiplier=1.25, background_interference_ratio=0.1),
            ScenarioConfig(id="OOD_high_hotspot_N96", n=96, rho=0.7, burst_multiplier=2.0, background_interference_ratio=1.0,
                           traffic_profile="hotspot", hotspot_fraction=0.5, hotspot_count=4),
            ScenarioConfig(id="OOD_moderate_sat_N256", n=256, rho=0.3, burst_multiplier=1.25, background_interference_ratio=0.1,
                           scheduled_sat_failures=({"start_s": 45.0, "duration_s": 15.0, "pick": "random"},)),
            ScenarioConfig(id="OOD_moderate_N512", n=512, rho=0.3, burst_multiplier=1.25, background_interference_ratio=0.1),
        ]

    def _ood_specs(self, winners: dict, timing, seeds) -> list[RunSpec]:
        specs = []
        for fam in self.families:
            method = replace(winners[fam["id"]]["method"], method_id=f"{fam['id']}#ood")
            for seed in seeds:
                for scenario in self._ood_scenarios():
                    period = self.c.ctx.world(scenario).period_s
                    base = (seed - 150) % 3
                    for w in (base, base + 3):
                        sc = replace(scenario, phase_s=w * period / 6.0, window_index=w, id=f"{scenario.id}_W{w}")
                        specs.append(RunSpec(self.c.name, self.c.profile, sc, method, seed, timing, "ood"))

        return specs

    def _o3_method(self, winners: dict) -> MethodConfig:
        o1 = winners["O1"]["method"]
        o2 = winners["O2"]["method"]
        params = copy.deepcopy(o2.params)
        threshold = dict(params.get("threshold") or {})
        threshold.update({
            "kind": "dual",
            "theta0_s": o1.params.get("threshold", {}).get("theta_s", threshold.get("theta0_s", 0.001)),
            "period0_s": o1.params.get("period_s", params.get("period_s", 5.0)),
            "w_ref_s": 0.013374362527278517,
            "period_min_s": 0.5,
        })
        params["period_s"] = threshold["period0_s"]
        params["threshold"] = threshold
        return MethodConfig("O3", o2.protocol, "derived", params, "derived from frozen O1/O2", True)

    def _advance_many(self, specs: list[RunSpec], live: dict) -> list[dict]:
        rows = []
        real = getattr(self._advance_search, "__func__", None) is HyperparameterSearch._advance_search
        if self.c.jobs <= 1 or not real:
            for spec in specs:
                row, handle = self._advance_search(spec, 150.0)
                live[spec.run_id(self.c.ctx, self.c.source)] = handle
                rows.append(row)

            return rows

        paths = self.c.ctx.paths()
        with ProcessPoolExecutor(max_workers=self.c.jobs) as pool:
            futures = [pool.submit(_advance_search_worker, paths, spec, 150.0, str(self.c.dir)) for spec in specs]
            for fut, spec in zip(futures, specs):
                row = fut.result()
                live[spec.run_id(self.c.ctx, self.c.source)] = None
                rows.append(row)

        return rows

    def _check_deadline(self, results: list) -> None:
        elapsed_h = (time.perf_counter() - self.started) / 3600.0
        if elapsed_h < 16.0:
            return

        if not (self.c.dir / "early_results.csv").exists():
            self._write_early_report("stopped at 16 h without a diagnostic pair", results)
            raise ConfigError("Exp6 reached 16 h without a paired diagnostic result")

    def _log_search(self, fam: dict, method: MethodConfig, scored: dict, stage: str) -> None:
        path = self.c.dir / "search_log.jsonl"
        row = {"family": fam["id"], "candidate": method.method_id, "stage": stage,
               "objective": scored.get("objective_mean"), "violation": scored.get("worst_violation"),
               "complete": scored.get("complete"), "feasible": scored.get("feasible"),
               "elapsed_s": time.perf_counter() - self.started}
        previous = path.read_text(encoding="utf-8") if path.exists() else ""
        tmp = path.with_suffix(".jsonl.tmp")
        tmp.write_text(previous + json.dumps(row) + "\n", encoding="utf-8")
        tmp.replace(path)

    def _candidates(self, fam: dict, winners: dict) -> list[MethodConfig]:
        base = self.c.ctx.protocols.method(fam["base"])
        grid = fam.get(f"{self.c.profile}_grid") or fam["grid"]

        # Inherit the winning values of the family this one starts from.
        params = copy.deepcopy(base.params)
        for dst, src in (fam.get("inherit") or {}).items():
            source = winners.get(fam.get("after"))
            if source is not None:
                _set_path(params, dst, _get_path(source["method"].params, src))

        # Full grid, or a seeded subset of it plus the fixed must-run points.
        keys = list(grid)
        points = [dict(zip(keys, values)) for values in itertools.product(*(grid[k] for k in keys))]
        budget = fam.get("budget")
        if budget is not None and budget < len(points):
            rng = np.random.default_rng(int(fam.get("budget_seed", 0)))
            pick = sorted(rng.choice(len(points), size=int(budget), replace=False).tolist())
            points = [points[i] for i in pick]

        for extra in fam.get("include") or []:
            if extra not in points:
                points.append(dict(extra))

        replace_point = fam.get("replace_point")
        if replace_point:
            index = int(replace_point.get("index", -1))
            if points:
                points[index] = {k: v for k, v in replace_point.items() if k != "index"}

        methods = []
        for k, point in enumerate(points):
            p = copy.deepcopy(params)
            for path, value in point.items():
                _set_path(p, path, value)

            description = ", ".join(f"{path}={value}" for path, value in point.items())
            methods.append(MethodConfig(f"{fam['id']}#{k:03d}", base.protocol, "candidate", p, description, False))

        return methods

    def _score(self, fam: dict, methods: list[MethodConfig], rows: list[dict]) -> list[dict]:
        out = []
        for method in methods:
            mine = [r for r in rows if r.get("method") == method.method_id]
            per_scenario = {}
            for scenario in sorted({r["scenario"] for r in mine}):
                sc_rows = [r for r in mine if r["scenario"] == scenario]
                ok = [r for r in sc_rows if r.get("status") == "ok"]
                combined = _combine_seed_cells(ok, self.constraint, self.objective)
                per_scenario[scenario] = {
                    "complete": len(ok) == len(sc_rows) and len(ok) > 0 and combined["violation"] is not None and combined["objective"] is not None,
                    "violation": combined["violation"],
                    "objective": combined["objective"],
                    **{metric: _mean_of(ok, metric) for metric in self.report_constraints},
                    "pdr": combined["pdr"],
                    "delay_mean_ms": _mean_of(ok, "delay_mean_ms"),
                    "goodput_bps": _mean_of(ok, "goodput_bps"),
                }

            complete = bool(per_scenario) and all(v["complete"] for v in per_scenario.values())
            violations = [v["violation"] for v in per_scenario.values()]
            feasible = complete and all(v["violation"] is not None and v["violation"] <= self.delta for v in per_scenario.values())
            objectives = [v["objective"] for v in per_scenario.values() if v["objective"] is not None]
            out.append({
                "family": fam["id"],
                "candidate": method.method_id,
                "method": method,
                "varied": method.description,
                "complete": complete,
                "feasible": feasible,
                "objective_mean": float(np.mean(objectives)) if objectives and complete else None,
                "worst_violation": max((v for v in violations if v is not None), default=None) if complete else None,
                "per_scenario": per_scenario,
            })

        return out

    def _rank_key(self, row: dict) -> tuple:
        return rank_candidate(row, self.delta)

    def _select(self, candidates: list[dict]) -> dict:
        ranked = sorted(candidates, key=self._rank_key)
        feasible = [c for c in ranked if c.get("feasible") and c.get("objective_mean") is not None]
        if feasible:
            return {**feasible[0], "selection_status": "FEASIBLE"}

        scored = [c for c in ranked if c.get("complete") and c.get("worst_violation") is not None]
        best = scored[0] if scored else ranked[0]
        return {**best, "selection_status": "NO_FEASIBLE_CONFIG"}

    def _write_outputs(self, candidates: list[dict], winners: dict, validation_rows: list[dict], calibration_ids: list[str]) -> None:
        c = self.c
        rows = []
        for cand in candidates:
            for scenario, v in cand["per_scenario"].items():
                rows.append({
                    "family": cand["family"],
                    "candidate": cand["candidate"],
                    "varied": cand["varied"],
                    "scenario": scenario,
                    f"{self.constraint}_mean": v["violation"],
                    f"{self.objective}_mean": v["objective"],
                    **{f"{m}_mean": v[m] for m in self.report_constraints},
                    "pdr_mean": v["pdr"],
                    "delay_mean_ms_mean": v["delay_mean_ms"],
                    "goodput_bps_mean": v["goodput_bps"],
                    "runs_complete": v["complete"],
                    "feasible_overall": cand["feasible"],
                    "objective_over_scenarios": cand["objective_mean"],
                    "worst_violation": cand["worst_violation"],
                    "selection_status": winners[cand["family"]]["selection_status"] if winners.get(cand["family"], {}).get("candidate") == cand["candidate"] else "",
                })

        write_csv(c.dir / "hyperparameter_candidates.csv", rows)
        write_csv(c.dir / "feasible_candidates.csv", [r for r in rows if r["feasible_overall"]])

        # frozen_protocols.yaml: the base file with every family's winner and untuned copies.
        complete, reason = self._grid_complete()
        with open(c.ctx.protocols_path, encoding="utf-8") as fh:
            base = yaml.safe_load(fh)

        base.pop("frozen_metadata", None)
        methods = base["methods"]
        for fam in self.families:
            win = winners[fam["id"]]
            target = fam.get("freeze_as", fam["base"])
            methods[f"{target}_untuned"] = {**copy.deepcopy(methods[target]), "status": "untuned_reference", "tuned": False}
            methods[target] = {
                "protocol": win["method"].protocol,
                "status": methods[target].get("status", "baseline"),
                "description": methods[target].get("description", ""),
                "params": to_jsonable(win["method"].params),
                "tuned": complete and win["selection_status"] == "FEASIBLE",
            }

        base["frozen_metadata"] = {
            "source_hash": c.source,
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "profile": c.profile,
            "calibration_set_hash": stable_hash(sorted(calibration_ids)),
            "calibration_seeds": self.calibration_seeds,
            "validation_seeds": self.validation_seeds,
            "objective": self.objective,
            "constraint": f"mean over seeds of {self.constraint} <= {self.delta} in every calibration scenario",
            "selection": {fam["id"]: {"candidate": winners[fam["id"]]["candidate"], "status": winners[fam["id"]]["selection_status"],
                                       "varied": winners[fam["id"]]["varied"]} for fam in self.families},
            "untuned_smoke": c.profile == "smoke",
            "calibration_complete": complete,
            "partial": not complete,
            "partial_reason": reason,
        }
        with open(c.dir / "frozen_protocols.yaml", "w", encoding="utf-8") as fh:
            yaml.safe_dump(base, fh, sort_keys=False, allow_unicode=True)

        self._write_report(candidates, winners, validation_rows)

    def _write_report(self, candidates: list[dict], winners: dict, validation_rows: list[dict]) -> None:
        c = self.c
        lines = [
            f"# Exp6 — подбор гиперпараметров ({c.profile})",
            "",
            f"Критерий: минимум `{self.objective}` (среднее по калибровочным сценариям), ограничение: "
            f"среднее по seed `{self.constraint}` ≤ {self.delta} в каждом калибровочном сценарии.",
            f"Калибровочные seed: {self.calibration_seeds}; валидационные seed: {self.validation_seeds}.",
            "",
        ]
        if c.profile == "smoke":
            lines += ["**Профиль smoke: укороченные прогоны, параметры не считаются оптимизированными.**", ""]

        for fam in self.families:
            win = winners[fam["id"]]
            fam_cands = [x for x in candidates if x["family"] == fam["id"]]
            feasible = [x for x in fam_cands if x["feasible"]]
            lines += [
                f"## {fam['id']} (база {fam['base']})",
                "",
                f"Кандидатов: {len(fam_cands)}, допустимых: {len(feasible)}. Статус выбора: **{win['selection_status']}**.",
                f"Выбран `{win['candidate']}`: {win['varied']}; среднее {self.objective} = {_fmt(win['objective_mean'])}, "
                f"худшее нарушение = {_fmt(win['worst_violation'])}.",
                "",
                "| кандидат | параметры | допустим | среднее R_ctrl, bit/s | худшее нарушение |",
                "|---|---|---|---:|---:|",
            ]
            for x in sorted(fam_cands, key=lambda x: (not x["feasible"], x["objective_mean"] if x["objective_mean"] is not None else math.inf)):
                lines.append(f"| {x['candidate']} | {x['varied']} | {'да' if x['feasible'] else 'нет'} | {_fmt(x['objective_mean'])} | {_fmt(x['worst_violation'])} |")

            mine = [r for r in validation_rows if r.get("method") == f"{fam['id']}#selected"]
            if mine:
                lines += ["", "Валидация выбранной конфигурации (среднее по seed):", "", "| сценарий | нарушение | R_ctrl, bit/s | PDR |", "|---|---:|---:|---:|"]
                for scenario in sorted({r["scenario"] for r in mine}):
                    sc = [r for r in mine if r["scenario"] == scenario and r.get("status") == "ok"]
                    lines.append(f"| {scenario} | {_fmt(_mean_of(sc, self.constraint))} | {_fmt(_mean_of(sc, self.objective))} | {_fmt(_mean_of(sc, 'pdr'))} |")

            lines.append("")

        lines += self._adaptive_vs_fixed(candidates, winners)
        (c.dir / "selection_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _adaptive_vs_fixed(self, candidates: list[dict], winners: dict) -> list[str]:
        # Ablations and fixed-equivalence of the adaptive family, as computed.
        adaptive = [fam for fam in self.families if fam.get("after")]
        lines = []
        for fam in adaptive:
            src = winners.get(fam["after"])
            mine = [x for x in candidates if x["family"] == fam["id"]]
            if src is None or not mine:
                continue

            lines += [f"## {fam['id']} против {fam['after']}", "",
                      f"Лучший фиксированный: {src['candidate']} ({src['varied']}), статус {src['selection_status']}, "
                      f"R_ctrl = {_fmt(src['objective_mean'])}, нарушение = {_fmt(src['worst_violation'])}.", "",
                      "| кандидат | параметры | R_ctrl, bit/s | худшее нарушение |", "|---|---|---:|---:|"]
            for x in mine:
                lines.append(f"| {x['candidate']} | {x['varied']} | {_fmt(x['objective_mean'])} | {_fmt(x['worst_violation'])} |")

            lines.append("")

        return lines


def nominal_reference_weight(ctx: Context, n: int) -> dict:
    scenario = ScenarioConfig(id=f"ref_N{n}", n=n, radio="nominal", rho=0.7, burst_multiplier=3.0)
    world = ctx.world(scenario)
    data_bits = data_packet_bits(ctx.sim.payload_bytes, ctx.sim.framing_profile)
    forecast = Forecast(world.graph, world.catalog, world.radio, ctx.sim.orbit_step_s, data_bits, world.radio.cfg.processing_delay_s)
    forecast.advance(0.0)
    weights = [w for available, w in zip(forecast.available, forecast.weights)
               if available and w is not None and math.isfinite(w) and w > 0.0]
    if not weights:
        raise ConfigError(f"no valid forecast ISL weights for N={n}")

    stats = graph_statistics(n, forecast.available, world.graph, max_sources=64)
    return {
        "n": n,
        "radio": "nominal",
        "w_ref_s": float(np.median(weights)),
        "n_directed_isl": len(weights),
        "weak_components": stats["weak_components"],
        "largest_strong_fraction": stats["largest_strong_fraction"],
        "degree_mean": stats["degree_mean"],
    }


def resolve_scale_threshold(method: MethodConfig, n: int, ctx: Context) -> MethodConfig:
    params = copy.deepcopy(method.params)
    alpha = float(params.get("scale_alpha", 0.0))
    n_ref = float(params.get("scale_n_ref", 96))
    ref = nominal_reference_weight(ctx, n)
    w_eff = ref["w_ref_s"] / ((n / n_ref) ** alpha)
    threshold = dict(params.get("threshold") or {})
    threshold["w_ref_s"] = w_eff
    params["threshold"] = threshold
    for key in ("scale_alpha", "scale_n_ref", "w_ref_mode", "w_ref_s", "w_ref_eff_s"):
        params.pop(key, None)

    return replace(method, params=params)


def write_scale_threshold_outputs(series_dir: Path, ctx: Context, specs: list[RunSpec] | None = None) -> None:
    series_dir.mkdir(parents=True, exist_ok=True)
    refs = [nominal_reference_weight(ctx, n) for n in (48, 96, 128)]
    ref_rows = []
    for ref in refs:
        for alpha in (0.0, 0.5):
            w_eff = ref["w_ref_s"] / ((ref["n"] / 96.0) ** alpha)
            ref_rows.append({
                **ref,
                "alpha": alpha,
                "w_ref_eff_s": w_eff,
                "theta_median_s": 0.060,
            })

    write_csv(series_dir / "reference_weights.csv", ref_rows)

    runs_path = series_dir / "runs.csv"
    rows = read_csv(runs_path) if runs_path.exists() else []
    summary = _scale_threshold_summary(rows)
    write_csv(series_dir / "summary.csv", summary)
    _write_scale_threshold_report(series_dir, refs, summary, rows, specs)


def _scale_threshold_summary(rows: list[dict]) -> list[dict]:
    ok = [row for row in rows if row.get("status") == "ok"]
    groups = {}
    for row in ok:
        groups.setdefault((int(row["n"]), row["method"]), []).append(row)

    # N=96 alpha=0.5 is an alias of alpha=0.
    if (96, "O3_norm_a0") in groups and (96, "O3_norm_a05") not in groups:
        groups[(96, "O3_norm_a05")] = groups[(96, "O3_norm_a0")]

    out = []
    for n in (48, 96, 128):
        means = {}
        for method in ("B5", "O3_legacy", "O3_norm_a0", "O3_norm_a05"):
            members = groups.get((n, method), [])
            seeds = sorted({int(row["seed"]) for row in members})
            complete = seeds == [200, 201, 202]
            item = {
                "n": n,
                "method": method,
                "seeds_completed": len(seeds),
                "complete": complete,
                "alias_of": "O3_norm_a0" if n == 96 and method == "O3_norm_a05" else "",
            }
            for metric in ("control_traffic_bps_per_node", "pdr", "stretch_violation_eps0.1", "delay_p95_ms"):
                values = [float(row[metric]) for row in members if row.get(metric) not in (None, "", "NA")]
                item[f"{metric}_mean"] = float(np.mean(values)) if values and complete else None
                item[f"{metric}_sd"] = float(np.std(values, ddof=1)) if len(values) > 1 and complete else None
            means[method] = item
            out.append(item)

        b5 = means["B5"].get("control_traffic_bps_per_node_mean")
        for method in ("O3_legacy", "O3_norm_a0", "O3_norm_a05"):
            ctrl = means[method].get("control_traffic_bps_per_node_mean")
            means[method]["saving_vs_b5_pct"] = None if not b5 or ctrl is None else 100.0 * (1.0 - ctrl / b5)

        legacy_s = means["O3_legacy"].get("saving_vs_b5_pct")
        for method in ("O3_norm_a0", "O3_norm_a05"):
            new_s = means[method].get("saving_vs_b5_pct")
            means[method]["delta_s_pct"] = None if legacy_s is None or new_s is None else new_s - legacy_s

    # D_m(N) = S_m(48) - S_m(N), filled after all N are known.
    by_key = {(row["n"], row["method"]): row for row in out}
    for method in ("O3_legacy", "O3_norm_a0", "O3_norm_a05"):
        s48 = by_key[(48, method)].get("saving_vs_b5_pct")
        for n in (96, 128):
            sn = by_key[(n, method)].get("saving_vs_b5_pct")
            by_key[(n, method)]["d_from_48"] = None if s48 is None or sn is None else s48 - sn

    return out


def _write_scale_threshold_report(series_dir: Path, refs: list[dict], summary: list[dict], rows: list[dict], specs) -> None:
    lines = [
        "# Exp0 scale-threshold",
        "",
        "Диагностика масштабируемого порога Adaptive Orbi.link. Итоговое усреднение только при трёх seeds.",
        "",
        "## Reference weights",
        "",
        "| N | w_ref, ms | directed ISL | weak components |",
        "|---:|---:|---:|---:|",
    ]
    for ref in refs:
        lines.append(f"| {ref['n']} | {ref['w_ref_s'] * 1000:.3f} | {ref['n_directed_isl']} | {ref['weak_components']} |")

    lines += ["", "## Summary", "",
              "| N | method | seeds | R_ctrl | S vs B5, % | Delta S | D from 48 | PDR | Stretch viol. | delay p95 |",
              "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in summary:
        lines.append(
            "| {n} | {method} | {seeds_completed} | {ctrl} | {sav} | {ds} | {d48} | {pdr} | {st} | {dly} |".format(
                n=row["n"], method=row["method"], seeds_completed=row["seeds_completed"],
                ctrl=_fmt(row.get("control_traffic_bps_per_node_mean")),
                sav=_fmt(row.get("saving_vs_b5_pct")),
                ds=_fmt(row.get("delta_s_pct")),
                d48=_fmt(row.get("d_from_48")),
                pdr=_fmt(row.get("pdr_mean")),
                st=_fmt(row.get("stretch_violation_eps0.1_mean")),
                dly=_fmt(row.get("delay_p95_ms_mean")),
            )
        )

    if specs is not None:
        lines += ["", f"Запланировано уникальных расчётов: {len(specs)}."]

    ok = sum(1 for row in rows if row.get("status") == "ok")
    lines += ["", f"Завершено ok: {ok}."]
    (series_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def summarize_series(series_dir: Path) -> dict:
    """Rebuild runs/aggregate/control/events/timeseries tables and summary.md of one series."""
    manifest_path = series_dir / "manifest.json"
    if not manifest_path.exists():
        rows = []
        for metrics_path in sorted((series_dir / "runs").glob("*/metrics.json")):
            data = read_json(metrics_path)
            rows.append(data["row"])

        planned = [{"run_id": r.get("run_id"), "scenario": r.get("scenario"), "n": r.get("n"), "method": r.get("method"),
                    "seed": r.get("seed"), "phase": r.get("phase")} for r in rows]
        manifest = {"runs": planned, "experiment": series_dir.parent.name, "profile": series_dir.name, "stage": "", "description": ""}
    else:
        manifest = read_json(manifest_path)

    planned = manifest["runs"]
    ids = [r["run_id"] for r in planned]
    rows = _load_rows(series_dir, ids)
    found = {r["run_id"] for r in rows}

    # Planned runs without output are listed as missing, never silently dropped.
    for r in planned:
        if r["run_id"] not in found:
            rows.append({"run_id": r["run_id"], "status": "missing", "scenario": r["scenario"], "n": r["n"], "method": r["method"], "seed": r["seed"], "phase": r["phase"]})

    metric_keys = _metric_columns(rows)
    columns = [c for c in ID_COLUMNS] + metric_keys
    write_csv(series_dir / "runs.csv", rows, columns)

    # Aggregates over seeds per (phase, scenario, N, method, protocol config).
    groups = ["phase", "scenario", "series", "level", "n", "method", "protocol_config_id"]
    numeric = [k for k in metric_keys if any(isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool) for r in rows)]
    agg = aggregate(rows, groups, numeric)
    write_csv(series_dir / "aggregate.csv", agg)

    # Per-run detail tables concatenated with the run identity.
    for name, target in (("control.csv", "control_breakdown.csv"), ("events.csv", "events.csv"), ("timeseries.csv", "metrics_timeseries.csv")):
        merged = []
        for row in rows:
            path = series_dir / "runs" / row["run_id"] / name
            if row.get("status") == "ok" and path.exists():
                ident = {"run_id": row["run_id"], "scenario": row.get("scenario"), "n": row.get("n"), "method": row.get("method"), "seed": row.get("seed")}
                merged.extend({**ident, **r} for r in read_csv(path))

        write_csv(series_dir / target, merged)

    superseded = sorted({p.name for p in (series_dir / "runs").glob("*")} - set(ids)) if (series_dir / "runs").exists() else []
    _write_summary(series_dir, manifest, rows, agg, superseded)
    return {
        "planned": len(planned),
        "ok": sum(1 for r in rows if r.get("status") == "ok"),
        "failed": sum(1 for r in rows if r.get("status") == "failed"),
        "missing": sum(1 for r in rows if r.get("status") == "missing"),
    }


def combine_exp3_results(out_root: Path, reuse_root: Path, profile: str = "research") -> dict:
    """Join imported B5/B6 rows with new B3/B4/O3 runs into results/exp3_v6/comparison."""
    out_root = Path(out_root)
    reuse_series = Path(reuse_root) / "exp3" / profile
    new_series = out_root / "exp3" / profile
    dest = out_root / "comparison"
    dest.mkdir(parents=True, exist_ok=True)

    imported, import_rows = _load_reusable_exp3(reuse_series)
    fresh = _load_series_rows(new_series)
    combined = list(imported.values()) + list(fresh.values())
    reuse_records = []
    seen = set()
    for row in imported.values():
        key = _exp3_cell_key(row)
        seen.add(key)
        reuse_records.append(_reuse_record(row, source="exp3_pre_b5b6", reason=import_rows[key]["reason"]))

    for row in fresh.values():
        key = _exp3_cell_key(row)
        seen.add(key)
        reuse_records.append(_reuse_record(row, source="exp3_v6", reason="new_run" if row.get("status") == "ok" else row.get("status") or "missing"))

    for key, item in import_rows.items():
        if key not in seen:
            reuse_records.append(item)

    write_csv(dest / "reuse.csv", reuse_records)
    if combined:
        metric_keys = [k for k in _metric_columns(combined) if k != "_run_dir"]
        columns = [c for c in ID_COLUMNS] + metric_keys
        write_csv(dest / "runs.csv", combined, columns)
        groups = ["phase", "scenario", "series", "level", "n", "method", "protocol_config_id"]
        numeric = [k for k in metric_keys if any(isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool) for r in combined)]
        write_csv(dest / "aggregate.csv", aggregate(combined, groups, numeric))

    control = []
    for row in combined:
        if row.get("status") != "ok":
            continue

        run_dir = Path(row["_run_dir"]) if row.get("_run_dir") else None
        path = (run_dir / "control.csv") if run_dir else None
        if path and path.exists():
            ident = {"run_id": row["run_id"], "scenario": row.get("scenario"), "n": row.get("n"), "method": row.get("method"), "seed": row.get("seed")}
            control.extend({**ident, **r} for r in read_csv(path))

    write_csv(dest / "control_breakdown.csv", control)
    for row in combined:
        row.pop("_run_dir", None)

    complete = _exp3_complete_groups(combined)
    accepted = sum(1 for r in reuse_records if r.get("reason") == "imported")
    new_ok = sum(1 for r in reuse_records if r.get("reason") == "new_run")
    failed = sum(1 for r in combined if r.get("status") == "failed")
    write_json(dest / "manifest.json", {
        "kind": "exp3_v6_comparison",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reuse_root": str(reuse_root),
        "new_root": str(out_root),
        "imported": accepted,
        "new_ok": new_ok,
        "failed": failed,
        "complete_groups": complete,
        "rows": len(combined),
    })
    _write_exp3_comparison_summary(dest, combined, complete, accepted, new_ok, failed)
    return {"imported": accepted, "new_ok": new_ok, "complete_groups": complete, "failed": failed}


def _exp3_cell_key(row: dict) -> tuple:
    return (str(row.get("scenario")), str(row.get("method")), int(row.get("seed") or 0), str(row.get("phase") or "main"))


def _reuse_record(row: dict, *, source: str, reason: str) -> dict:
    return {
        "cell": f"{row.get('scenario')}__{row.get('method')}__s{row.get('seed')}",
        "scenario": row.get("scenario"),
        "method": row.get("method"),
        "n": row.get("n"),
        "seed": row.get("seed"),
        "source": source,
        "source_run_id": row.get("run_id"),
        "source_hash": row.get("source_hash"),
        "protocol_config_id": row.get("protocol_config_id"),
        "tape_hash": row.get("tape_hash"),
        "status": row.get("status"),
        "reason": reason,
    }


def _load_series_rows(series_dir: Path) -> dict:
    rows = {}
    runs = series_dir / "runs"
    if not runs.exists():
        return rows

    for metrics_path in runs.glob("*/metrics.json"):
        data = read_json(metrics_path)
        row = dict(data["row"])
        status_path = metrics_path.parent / "status.json"
        if status_path.exists():
            row["status"] = read_json(status_path).get("status", row.get("status"))
        else:
            row.setdefault("status", "ok")

        row["_run_dir"] = str(metrics_path.parent)
        env = data.get("environment") or {}
        row.setdefault("source_hash", env.get("source_hash"))
        manifest_path = series_dir / "manifest.json"
        if manifest_path.exists() and not row.get("source_hash"):
            env = (read_json(manifest_path).get("environment") or {})
            row["source_hash"] = env.get("source_hash")

        rows[_exp3_cell_key(row)] = row

    return rows


def _load_reusable_exp3(series_dir: Path) -> tuple[dict, dict]:
    accepted = {}
    records = {}
    for key, row in _load_series_rows(series_dir).items():
        method = row.get("method")
        reason = _reuse_reason(row)
        records[key] = _reuse_record(row, source="exp3_pre_b5b6", reason=reason)
        if reason == "imported":
            accepted[key] = row

    return accepted, records


def _reuse_reason(row: dict) -> str:
    if row.get("method") not in EXP3_REUSE_METHODS:
        return "wrong_method"

    run_dir = Path(row["_run_dir"]) if row.get("_run_dir") else None
    if not run_dir or not (run_dir / "metrics.json").exists() or not (run_dir / "status.json").exists():
        return "missing_files"

    if row.get("status") != "ok":
        return f"status_{row.get('status')}"

    if not row.get("conservation_ok"):
        return "conservation_failed"

    if (row.get("warmup_s"), row.get("measure_s"), row.get("drain_s")) != (30.0, 180.0, 5.0):
        return "window_mismatch"

    if int(row.get("seed") or 0) != 200:
        return "seed_mismatch"

    return "imported"


def _exp3_complete_groups(rows: list[dict]) -> int:
    groups = {}
    for row in rows:
        if row.get("status") != "ok":
            continue

        key = (row.get("scenario"), row.get("seed"), row.get("phase") or "main")
        groups.setdefault(key, set()).add(row.get("method"))

    needed = set(EXP3_REUSE_METHODS + EXP3_NEW_METHODS)
    return sum(1 for methods in groups.values() if needed <= methods)


def _write_exp3_comparison_summary(dest: Path, rows: list[dict], complete: int, imported: int, new_ok: int, failed: int) -> None:
    lines = [
        "# Exp3 v6 — сравнение",
        "",
        f"Импортировано B5/B6: {imported}. Новых ok: {new_ok}. Упавших: {failed}. Полных групп из пяти методов: {complete}.",
        "",
        "Один seed 200, окно 180 с. Это не оценка межсидовой дисперсии.",
        "",
    ]
    by_group = {}
    for row in rows:
        if row.get("status") != "ok":
            continue

        by_group.setdefault((row.get("scenario"), row.get("n")), []).append(row)

    shown = ["pdr", "stretch_violation_eps0.1", "delay_p95_ms", "control_traffic_bps_per_node", "lost_loop_share"]
    for key in sorted(by_group, key=lambda item: (str(item[0]), int(item[1] or 0))):
        members = sorted(by_group[key], key=lambda r: str(r.get("method")))
        if len({m.get("method") for m in members}) < 2:
            continue

        lines += [f"## {key[0]}", "", "| метод | " + " | ".join(shown) + " |", "|---|---:|" + "---:|" * len(shown)]
        for row in members:
            cells = [_fmt(row.get(name)) for name in shown]
            lines.append(f"| {row.get('method')} | " + " | ".join(cells) + " |")

        lines.append("")

    (dest / "summary.md").write_text("\n".join(lines), encoding="utf-8")


PAPER_METHOD = {
    "B5": "B3",
    "B5_balanced": "B3",
    "B5_P30": "B3",
    "B4": "B2",
    "B6": "B4",
    "B3": "B1",
    "O1": "Orbi.link",
    "O3": "Adaptive Orbi.link",
}


def paper_method_name(method_id: str) -> str:
    base = method_id.split("_th")[0]
    for prefix, paper in PAPER_METHOD.items():
        if base == prefix or base.startswith(prefix + "_"):
            return paper
    return method_id


def import_exp2_legacy(legacy_root: Path, out_dir: Path) -> dict:
    """Import the 96 historical Exp2 rows and 32 aggregates; do not rerun."""
    import hashlib

    legacy_root = Path(legacy_root)
    raw_path = legacy_root / "exp2" / "raw_legacy.jsonl"
    agg_path = legacy_root / "exp2" / "aggregate_legacy.csv"
    manifest_path = legacy_root / "MANIFEST.json"
    if not raw_path.exists() or not agg_path.exists():
        raise ConfigError(f"legacy Exp2 files are missing under {legacy_root}")

    checksums = {}
    if manifest_path.exists():
        expected = read_json(manifest_path).get("sha256") or {}
        for rel, digest in expected.items():
            path = legacy_root / rel
            if not path.exists():
                checksums[rel] = "missing"
                continue

            checksums[rel] = "ok" if hashlib.sha256(path.read_bytes()).hexdigest() == digest else "mismatch"

    rows = [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != 96:
        raise ConfigError(f"expected 96 Exp2 raw rows, got {len(rows)}")

    seen = set()
    tapes = {}
    for row in rows:
        if row.get("status") != "ok" or not row.get("conservation_ok"):
            raise ConfigError(f"legacy row is not a valid ok measurement: {row.get('scenario')} {row.get('method')} s{row.get('seed')}")

        if str(row.get("method", "")).startswith("O2"):
            raise ConfigError("O2 rows must stay out of the scientific Exp2 export")

        key = (row["scenario"], row["method"], int(row["seed"]))
        if key in seen:
            raise ConfigError(f"duplicate legacy row {key}")

        seen.add(key)
        group = (row["scenario"], int(row["seed"]))
        tapes.setdefault(group, set()).add(row.get("tape_hash"))
        row["paper_method"] = paper_method_name(row["method"])
        row["legacy_experiment"] = row.get("experiment")
        row["experiment"] = "exp2"
        row["source_hash"] = row.get("source_hash") or "cb56ba7db8db9f2f"

    mixed = [group for group, hashes in tapes.items() if len(hashes) != 1]
    if mixed:
        raise ConfigError(f"tape_hash differs inside Exp2 groups: {mixed[:4]}")

    aggregates = read_csv(agg_path)
    if len(aggregates) != 32:
        raise ConfigError(f"expected 32 Exp2 aggregate rows, got {len(aggregates)}")

    grouped = {}
    for row in rows:
        grouped.setdefault((row["scenario"], row["method"]), []).append(row)

    for item in aggregates:
        members = grouped.get((item["scenario"], item["method"])) or []
        if len(members) != 3:
            raise ConfigError(f"aggregate {item['scenario']} {item['method']} does not have 3 seeds")

        for metric in ("pdr", "stretch_violation_eps0.1", "delay_p95_ms", "control_traffic_bps_per_node"):
            mean = sum(float(row[metric]) for row in members) / 3.0
            if abs(mean - float(item[f"{metric}_mean"])) > 1e-6 * max(1.0, abs(mean)):
                raise ConfigError(f"aggregate mismatch {item['scenario']} {item['method']} {metric}")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(out_dir / "raw_imported.csv", rows)
    write_csv(out_dir / "aggregate_imported.csv", aggregates)
    write_json(out_dir / "import_manifest.json", {
        "kind": "exp2_legacy_import",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "legacy_root": str(legacy_root),
        "source_hash_legacy": "cb56ba7db8db9f2f",
        "raw_rows": len(rows),
        "aggregate_rows": len(aggregates),
        "o3_revision": "fixed_t3",
        "note": "Historical Adaptive Orbi.link; not the Exp3/Exp4 scaled policy",
        "paper_method": PAPER_METHOD,
        "checksums": checksums,
    })
    return {"failed": 0, "summary_line": f"imported exp2: {len(rows)} raw, {len(aggregates)} aggregates -> {out_dir}"}


def screening_checks(row: dict) -> tuple[list[str], list[str]]:
    """Exp1 invariants: FAIL reasons and WARN notes of one run."""
    fails, warns = [], []
    if row.get("status") != "ok":
        return [f"status={row.get('status')}: {row.get('error')}"], warns

    if not row.get("conservation_ok"):
        fails.append("packet conservation violated")

    if (row.get("stretch_below_one_count") or 0) > 0:
        fails.append(f"stretch < 1 on {row['stretch_below_one_count']} samples")

    if not row.get("generated"):
        fails.append("no packets generated in the measurement window")

    if not row.get("stretch_samples"):
        fails.append("no stretch samples")

    no_failures = not (row.get("isl_failure_intervals") or row.get("sat_failure_intervals"))
    if no_failures and row.get("pdr") is not None and row["pdr"] < 0.95:
        warns.append(f"PDR {row['pdr']:.3f} < 0.95 without failures")

    if row.get("generated") and (row.get("unfinished") or 0) > 0.01 * row["generated"]:
        warns.append(f"{row['unfinished']} unfinished packets after drain")

    if row.get("protocol") not in ("predictive_spf", "oracle") and not row.get("control_traffic_bps"):
        warns.append("no control traffic for a flooding method")

    return fails, warns


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns is None:
        columns = []
        for row in rows:
            for key in row:
                if key not in columns:
                    columns.append(key)

    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([_csv_value(row.get(c)) for c in columns])


def _write_progress(out_root: Path, row: dict) -> None:
    path = Path(out_root) / "progress.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), **row}
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=True) + "\n")
        fh.flush()

    event = row.get("event")
    if event == "heartbeat":
        eta = row.get("eta_s")
        eta_txt = f"{eta:.0f}s" if isinstance(eta, (int, float)) else "NA"
        print(
            f"{row['utc']} heartbeat {row.get('experiment', '')} "
            f"done={row.get('done')}/{row.get('planned')} elapsed={row.get('elapsed_s', 0):.0f}s eta={eta_txt}",
            flush=True,
        )
        return

    print(f"{row['utc']} {event} {row.get('experiment', '')} {row.get('run_id', '')}", flush=True)


class _Heartbeat:
    def __init__(self, out_root: Path, experiment: str, planned: int, jobs: int, on_tick=None) -> None:
        self.out_root = Path(out_root)
        self.experiment = experiment
        self.planned = planned
        self.jobs = jobs
        self.on_tick = on_tick
        self.done = 0
        self._stop = threading.Event()
        self._thread = None
        self._started = time.perf_counter()

    def start(self) -> None:
        if self.planned <= 0:
            return

        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)

    def _loop(self) -> None:
        while not self._stop.wait(60.0):
            elapsed = time.perf_counter() - self._started
            remaining = max(self.planned - self.done, 0)
            eta = (elapsed / self.done * remaining) if self.done else None
            rss = None
            try:
                rss = int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
            except (OSError, IndexError, ValueError):
                rss = None

            _write_progress(self.out_root, {
                "event": "heartbeat",
                "experiment": self.experiment,
                "done": self.done,
                "planned": self.planned,
                "jobs": self.jobs,
                "elapsed_s": elapsed,
                "eta_s": eta,
                "rss_bytes": rss,
            })
            if self.on_tick is not None:
                try:
                    self.on_tick()
                except Exception as exc:
                    _write_progress(self.out_root, {"event": "combine_error", "experiment": self.experiment, "error": str(exc)})


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _advance_search_worker(paths: dict, spec: RunSpec, measure_s: float, series_dir: str) -> dict:
    ctx = Context(Path(paths["configs"]), Path(paths["protocols"]))
    campaign = Campaign(spec.experiment, spec.profile, Path(series_dir).parents[1], Path(paths["configs"]), Path(paths["protocols"]),
                        None, None, None, None, False, 1)
    search = HyperparameterSearch(campaign)
    row, _handle = search._advance_search(spec, measure_s)
    return row


def _worker(paths: dict, spec: RunSpec, run_id: str, out_dir: str, out_root: str) -> dict:
    key = (paths["configs"], paths["protocols"])
    ctx = _WORKER_CONTEXTS.get(key)
    if ctx is None:
        ctx = Context(Path(paths["configs"]), Path(paths["protocols"]))
        _WORKER_CONTEXTS[key] = ctx

    return _execute_run(ctx, spec, run_id, Path(out_dir), Path(out_root))


_WORKER_CONTEXTS: dict = {}


def _execute_run(ctx: Context, spec: RunSpec, run_id: str, series_dir: Path, out_root: Path) -> dict:
    run_dir = series_dir / "runs" / run_id
    log_path = series_dir / "logs" / f"{run_id}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    _write_progress(out_root, {"event": "start", "experiment": spec.experiment, "run_id": run_id,
                               "method": spec.method.method_id, "n": spec.scenario.n, "seed": spec.seed,
                               "phase": spec.phase, "params": spec.method.params})
    with open(log_path, "w", encoding="utf-8") as log:
        log.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} start {run_id}\n")

        # Run, and on any exception keep the traceback and a failed status.
        try:
            out = run_single(ctx, spec)
        except Exception as exc:
            log.write(traceback.format_exc())
            row = _identity_row(spec, None, None, None)
            row.update({"run_id": run_id, "status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            write_json(run_dir / "metrics.json", {"row": row, "na_reasons": {}})
            write_json(run_dir / "status.json", {"status": "failed", "error": row["error"], "wall_s": time.perf_counter() - started})
            return {"run_id": run_id, "status": "failed"}

        # Per-run outputs and the tape summary.
        row = out["row"]
        row["run_id"] = run_id
        row["status"] = "ok"
        tape = out["tape"]
        tape.save(out_root / "tapes")
        inf_metrics = [k for k, v in row.items() if isinstance(v, float) and math.isinf(v)]
        write_json(run_dir / "metrics.json", {"row": row, "inf_metrics": inf_metrics, "na_reasons": out["na_reasons"],
                                              "tape": tape.summary(), "loop_samples": list(out["observer"].loop_samples)})
        write_csv(run_dir / "control.csv", out["control_rows"])
        write_csv(run_dir / "events.csv", out["event_rows"])
        write_csv(run_dir / "timeseries.csv", out["timeseries_rows"])
        write_json(run_dir / "status.json", {"status": "ok", "wall_s": time.perf_counter() - started, "events": row.get("events_processed")})
        log.write(f"ok wall={time.perf_counter() - started:.1f}s events={row.get('events_processed')}\n")

    return {"run_id": run_id, "status": "ok"}


def _identity_row(spec: RunSpec, tape: EventTape | None, windows, period_s) -> dict:
    sc = spec.scenario
    row = {
        "experiment": spec.experiment,
        "profile": spec.profile,
        "phase": spec.phase,
        "scenario": sc.id,
        "series": sc.series,
        "level": sc.level,
        "n": sc.n,
        "method": spec.method.method_id,
        "protocol": spec.method.protocol,
        "method_status": spec.method.status,
        "tuned": spec.method.tuned,
        "protocol_config_id": stable_hash({"protocol": spec.method.protocol, "params": spec.method.params})[:10],
        "seed": spec.seed,
        "radio": sc.radio,
        "dynamic": sc.dynamic,
        "rho": sc.rho,
        "burst_multiplier": sc.burst_multiplier,
        "traffic_profile": sc.traffic_profile,
        "interference_ratio": sc.interference_ratio,
        "background_interference_ratio": sc.background_interference_ratio,
        "interference_rate_per_orbit": sc.interference_rate_per_orbit,
        "isl_failure_rate_per_orbit": sc.isl_failure_rate_per_orbit,
        "sat_failure_rate_per_orbit": sc.sat_failure_rate_per_orbit,
        "orbit_error_rad": sc.orbit_error_rad,
        "buffer_bytes": sc.buffer_bytes,
        "orbital_period_s": period_s,
    }
    if tape is not None:
        row.update({
            "tape_hash": tape.tape_hash,
            "rho": tape.meta["rho"],
            "lambda_node_pkt_s": tape.meta["lambda_node_pkt_s"],
            "tape_offered_load_bps": tape.meta["offered_load_bps"],
            "isl_failure_intervals": int(len(tape.isl_failures)),
            "sat_failure_intervals": int(len(tape.sat_failures)),
            "interference_episodes": int(len(tape.interference)),
        })

    if windows is not None:
        row.update({"warmup_s": windows[0], "measure_s": windows[1], "drain_s": windows[2]})

    return row


def _load_rows(series_dir: Path, ids: list[str]) -> list[dict]:
    rows = []
    for run_id in ids:
        path = series_dir / "runs" / run_id / "metrics.json"
        if not path.exists():
            continue

        data = read_json(path)
        row = data["row"]
        for key in data.get("inf_metrics", ()):
            row[key] = math.inf

        rows.append(row)

    return rows


def _metric_columns(rows: list[dict]) -> list[str]:
    seen = []
    for row in rows:
        for key in row:
            if key not in ID_COLUMNS and key not in seen:
                seen.append(key)

    primary = [k for k in PRIMARY_METRICS if k in seen]
    return primary + [k for k in seen if k not in primary]


def _exp1_pareto_lines(rows: list[dict]) -> list[str]:
    lines = ["## Pareto по сценариям", "",
             "Точка Парето: меньше control, stretch violation и delay p95, больше PDR. Среднее только при трёх seed.",
             ""]
    ok = [r for r in rows if r.get("status") == "ok"]
    by_scenario = {}
    for row in ok:
        by_scenario.setdefault(row.get("scenario"), []).append(row)

    for scenario, members in sorted(by_scenario.items(), key=lambda item: str(item[0])):
        groups = {}
        for row in members:
            groups.setdefault(row.get("method"), []).append(row)

        points = []
        for method, items in groups.items():
            if len({int(r["seed"]) for r in items}) < 3:
                continue

            points.append({
                "method": method,
                "paper": paper_method_name(method),
                "pdr": _mean_of(items, "pdr"),
                "viol": _mean_of(items, "stretch_violation_eps0.1"),
                "delay": _mean_of(items, "delay_p95_ms"),
                "ctrl": _mean_of(items, "control_traffic_bps_per_node"),
            })

        lines += [f"### {scenario}", "",
                  "| метод | статья | PDR | stretch viol | delay p95 | ctrl/node | Парето |",
                  "|---|---|---:|---:|---:|---:|---|"]
        for point in points:
            dominated = False
            for other in points:
                if other is point:
                    continue

                better_or_eq = (
                    (other["ctrl"] or 0) <= (point["ctrl"] or 0)
                    and (other["viol"] or 0) <= (point["viol"] or 0)
                    and (other["delay"] or 0) <= (point["delay"] or 0)
                    and (other["pdr"] or 0) >= (point["pdr"] or 0)
                )
                strictly = (
                    (other["ctrl"] or 0) < (point["ctrl"] or 0)
                    or (other["viol"] or 0) < (point["viol"] or 0)
                    or (other["delay"] or 0) < (point["delay"] or 0)
                    or (other["pdr"] or 0) > (point["pdr"] or 0)
                )
                if better_or_eq and strictly:
                    dominated = True
                    break

            lines.append(
                f"| {point['method']} | {point['paper']} | {_fmt(point['pdr'])} | {_fmt(point['viol'])} | "
                f"{_fmt(point['delay'])} | {_fmt(point['ctrl'])} | {'yes' if not dominated else 'no'} |"
            )

        lines.append("")

    return lines


def _write_stage_report(series_dir: Path) -> None:
    runs_path = series_dir / "runs.csv"
    if not runs_path.exists():
        return

    rows = [r for r in read_csv(runs_path) if r.get("status") == "ok"]
    table = []
    for row in rows:
        table.append({
            "scenario": row.get("scenario"),
            "method": row.get("method"),
            "seed": row.get("seed"),
            "n": row.get("n"),
            "pdr": row.get("pdr"),
            "stretch_violation_eps0.1": row.get("stretch_violation_eps0.1"),
            "delay_p95_ms": row.get("delay_p95_ms"),
            "control_traffic_bps_per_node": row.get("control_traffic_bps_per_node"),
            "lost_loop_share": row.get("lost_loop_share"),
            "t_n_s": row.get("t_n_s"),
            "t_e_mean_s": row.get("t_e_mean_s"),
            "wall_clock_s": row.get("wall_clock_s"),
        })

    write_csv(series_dir / "stage_table.csv", table)
    lines = [
        f"# {series_dir.parent.name} — краткий отчёт",
        "",
        f"Завершённых прогонов: {len(rows)}.",
        "",
        "| scenario | method | seed | PDR | Stretch viol | P95 delay, ms | R_ctrl/node | loop/generated | T_N | T_e mean | wall, s |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in table:
        lines.append(
            f"| {row['scenario']} | {row['method']} | {row['seed']} | {row['pdr']} | {row['stretch_violation_eps0.1']} | "
            f"{row['delay_p95_ms']} | {row['control_traffic_bps_per_node']} | {row['lost_loop_share']} | "
            f"{row['t_n_s']} | {row['t_e_mean_s']} | {row['wall_clock_s']} |"
        )

    lines.append("")
    (series_dir / "stage_report.md").write_text("\n".join(lines), encoding="utf-8")


def _write_summary(series_dir: Path, manifest: dict, rows: list[dict], agg: list[dict], superseded: list[str]) -> None:
    lines = [
        f"# {manifest['experiment']} — {manifest['profile']}",
        "",
        f"Этап: {manifest.get('stage', '')}. {manifest.get('description', '')}",
        "",
        f"Прогонов запланировано: {len(manifest['runs'])}; ok: {sum(1 for r in rows if r.get('status') == 'ok')}; "
        f"failed: {sum(1 for r in rows if r.get('status') == 'failed')}; missing: {sum(1 for r in rows if r.get('status') == 'missing')}.",
        "Окна: warm-up / измерение / drain — см. столбцы warmup_s, measure_s, drain_s в runs.csv.",
    ]
    if manifest.get("untuned"):
        lines.append("**Параметры методов не оптимизированы (нет frozen_protocols.yaml): строки помечены `_untuned`.**")

    if superseded:
        lines.append(f"Каталогов прогонов вне текущего манифеста (другая версия кода/конфига): {len(superseded)}; они не входят в таблицы.")

    if manifest["profile"] == "smoke":
        lines.append("**Профиль smoke: укороченные окна, числа служат только проверкой работоспособности.**")

    lines.append("")

    # Screening verdict for Exp1, from the invariants of every run.
    if manifest["experiment"] == "exp0":
        verdicts = []
        for row in rows:
            fails, warns = screening_checks(row)
            verdicts.append((row, fails, warns))

        overall = "FAIL" if any(f for _, f, _ in verdicts) else "PASS"
        lines += [f"## Скрининг: **{overall}**", "", "| сценарий | метод | вердикт | причины / замечания |", "|---|---|---|---|"]
        for row, fails, warns in verdicts:
            verdict = "FAIL" if fails else ("WARN" if warns else "PASS")
            lines.append(f"| {row.get('scenario')} | {row.get('method')} | {verdict} | {'; '.join(fails + warns)} |")

        lines.append("")

    if manifest["experiment"] == "exp1":
        lines += _exp1_pareto_lines(rows)

    # Main metrics per scenario: stretch, PDR, delay, then control traffic and overhead.
    shown = ["stretch_violation_eps0.1", "stretch_mean", "stretch_p95", "pdr", "delay_mean_ms", "delay_p95_ms",
             "control_traffic_bps", "control_overhead_ratio", "goodput_bps", "topology_jaccard_mean", "convergence100_mean_s"]
    for (phase, scenario), members in _group(agg, ("phase", "scenario")):
        lines += [f"## {scenario} ({phase})", "", "| метод | прогонов | " + " | ".join(shown) + " |", "|---|---:|" + "---:|" * len(shown)]
        for a in members:
            cells = []
            for m in shown:
                value = a.get(f"{m}__mean")
                inf_runs = a.get(f"{m}__inf_runs")
                cells.append(f"{_fmt(value)}" + (f" ({inf_runs} inf)" if inf_runs else ""))

            lines.append(f"| {a['method']} | {a['runs_completed']}/{a['runs_planned']} | " + " | ".join(cells) + " |")

        lines.append("")

    lines += ["Все метрики и знаменатели — в runs.csv и aggregate.csv; NA означает неприменимость, причина в runs/<run_id>/metrics.json (na_reasons).", ""]
    (series_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def _group(rows: list[dict], keys: tuple) -> list:
    groups: dict = {}
    for row in rows:
        groups.setdefault(tuple(row.get(k) for k in keys), []).append(row)

    return sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0]))


def _update_campaign_manifest(out_root: Path, name: str, profile: str, info: dict) -> None:
    path = out_root / "campaign_manifest.json"
    data = read_json(path) if path.exists() else {"experiments": {}}
    entry = data["experiments"].setdefault(name, {}).setdefault(profile, {})
    entry.update(info)
    entry["updated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data["source_hash"] = source_hash()
    write_json(path, data)


def _validate_size(constellation: Constellation, radio: RadioModel, sim_cfg: SimConfig, profile: str) -> tuple[dict, list[dict], list[str], list[str]]:
    spec = constellation.spec
    graph = PotentialGraph.from_constellation(constellation)
    geometry = OrbitalGeometry(graph, constellation, radio, constellation.propagator(), True)
    period = constellation.period_s
    problems = []

    # Terminal rule: every (satellite, terminal) carries at most one candidate ISL.
    usage = constellation.terminal_usage()
    terminal_violations = int((usage > 1).sum())
    if terminal_violations:
        problems.append(f"{terminal_violations} terminal over-assignments")

    # Sampling: one full period, coarser on the smoke profile.
    samples = 12 if profile == "smoke" else int(math.ceil(period / 10.0))
    times = np.linspace(0.0, period * (0.1 if profile == "smoke" else 1.0), samples, endpoint=False)
    data_bits = data_packet_bits(sim_cfg.payload_bytes, sim_cfg.framing_profile)
    forecast = Forecast(graph, geometry, radio, 1.0, data_bits, radio.cfg.processing_delay_s)
    truth = TrueNetwork(graph, geometry, radio, 1.0)
    propagator = constellation.propagator()
    radius = EARTH_RADIUS_M + spec.altitude_m

    rows = []
    prev_up = None
    transitions = 0
    contact_start = {}
    contacts = []
    distances, snrs, rates = [], [], []
    los_violations = nan_count = negative = mismatch = 0
    max_radius_err = 0.0
    connected_samples = 0
    for t in times:
        snap = geometry.snapshot(float(t))
        up = snap.geometric_ok & radio.snr_ok(snap.snr_clear)
        capacity = radio.capacity(snap.snr_clear)

        # Hard errors: LOS on a live edge, NaN, non-positive delay or rate.
        los_violations += int((up & (snap.min_ray_distance < EARTH_RADIUS_M)).sum())
        nan_count += int(np.isnan(snap.distance).sum() + np.isnan(snap.snr_clear).sum())
        w = link_weight(snap.distance, capacity, data_bits, 0.0, radio.cfg.processing_delay_s)
        negative += int(((w <= 0) & up).sum() + ((capacity < 0)).sum())
        max_radius_err = max(max_radius_err, float(np.abs(np.linalg.norm(propagator.positions(float(t)), axis=1) - radius).max()))

        # Forecast equals truth without perturbations.
        forecast.advance(float(t))
        truth.update_geometry(float(t))
        mismatch += sum(1 for a, b in zip(forecast.available, truth.up) if a != b)

        # Contacts and planned switches per physical link.
        link_up = up[0::2] & up[1::2]
        if prev_up is not None:
            flips = np.flatnonzero(link_up != prev_up)
            transitions += flips.size
            for link in flips.tolist():
                if link_up[link]:
                    contact_start[link] = t
                    continue

                # Contacts already open at the first sample are left-censored.
                start = contact_start.pop(link, None)
                if start is not None:
                    contacts.append(t - start)
        else:
            contact_start = {link: None for link in np.flatnonzero(link_up).tolist()}

        prev_up = link_up
        stats = graph_statistics(graph.n, up.tolist(), graph, max_sources=32 if graph.n > 128 else None)
        connected_samples += int(stats["fully_connected"])
        distances.extend(snap.distance[up].tolist())
        snrs.extend((10 * np.log10(np.maximum(snap.snr_clear[up], 1e-30))).tolist())
        rates.extend(capacity[up].tolist())
        rows.append({"n": spec.n, "t_s": round(float(t), 3), **{k: v for k, v in stats.items() if k not in ("degree_hist", "path_definition")},
                     **{f"degree_{k}": v for k, v in stats["degree_hist"].items()}})

    if los_violations:
        problems.append(f"{los_violations} LOS violations on live edges")

    if nan_count:
        problems.append(f"{nan_count} NaN values in geometry/radio")

    if negative:
        problems.append(f"{negative} non-positive delays or negative rates")

    if mismatch:
        problems.append(f"forecast and truth differ on {mismatch} edge-samples without perturbations")

    # Coinciding slots are a physical error. Connectivity gaps are reported apart, as warnings.
    min_separation_m = propagator.min_separation_m()
    if min_separation_m < MIN_SEPARATION_M:
        problems.append(f"satellites approach within {min_separation_m:.3g} m (coincidence, not a keep-out)")

    summary = {
        "n": spec.n,
        "planes": spec.planes,
        "sats_per_plane": spec.sats_per_plane,
        "phasing": spec.phasing,
        "altitude_km": spec.altitude_m / 1e3,
        "inclination_deg": spec.inclination_deg,
        "interplane_max_abs_lat_deg": spec.interplane_max_abs_lat_deg,
        "orbital_period_s": period,
        "samples": len(times),
        "sampled_span_s": float(times[-1]) if len(times) else 0.0,
        "candidate_physical_links": graph.num_links,
        "candidate_directed_edges": graph.num_edges,
        "terminal_violations": terminal_violations,
        "los_violations": los_violations,
        "nan_values": nan_count,
        "nonpositive_delay_or_negative_rate": negative,
        "forecast_truth_mismatch": mismatch,
        "position_radius_error_m_max": max_radius_err,
        "min_separation_m": min_separation_m,
        "degree_mean_avg": float(np.mean([r["degree_mean"] for r in rows])),
        "degree_min_min": int(min(r["degree_min"] for r in rows)),
        "degree_max_max": int(max(r["degree_max"] for r in rows)),
        "physical_links_up_mean": float(np.mean([r["physical_links_up"] for r in rows])),
        "directed_edges_up_mean": float(np.mean([r["directed_edges_up"] for r in rows])),
        "weak_components_max": int(max(r["weak_components"] for r in rows)),
        "strong_components_max": int(max(r["strong_components"] for r in rows)),
        "largest_strong_fraction_min": float(min(r["largest_strong_fraction"] for r in rows)),
        "isolated_fraction_max": float(max(r["isolated_fraction"] for r in rows)),
        "reachable_pair_fraction_min": float(min(r["reachable_pair_fraction"] for r in rows)),
        "fully_connected_time_fraction": connected_samples / len(times),
        "diameter_hops_max": int(max(r["diameter_hops_largest_scc"] for r in rows)),
        "mean_hops_avg": float(np.mean([r["mean_hops_largest_scc"] for r in rows if r["mean_hops_largest_scc"] is not None])),
        "path_stats_sampled": any(r["path_stats_sampled"] for r in rows),
        "range_km_min": min(distances) / 1e3 if distances else None,
        "range_km_median": float(np.median(distances)) / 1e3 if distances else None,
        "range_km_max": max(distances) / 1e3 if distances else None,
        "snr_db_min": min(snrs) if snrs else None,
        "snr_db_median": float(np.median(snrs)) if snrs else None,
        "rate_mbps_min": min(rates) / 1e6 if rates else None,
        "rate_mbps_median": float(np.median(rates)) / 1e6 if rates else None,
        "link_transitions_in_span": transitions,
        "planned_switches_per_period": transitions * period / max(float(times[-1]), 1e-9) if len(times) > 1 else None,
        "contact_duration_s_mean": float(np.mean(contacts)) if contacts else None,
        "contacts_completed": len(contacts),
        "status": "FAIL" if problems else "PASS",
    }
    warnings = []
    if summary["fully_connected_time_fraction"] < 1.0:
        warnings.append(
            f"N={spec.n}: связен {connected_samples} из {len(times)} снимков, минимум достижимых пар "
            f"{summary['reachable_pair_fraction_min']:.3f}. Это предупреждение о схеме, не ошибка физики; "
            f"ни один сценарий не ожидает разделения сети."
        )

    return summary, rows, problems, warnings


def _write_validation_report(path: Path, summaries: list[dict], failures: list[str], warnings: list[str], status: str, profile: str) -> None:
    lines = [
        f"# Диагностика группировок ({profile}): **{status}**",
        "",
        "Синтетические круговые орбиты Walker-delta, замкнутая форма Кеплера в ECI (не TLE/SGP4).",
        "Физические параметры синтетические, не Starlink/OneWeb. Определение путей: направленные",
        "переходы внутри крупнейшей сильно связной компоненты (при N>128 — выборка 32 источников).",
        "",
        "| N | схема | период, с | ср. степень | мин. степень | связн. время | достиж. пары (мин) | диаметр | ср. путь | дальность, км (мед.) | SNR, дБ (мин) | скорость, Мбит/с (мед.) | переключ./период | статус |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for s in summaries:
        lines.append(
            f"| {s['n']} | {s['planes']}x{s['sats_per_plane']} F{s['phasing']} | {s['orbital_period_s']:.0f} | {s['degree_mean_avg']:.2f} | "
            f"{s['degree_min_min']} | {s['fully_connected_time_fraction']:.3f} | {s['reachable_pair_fraction_min']:.3f} | {s['diameter_hops_max']} | "
            f"{s['mean_hops_avg']:.2f} | {_fmt(s['range_km_median'])} | {_fmt(s['snr_db_min'])} | {_fmt(s['rate_mbps_median'])} | "
            f"{_fmt(s['planned_switches_per_period'])} | {s['status']} |"
        )

    lines += ["", "## Физические ошибки", ""]
    lines += [f"- {f}" for f in failures] or ["- нет: LOS, терминалы, NaN, знак задержек/скоростей, совпадение прогноза с истиной и сближение КА в норме."]
    lines += ["", "## Предупреждения о связности", ""]
    lines += [f"- {w}" for w in warnings] or ["- нет."]
    lines += ["", "Подробные ряды — topology_timeseries.csv, сводка — constellations.csv.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def rank_candidate(row: dict, delta: float) -> tuple:
    if not row.get("complete") or row.get("objective_mean") is None or row.get("worst_violation") is None:
        return (2, 1e99, 1e99, str(row.get("candidate", "")))

    if row.get("feasible"):
        return (0, float(row["objective_mean"]), 0.0, str(row.get("candidate", "")))

    excess = float(row["worst_violation"]) - float(delta)
    return (1, excess, float(row["objective_mean"]), str(row.get("candidate", "")))


def _combine_seed_cells(rows: list[dict], constraint: str, objective: str) -> dict:
    by_seed: dict = {}
    for row in rows:
        by_seed.setdefault(row.get("seed"), []).append(row)

    violations = []
    objectives = []
    pdrs = []
    for seed_rows in by_seed.values():
        samples = 0.0
        viol_mass = 0.0
        obj_mass = 0.0
        obj_weight = 0.0
        delivered = 0.0
        generated = 0.0
        missing = False
        for row in seed_rows:
            sample_n = row.get("stretch_samples")
            viol = row.get(constraint)
            obj = row.get(objective)
            measure = row.get("measure_s") or 1.0
            if sample_n is None or viol is None or obj is None:
                missing = True
                break

            samples += float(sample_n)
            viol_mass += float(viol) * float(sample_n)
            obj_mass += float(obj) * float(measure)
            obj_weight += float(measure)
            delivered += float(row.get("delivered") or 0.0)
            generated += float(row.get("generated") or 0.0)

        if missing or samples <= 0.0 or obj_weight <= 0.0:
            return {"violation": None, "objective": None, "pdr": None}

        violations.append(viol_mass / samples)
        objectives.append(obj_mass / obj_weight)
        pdrs.append(delivered / generated if generated else None)

    if not violations:
        return {"violation": None, "objective": None, "pdr": None}

    pdr_vals = [v for v in pdrs if v is not None]
    return {
        "violation": float(np.mean(violations)),
        "objective": float(np.mean(objectives)),
        "pdr": float(np.mean(pdr_vals)) if pdr_vals else None,
    }


def frozen_ready(path: Path, profile: str) -> tuple[bool, str]:
    path = Path(path)
    if not path.exists():
        return False, "frozen file is missing"

    loaded = load_protocols(path)
    if (path.parent / "no_feasible.json").exists():
        return False, "NO_FEASIBLE_CONFIG"

    try:
        if profile != "smoke":
            _require_usable_frozen(loaded, "exp6", profile, source_hash())
    except ConfigError as exc:
        return False, str(exc)

    return True, "ok"


def _require_usable_frozen(protocols: ProtocolSet, name: str, profile: str, current_hash: str) -> None:
    if not protocols.frozen:
        raise ConfigError(f"{name} --profile {profile} needs --protocols <frozen_protocols.yaml>")

    if protocols.smoke_only:
        raise ConfigError(f"{name} --profile {profile} needs a complete frozen file, not a smoke-only or partial one")

    meta = protocols.metadata or {}
    frozen_hash = meta.get("source_hash")
    if frozen_hash and frozen_hash != current_hash:
        raise ConfigError(f"{name}: frozen source_hash {frozen_hash} does not match current {current_hash}")

    if meta.get("kind") == "analytical":
        missing = [mid for mid in ("B3_balanced", "B5_balanced", "O3_precise", "O3_balanced", "O3_economy") if mid not in protocols.methods]
        if missing:
            raise ConfigError(f"{name}: analytical frozen file is missing {missing}")

        return

    if meta.get("kind") == "exp3_fixed":
        missing = [mid for mid in ("B3", "B4", "B5", "B6", "O3") if mid not in protocols.methods]
        if missing:
            raise ConfigError(f"{name}: exp3 freeze is missing {missing}")

        return

    selection = meta.get("selection") or {}
    bad = [fam for fam, item in selection.items() if (item or {}).get("status") != "FEASIBLE"]
    if bad:
        raise ConfigError(f"{name}: frozen file has no feasible winner for {bad}")

    if meta.get("no_feasible"):
        raise ConfigError(f"{name}: Exp6 ended with NO_FEASIBLE_CONFIG")


def _mean_of(rows: list[dict], key: str) -> float | None:
    values = [r.get(key) for r in rows]
    values = [float(v) for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return float(np.mean(values)) if values else None


def _get_path(obj: dict, path: str):
    for part in path.split("."):
        obj = obj[part]

    return obj


def _set_path(obj: dict, path: str, value) -> None:
    parts = path.split(".")
    for part in parts[:-1]:
        obj = obj.setdefault(part, {})

    obj[parts[-1]] = value


def _csv_value(value):
    if value is None:
        return "NA"

    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, float):
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"

        if math.isnan(value):
            return "NA"

        return f"{value:.6g}"

    if isinstance(value, (dict, list, tuple)):
        return str(value)

    return value


def _fmt(value) -> str:
    if value is None:
        return "NA"

    if isinstance(value, float):
        if math.isinf(value):
            return "inf"

        return f"{value:.4g}"

    return str(value)
