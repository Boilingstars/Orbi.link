"""Throughput and memory of short runs on the large shells.

Not part of the default ``pytest`` (see ``testpaths``); run explicitly:

    py -3 -m pytest -q tests/perf -s

Each case prints events per second, wall-clock and peak RSS so the campaign cost
model in ``experiments.py`` (COST_* and BYTES_* constants) can be checked on this machine.
"""

from __future__ import annotations

import time

import pytest

from orbilink.config import ScenarioConfig, load_constellations, load_protocols, load_radio, load_sim
from orbilink.constellation import Constellation
from orbilink.experiments import World, make_tape, simulate
from orbilink.provenance import peak_rss_bytes
from orbilink.rf_channel import RadioModel

from conftest import CONFIGS

MEMORY_LIMIT_BYTES = 4e9


@pytest.mark.parametrize("n", [256, 512, 1024])
@pytest.mark.parametrize("method", ["B3_threshold", "O1", "O2"])
def test_short_run_profile(n, method):
    sim_cfg = load_sim(CONFIGS / "sim.yaml")
    protocols = load_protocols(CONFIGS / "protocols.yaml")
    spec = load_constellations(CONFIGS / "constellations.yaml")[n]
    world = World.orbital(Constellation(spec), RadioModel(load_radio(CONFIGS / "radio_rf.yaml")), True)
    scenario = ScenarioConfig(id=f"perf{n}", n=n, rho=0.3)

    # Two seconds of warm-up, five measured, one of drain.
    tape = make_tape(sim_cfg, world, scenario, 0, 2.0, 7.0, 8.0)
    started = time.perf_counter()
    result = simulate(world, tape, sim_cfg, scenario, protocols.method(method), protocols, (2.0, 5.0, 1.0), 0).result
    wall = time.perf_counter() - started

    # Report the rate the cost model is fitted to, then the hard limits.
    rss = peak_rss_bytes()
    print(f"\nN={n} {method}: {result['events_processed']} events in {wall:.1f} s "
          f"= {result['events_processed'] / wall:,.0f} ev/s, spf mean {result['spf_s_mean']}, peak RSS {rss}")
    assert result["conservation_ok"]
    assert rss is None or rss < MEMORY_LIMIT_BYTES
