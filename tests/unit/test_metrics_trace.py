"""Metric definitions on short known traces."""

from __future__ import annotations

import json
import math
from dataclasses import replace

import numpy as np
import pytest

from orbilink.metrics import Reservoir, aggregate
from orbilink.provenance import to_jsonable

CHAIN = [(0, 1), (1, 2)]
SQUARE = [(0, 1), (1, 3), (0, 2), (2, 3)]


def test_pdr_plr_and_unfinished(make_world, run_sim):
    world = make_world(2, [(0, 1)], 1.0e6)

    # Delivered, born outside the cohort, and still in flight at the end of the run.
    packets = [(1.5, 0, 1), (0.5, 0, 1), (4.999, 0, 1)]
    sim = run_sim(world, "B7", packets=packets, windows=(1.0, 4.0, 0.0))
    r = sim.observer.result
    assert (r["generated"], r["delivered"], r["lost"], r["unfinished"]) == (2, 1, 0, 1)
    assert r["pdr"] == 0.5
    assert r["plr"] == 0.0


def test_jitter_is_consecutive_delay_difference_per_flow(make_world, run_sim):
    world = make_world(2, [(0, 1)], 1.0e6)
    sim = run_sim(world, "B7", packets=[(1.5, 0, 1), (1.5, 0, 1), (2.5, 0, 1)])
    ser = sim.data_bits / sim.truth.capacity[0]

    # Delays base, base + ser, base: two consecutive differences of one serialization.
    assert sim.observer.result["jitter_pairs"] == 2
    assert sim.observer.result["jitter_ms"] == pytest.approx(1e3 * ser, rel=1e-9)


def test_oracle_stretch_is_one_on_static_graph(make_world, run_sim):
    world = make_world(4, SQUARE, [1e6, 2e6, 1.5e6, 1e6])
    sim = run_sim(world, "B7", windows=(1.0, 10.0, 0.5))
    r = sim.observer.result
    assert r["stretch_samples"] > 0
    assert r["stretch_mean"] == pytest.approx(1.0)
    assert r["stretch_inf_count"] == 0


def test_route_over_dead_link_has_infinite_stretch(make_world, run_sim, sim_cfg):
    world = make_world(4, SQUARE, 1e6)

    # B4 never learns a remote failure; 0 -> 3 keeps the tie-winning path over dead 1 -> 3.
    slow = replace(sim_cfg, detect_down_delay_s=100.0)
    sim = run_sim(world, "B4", isl_failures=[(0.5, 50.0, 1)], sim=slow, windows=(1.0, 10.0, 0.5))
    r = sim.observer.result
    assert r["stretch_inf_count"] > 0
    assert math.isinf(r["stretch_mean"])


def test_pairs_without_true_path_leave_the_denominator(make_world, run_sim):
    world = make_world(3, CHAIN, 1e6)
    sim = run_sim(world, "B7", isl_failures=[(0.0, 50.0, 1)], windows=(1.0, 10.0, 0.5))
    r = sim.observer.result

    # Node 2 is cut off: 4 of the 6 ordered pairs have no true path at each snapshot.
    snapshots = sim.observer.snapshots
    assert r["stretch_unreachable_pairs"] == 4 * snapshots
    assert r["stretch_samples"] == 2 * snapshots
    assert r["stretch_mean"] == pytest.approx(1.0)


def test_control_bits_are_counted_on_every_hop(make_world, run_sim):
    world = make_world(3, CHAIN, 1e6)
    sim = run_sim(world, "B3_threshold", windows=(0.0, 1.0, 0.5))
    obs = sim.observer

    # Every LSA crosses both links, every copy is acknowledged on the reverse edge.
    assert all(bits > 0 for bits in obs.edge_control_bits)
    assert obs.tx_count["lsa"] == 3 * 2
    assert obs.tx_count["ack"] == 3 * 2


def test_convergence_is_na_without_unplanned_change(make_world, run_sim):
    world = make_world(2, [(0, 1)], 1e6)
    sim = run_sim(world, "O1")
    assert sim.observer.result["convergence100_mean_s"] is None
    assert sim.observer.na_reasons["convergence100_mean_s"] == "no_unplanned_change_in_window"


def test_convergence_waits_for_remote_nodes(make_world, run_sim):
    world = make_world(3, CHAIN, 1e6)
    sim = run_sim(world, "O1", isl_failures=[(2.0, 4.0, 1)], windows=(1.0, 6.0, 0.5))
    edge = sim.graph.edge(1, 2)
    rows = [r for r in sim.observer.event_rows if r["row_type"] == "convergence" and r["element"] == edge]
    down = next(r for r in rows if r["change"] == "down")

    # Owner 1 learns after the alarm, node 0 only after the flood reaches it.
    assert down["detection_latency_s"] == pytest.approx(sim.cfg.detect_down_delay_s)
    assert down["conv100_s"] > down["detection_latency_s"]


def test_reservoir_is_exact_below_capacity_and_bounded_above():
    small = Reservoir(100, seed=1)
    small.add_many(np.arange(50.0))
    assert small.quantile(50) == pytest.approx(np.percentile(np.arange(50.0), 50))

    big = Reservoir(100, seed=1)
    big.add_many(np.arange(10_000.0))
    big.add(10_000.0)
    assert big.count == 10_001
    assert big.filled == 100
    assert big.mean() == pytest.approx(5000.0)
    assert big.maximum == 10_000.0


def test_aggregate_confidence_interval_and_inf_runs():
    rows = [{"status": "ok", "m": "x", "v": v} for v in (1.0, 2.0, 3.0)]
    agg = aggregate(rows, ["m"], ["v"])[0]
    assert agg["v__mean"] == 2.0
    assert agg["v__ci95_low"] == pytest.approx(2.0 - 4.302652729911275 * 1.0 / math.sqrt(3), rel=1e-4)

    rows.append({"status": "ok", "m": "x", "v": math.inf})
    agg = aggregate(rows, ["m"], ["v"])[0]
    assert agg["v__inf_runs"] == 1
    assert "v__ci95_low" not in agg


def test_json_has_no_nan_or_inf():
    text = json.dumps(to_jsonable({"a": math.inf, "b": float("nan"), "c": [1.0, -math.inf]}), allow_nan=False)
    assert "Infinity" not in text
