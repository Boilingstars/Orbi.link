"""Methods that must differ do differ, and equivalent settings give identical runs."""

from __future__ import annotations

from dataclasses import replace

import pytest

from orbilink.config import ScenarioConfig, load_constellations
from orbilink.constellation import Constellation
from orbilink.experiments import World, make_tape, simulate
from orbilink.rf_channel import RadioModel

from conftest import CONFIGS

SQUARE = [(0, 1), (1, 3), (0, 2), (2, 3)]
ZERO_ADAPTIVE = {"kind": "adaptive", "theta0_s": 0.001, "alpha": 0.0, "beta": 0.0, "gamma": 0.0,
                 "theta_min_s": 0.0, "theta_max_s": 0.03, "feature_interval_s": 1.0, "ema_tau_s": 5.0}


def test_min_hop_and_distance_spf_pick_different_routes(make_world, run_sim):
    # Three short hops against one long direct link.
    world = make_world(4, [(0, 1), (1, 2), (2, 3), (0, 3)], [1e5, 1e5, 1e5, 5e6])
    b1 = run_sim(world, "B1", windows=(1.0, 1.0, 0.0))
    b2 = run_sim(world, "B2", windows=(1.0, 1.0, 0.0))
    assert b1.protocols[0].next_hop(3) == world.graph.edge(0, 3)
    assert b2.protocols[0].next_hop(3) == world.graph.edge(0, 1)


def test_fast_detection_of_b8_beats_b5(make_world, run_sim):
    world = make_world(3, [(0, 1), (1, 2)], 1e6)
    latency = {}

    # Only the loss falls inside the window; recovery detection is the same for both.
    for method in ("B5", "B8"):
        sim = run_sim(world, method, isl_failures=[(2.0, 4.0, 1)], windows=(1.0, 2.5, 0.5))
        latency[method] = sim.observer.result["detection_latency_mean_s"]

    assert latency["B8"] == pytest.approx(0.05)
    assert latency["B5"] == pytest.approx(0.3)


def test_orbilink_learns_remote_failure_and_forecast_only_does_not(make_world, make_sim):
    world = make_world(4, SQUARE, 1e6)
    dead = world.graph.edge(1, 3)
    known = {}
    for method in ("O1", "B4"):
        sim = make_sim(world, method, isl_failures=[(2.0, 9.0, 1)], windows=(1.0, 8.0, 0.5))
        sim.start()
        sim.advance(until=3.0)
        known[method] = sim.protocols[0].estimate(dead) is None

    assert known == {"O1": True, "B4": False}


def test_adaptive_with_zero_coefficients_equals_fixed(make_world, run_sim):
    world = make_world(4, SQUARE, [1e6, 2e6, 1.5e6, 1e6])
    scenario = ScenarioConfig(id="equiv", n=4, dynamic=False, rho=0.4)
    fixed = run_sim(world, "O1", scenario=scenario, seed=2, isl_failures=[(2.0, 3.0, 2)]).observer
    adaptive = run_sim(world, "O2", scenario=scenario, seed=2, isl_failures=[(2.0, 3.0, 2)], params={"threshold": ZERO_ADAPTIVE}).observer
    for key in ("delivered", "control_traffic_bps", "delay_mean_ms", "stretch_mean", "updates_initiated_per_s"):
        assert fixed.result[key] == adaptive.result[key], key

    assert dict(fixed.tx_count) == dict(adaptive.tx_count)


def test_orbit_step_refinement_keeps_results(sim_cfg, protocols, radio_cfg):
    spec = load_constellations(CONFIGS / "constellations.yaml")[16]
    world = World.orbital(Constellation(spec), RadioModel(radio_cfg), True)
    scenario = ScenarioConfig(id="step", n=16, rho=0.1)
    results = {}
    for step in (1.0, 0.5):
        cfg = replace(sim_cfg, orbit_step_s=step)
        tape = make_tape(cfg, world, scenario, 0, 2.0, 22.0, 23.0)
        results[step] = simulate(world, tape, cfg, scenario, protocols.method("B7"), protocols, (2.0, 20.0, 1.0), 0).result

    # Halving the geometry step moves delay by well under one per cent on this shell.
    assert results[0.5]["generated"] == results[1.0]["generated"]
    assert abs(results[0.5]["pdr"] - results[1.0]["pdr"]) <= 0.01
    assert results[0.5]["delay_mean_ms"] == pytest.approx(results[1.0]["delay_mean_ms"], rel=0.01)
