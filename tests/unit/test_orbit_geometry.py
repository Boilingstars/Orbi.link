"""Orbits, the neighbour rule and line of sight."""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from orbilink.config import load_constellations
from orbilink.constellation import LINK_INTER, LINK_INTRA, Constellation
from orbilink.experiments import run_validation
from orbilink.orbit import EARTH_RADIUS_M, MU_EARTH_M3_S2, KeplerPropagator
from orbilink.rf_channel import RadioModel
from orbilink.topology import OrbitalGeometry, PotentialGraph

from conftest import CONFIGS


@pytest.fixture(scope="module")
def specs():
    return load_constellations(CONFIGS / "constellations.yaml")


def test_period_matches_kepler(specs):
    spec = specs[96]
    radius = EARTH_RADIUS_M + spec.altitude_m
    assert Constellation(spec).period_s == pytest.approx(2.0 * math.pi * math.sqrt(radius**3 / MU_EARTH_M3_S2), rel=1e-12)


def test_circular_orbit_keeps_radius_and_returns_after_one_period(specs):
    constellation = Constellation(specs[48])
    prop = constellation.propagator()
    radius = EARTH_RADIUS_M + constellation.spec.altitude_m

    # Radius is constant along the orbit and the state repeats after T.
    for t in (0.0, 123.4, 2000.0):
        assert np.allclose(np.linalg.norm(prop.positions(t), axis=1), radius, rtol=1e-12)

    assert np.allclose(prop.positions(constellation.period_s), prop.positions(0.0), atol=1e-3)


def test_propagation_is_deterministic(specs):
    constellation = Constellation(specs[96])
    assert np.array_equal(constellation.propagator().positions(777.0), constellation.propagator().positions(777.0))


def test_intra_plane_distance_is_the_chord(specs):
    spec = specs[96]
    constellation = Constellation(spec)
    radius = EARTH_RADIUS_M + spec.altitude_m
    chord = 2.0 * radius * math.sin(math.pi / spec.sats_per_plane)
    pos = constellation.propagator().positions(0.0)

    # Every in-plane neighbour pair sits one slot apart on the same circle.
    for link in constellation.links:
        if link.kind == LINK_INTRA:
            assert np.linalg.norm(pos[link.u] - pos[link.v]) == pytest.approx(chord, rel=1e-9)


@pytest.mark.parametrize("n", [16, 48, 64, 96, 128, 256, 512])
def test_neighbour_rule_is_mutual_and_bounded(specs, n):
    constellation = Constellation(specs[n])
    graph = PotentialGraph.from_constellation(constellation)

    # Each directed edge has its reverse, no self-links, at most four neighbours.
    for e in range(graph.num_edges):
        assert graph.edge(graph.head[e], graph.tail[e]) == e ^ 1
        assert graph.tail[e] != graph.head[e]

    assert max(len(out) for out in graph.out_edges) <= 4
    assert int((constellation.terminal_usage() > 1).sum()) == 0
    assert len({(min(l.u, l.v), max(l.u, l.v)) for l in constellation.links}) == len(constellation.links)


def test_inter_plane_links_join_adjacent_planes(specs):
    constellation = Constellation(specs[96])
    planes = constellation.planes
    for link in constellation.links:
        if link.kind == LINK_INTER:
            gap = (constellation.plane_of(link.v) - constellation.plane_of(link.u)) % planes
            assert gap in (1, planes - 1)


def test_line_of_sight_tangent_and_blocked(radio_cfg):
    clear = EARTH_RADIUS_M + radio_cfg.los_margin_m
    half = 2.0e6

    # Closest approach exactly at the grazing radius is visible, one metre lower is not.
    assert _two_satellites(radio_cfg, [(-half, clear, 0.0), (half, clear, 0.0)]).los_ok.all()
    assert not _two_satellites(radio_cfg, [(-half, clear - 1.0, 0.0), (half, clear - 1.0, 0.0)]).los_ok.any()

    # A ray through the Earth centre is blocked.
    r = EARTH_RADIUS_M + 800e3
    assert not _two_satellites(radio_cfg, [(-r, 0.0, 0.0), (r, 0.0, 0.0)]).los_ok.any()


def test_out_of_range_link_is_unavailable(radio_cfg):
    r = EARTH_RADIUS_M + 2.0e6
    far = radio_cfg.max_range_m * 1.01
    snap = _two_satellites(radio_cfg, [(0.0, r, 0.0), (far, r, 0.0)])
    assert not snap.range_ok.any()
    assert not snap.geometric_ok.any()


def test_validation_report_passes_for_smallest_shell(tmp_path):
    result = run_validation(profile="smoke", sizes=[16], out_root=tmp_path)
    assert result["status"] == "PASS", result["failures"]
    reports = list((tmp_path / "runs").glob("validate_smoke_*/validation/smoke/report.md"))
    assert len(reports) == 1


def test_sgp4_adapter_returns_leo_radius():
    pytest.importorskip("sgp4")
    from orbilink.orbit import Sgp4Propagator

    tle = (
        "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9005",
        "2 25544  51.6416 247.4627 0006703 130.5360 325.0288 15.50000000 00000",
    )
    radius = np.linalg.norm(Sgp4Propagator([tle]).positions(60.0)[0])
    assert 6.6e6 < radius < 6.9e6


def test_kepler_offset_shifts_argument_of_latitude(specs):
    constellation = Constellation(specs[16])
    shifted = KeplerPropagator(constellation.orbits, np.full(16, 1e-3))
    base = constellation.propagator()
    assert not np.allclose(shifted.positions(0.0), base.positions(0.0))
    assert np.allclose(np.linalg.norm(shifted.positions(0.0), axis=1), np.linalg.norm(base.positions(0.0), axis=1))


class _FixedPositions:
    def __init__(self, positions) -> None:
        self.pos = np.asarray(positions, dtype=float)

    def positions(self, t):
        return self.pos

    def latitudes(self, t):
        return np.zeros(len(self.pos))

    def velocities(self, t):
        return np.zeros_like(self.pos)


def _two_satellites(radio_cfg, positions):
    graph = PotentialGraph(2, [(0, 1)], kinds=[LINK_INTRA])
    constellation = SimpleNamespace(spec=SimpleNamespace(interplane_max_abs_lat_deg=90.0))
    return OrbitalGeometry(graph, constellation, RadioModel(radio_cfg), _FixedPositions(positions), True).snapshot(0.0)
