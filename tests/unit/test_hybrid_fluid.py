"""Hybrid traffic: probe selection, fluid balance, and the optional C++ step."""

from __future__ import annotations

from dataclasses import replace

import pytest

import orbilink.fluid as fluid
from orbilink.fluid import fluid_step, fluid_step_cpp, require_cpp


def test_fluid_step_matches_the_balance():
    arrived, served, dropped, queue = fluid_step(100.0, 40.0, 10.0, 50.0, 1.0)
    assert arrived == 100.0
    assert served == 40.0
    assert dropped == 20.0
    assert queue == 50.0


def test_cpp_backend_refuses_to_fall_back_when_missing():
    try:
        require_cpp()
    except RuntimeError as exc:
        assert "not built" in str(exc)
        with pytest.raises(RuntimeError):
            fluid_step_cpp(1.0, 1.0, 0.0, 10.0, 1.0)
    else:
        assert fluid_step_cpp(100.0, 40.0, 10.0, 50.0, 1.0) == fluid_step(100.0, 40.0, 10.0, 50.0, 1.0)


def test_full_probe_fraction_matches_packet_run(make_world, run_sim, sim_cfg):
    world = make_world(3, [(0, 1), (1, 2)], 1.0e6)
    packets = [(1.2, 0, 2), (1.4, 0, 1), (1.6, 2, 0)]
    packet = run_sim(world, "B4", packets=packets, windows=(1.0, 2.0, 0.5))
    hybrid_cfg = replace(sim_cfg, traffic_model="hybrid", probe_fraction=1.0)
    hybrid = run_sim(world, "B4", packets=packets, windows=(1.0, 2.0, 0.5), sim=hybrid_cfg)
    assert hybrid.observer.result["delivered"] == packet.observer.result["delivered"]
    assert hybrid.observer.result["events_processed"] == packet.observer.result["events_processed"]


def test_zero_probes_leave_packet_metrics_unavailable(make_world, run_sim, sim_cfg):
    world = make_world(2, [(0, 1)], 1.0e6)
    cfg = replace(sim_cfg, traffic_model="hybrid", probe_fraction=0.0, aggregation_s=0.05)
    sim = run_sim(world, "B4", packets=[(1.1, 0, 1), (1.12, 0, 1), (1.2, 0, 1)], windows=(1.0, 1.0, 0.5), sim=cfg)
    result = sim.observer.result
    assert result["generated"] == 0
    assert result["pdr"] is None
    assert result["fluid_generated_bits"] > 0
    assert result["fluid_delivered_bits"] + result["fluid_lost_bits"] <= result["fluid_generated_bits"] + 1e-6


def test_hybrid_background_uses_the_analytic_step(make_world, run_sim, sim_cfg):
    world = make_world(2, [(0, 1)], 1.0e6)
    cfg = replace(sim_cfg, traffic_model="hybrid", probe_fraction=0.0, aggregation_s=0.05)
    before = fluid.FLUID_STEPS
    run_sim(world, "B4", packets=[(1.10, 0, 1), (1.12, 0, 1), (1.20, 0, 1)], windows=(1.0, 1.0, 0.5), sim=cfg)
    assert fluid.FLUID_STEPS > before


def test_probe_fraction_one_keeps_the_packet_path(make_world, run_sim, sim_cfg):
    world = make_world(2, [(0, 1)], 1.0e6)
    packets = [(1.1, 0, 1), (1.2, 0, 1)]
    packet = run_sim(world, "B4", packets=packets, windows=(1.0, 1.0, 0.5))
    hybrid = run_sim(world, "B4", packets=packets, windows=(1.0, 1.0, 0.5), sim=replace(sim_cfg, traffic_model="hybrid", probe_fraction=1.0))
    assert hybrid.observer.result["generated"] == packet.observer.result["generated"]
    assert hybrid.observer.result["events_processed"] == packet.observer.result["events_processed"]
