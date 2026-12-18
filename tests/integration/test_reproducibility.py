"""Same seed, same run; one tape for every method; no hidden access to the true graph."""

from __future__ import annotations

import numpy as np
import pytest

from orbilink.config import ScenarioConfig
from orbilink.experiments import make_tape
from orbilink.node import NodeView, OracleView

SQUARE = [(0, 1), (1, 3), (0, 2), (2, 3)]
VOLATILE = ("wall_clock_s", "peak_rss_bytes", "forecast_single_node_s")
TIMINGS = ("spf_s_", "lsdb_update_s_", "forecast_step_s_", "threshold_update_s_")


def test_same_seed_gives_identical_metrics(make_world, run_sim):
    world = make_world(4, SQUARE, [1e6, 2e6, 1.5e6, 1e6])
    scenario = ScenarioConfig(id="repro", n=4, dynamic=False, rho=0.2, isl_failure_rate_per_orbit=1000.0, isl_failure_duration_frac=0.0005)
    a = run_sim(world, "O1", scenario=scenario, seed=3).observer
    b = run_sim(world, "O1", scenario=scenario, seed=3).observer
    assert _stable(a.result) == _stable(b.result)
    assert a.event_rows == b.event_rows


def test_tape_is_shared_by_all_methods(make_world, sim_cfg):
    world = make_world(4, SQUARE, 1e6)
    scenario = ScenarioConfig(id="tape", n=4, dynamic=False, rho=0.3, isl_failure_rate_per_orbit=20.0)
    first = make_tape(sim_cfg, world, scenario, 7, 1.0, 5.0, 6.0)
    again = make_tape(sim_cfg, world, scenario, 7, 1.0, 5.0, 6.0)
    other = make_tape(sim_cfg, world, scenario, 8, 1.0, 5.0, 6.0)
    assert first.tape_hash == again.tape_hash
    assert first.tape_hash != other.tape_hash
    for x, y in zip(first.traffic.chunk(0), again.traffic.chunk(0)):
        assert np.array_equal(x, y)


@pytest.mark.parametrize("method", ["B3_threshold", "O1", "B7"])
def test_methods_see_the_same_offered_traffic(make_world, run_sim, method):
    world = make_world(4, SQUARE, 1e6)
    scenario = ScenarioConfig(id="same", n=4, dynamic=False, rho=0.2)
    reference = run_sim(world, "B4", scenario=scenario, seed=5).observer.result
    result = run_sim(world, method, scenario=scenario, seed=5).observer.result
    assert result["generated"] == reference["generated"]
    assert result["offered_load_bps"] == reference["offered_load_bps"]


def test_node_view_refuses_remote_link_state(make_world, make_sim):
    world = make_world(4, SQUARE, 1e6)
    sim = make_sim(world, "O1")
    sim.start()
    view = sim.views[0]
    remote = world.graph.edge(1, 3)
    for read in (view.local_up, view.measured_weight, view.queue_bits):
        with pytest.raises(PermissionError):
            read(remote)

    with pytest.raises(PermissionError):
        view.send_control(remote, None)

    # The plain view has no handle on the true graph; only the Oracle's does.
    assert type(view) is NodeView
    assert not any(hasattr(view, name) for name in ("truth", "true_up", "true_weight"))
    assert hasattr(OracleView, "true_up")


def test_perfect_information_gives_the_oracle_route(make_world, run_sim):
    world = make_world(4, SQUARE, [1e6, 2e6, 1.5e6, 1e6])

    # Static graph, no payload, no errors: every method's tree equals the Oracle's.
    oracle = run_sim(world, "B7", windows=(1.0, 2.0, 0.0))
    trees = {s: oracle.protocols[s].planned_tree().first_edge for s in range(4)}
    for method in ("B3_threshold", "B4", "B5", "O1", "O2"):
        sim = run_sim(world, method, windows=(1.0, 2.0, 0.0))
        for s in range(4):
            assert sim.protocols[s].planned_tree().first_edge == trees[s], (method, s)


def _stable(result: dict) -> dict:
    # Wall-clock timings differ between two identical runs; everything else must not.
    return {k: v for k, v in result.items() if k not in VOLATILE and not (k.startswith(TIMINGS) and not k.endswith("_count"))}
