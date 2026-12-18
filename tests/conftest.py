"""Shared fixtures: configs, non-physical fixture worlds and a short-run helper.

A fixture world is a ``PotentialGraph(physical=False)`` with fixed link lengths and the
main RF profile, so delays and rates follow the same formulas as the orbital runs.
``StubTraffic`` replaces the Poisson stream with an exact list of packets.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from orbilink.config import ScenarioConfig, load_protocols, load_radio, load_sim
from orbilink.experiments import World, build_simulator, make_tape
from orbilink.rf_channel import RadioModel
from orbilink.topology import FixtureGeometry, PotentialGraph

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


class StubTraffic:
    """Exact ``(time, src, dst)`` packets in one chunk, in the interface of ``TrafficStream``."""

    def __init__(self, packets: list[tuple[float, int, int]]) -> None:
        packets = sorted(packets, key=lambda p: p[0])
        self.times = np.array([p[0] for p in packets], dtype=float)
        self.src = np.array([p[1] for p in packets], dtype=np.int32)
        self.dst = np.array([p[2] for p in packets], dtype=np.int32)
        self.num_chunks = 1 if packets else 0

    def chunk(self, k: int):
        if k >= self.num_chunks:
            return np.zeros(0), np.zeros(0, dtype=np.int32), np.zeros(0, dtype=np.int32)

        return self.times, self.src, self.dst

    def expected_packets(self) -> float:
        return float(self.times.size)

    def definition(self) -> dict:
        return {"stub_packets": self.times.size}


@pytest.fixture(scope="session")
def radio_cfg():
    return load_radio(CONFIGS / "radio_rf.yaml")


@pytest.fixture(scope="session")
def sim_cfg():
    return load_sim(CONFIGS / "sim.yaml")


@pytest.fixture(scope="session")
def protocols():
    return load_protocols(CONFIGS / "protocols.yaml")


@pytest.fixture
def make_world(radio_cfg):
    def build(n: int, pairs: list[tuple[int, int]], distances_m: list[float] | float = 1.0e6) -> World:
        graph = PotentialGraph(n, pairs, physical=False)
        radio = RadioModel(radio_cfg)
        if np.isscalar(distances_m):
            distances_m = [float(distances_m)] * len(pairs)

        return World(graph, radio, FixtureGeometry(graph, list(distances_m), radio), period_s=6000.0)

    return build


@pytest.fixture
def make_sim(sim_cfg, protocols):
    """Build a not yet started simulator on a fixture world."""

    def build(world: World, method_id: str, *, packets=None, isl_failures=None, sat_failures=None, windows=(1.0, 4.0, 1.0),
              seed: int = 0, sim=None, params: dict | None = None, scenario: ScenarioConfig | None = None, protocol_set=None):
        protocol_set = protocol_set or protocols
        cfg = sim or sim_cfg
        scenario = scenario or ScenarioConfig(id="fixture", n=world.graph.n, dynamic=False, rho=0.0)
        warmup, measure, drain = windows

        # Exact packets and failures replace the tape's own when a test gives them.
        tape = make_tape(cfg, world, scenario, seed, warmup, warmup + measure, warmup + measure + drain)
        if packets is not None:
            tape.traffic = StubTraffic(packets)

        if isl_failures is not None:
            tape.isl_failures = np.asarray(isl_failures, dtype=float).reshape(-1, 3)

        if sat_failures is not None:
            tape.sat_failures = np.asarray(sat_failures, dtype=float).reshape(-1, 3)

        # Method parameters may be overridden per test.
        method = protocol_set.method(method_id)
        if params:
            method = replace(method, params={**method.params, **params})

        return build_simulator(world, tape, cfg, scenario, method, protocol_set, windows, seed)

    return build


@pytest.fixture
def run_sim(make_sim):
    """Build and run to the end; return the finished simulator."""

    def run(world: World, method_id: str, **kwargs):
        sim = make_sim(world, method_id, **kwargs)
        sim.run()
        return sim

    return run
