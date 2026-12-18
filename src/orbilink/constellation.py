"""Walker-delta catalog and the agreed ISL neighbour rule.

Node ``i = plane * sats_per_plane + slot``. Every satellite carries four terminals:
FORE and AFT for the in-plane ring, RIGHT and LEFT for the adjacent planes. A link
always occupies one terminal at each end, so the rule is mutual by construction and
no satellite can exceed four physical neighbours. The seam between the last and
the first plane is closed with the Walker phase offset.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from orbilink.config import ConstellationSpec
from orbilink.orbit import EARTH_RADIUS_M, CircularOrbit, KeplerPropagator

TERMINAL_FORE = 0
TERMINAL_AFT = 1
TERMINAL_RIGHT = 2
TERMINAL_LEFT = 3

LINK_INTRA = 0
LINK_INTER = 1


@dataclass(frozen=True)
class CandidateLink:
    u: int
    v: int
    kind: int
    terminal_u: int
    terminal_v: int


class Constellation:
    """Synthetic Walker-delta shell: orbital catalog plus the candidate ISL list."""

    def __init__(self, spec: ConstellationSpec) -> None:
        self.spec = spec
        self.n = spec.n
        self.planes = spec.planes
        self.sats_per_plane = spec.sats_per_plane
        self.orbits = self._build_orbits()
        self.links = self._build_candidate_links()

    def propagator(self, arg_lat_offset_rad: np.ndarray | None = None) -> KeplerPropagator:
        return KeplerPropagator(self.orbits, arg_lat_offset_rad)

    @property
    def period_s(self) -> float:
        return float(self.propagator().periods()[0])

    def plane_of(self, node: int) -> int:
        return node // self.sats_per_plane

    def slot_of(self, node: int) -> int:
        return node % self.sats_per_plane

    def terminal_usage(self) -> np.ndarray:
        # Count links per (node, terminal); the rule must keep every cell <= 1.
        usage = np.zeros((self.n, 4), dtype=int)
        for link in self.links:
            usage[link.u, link.terminal_u] += 1
            usage[link.v, link.terminal_v] += 1

        return usage

    def _build_orbits(self) -> list[CircularOrbit]:
        spec = self.spec
        radius = EARTH_RADIUS_M + spec.altitude_m
        inclination = math.radians(spec.inclination_deg)

        # Walker delta i:T/P/F: RAAN spread over 360 deg, phase step 2*pi*F/T.
        orbits = []
        for plane in range(spec.planes):
            raan = 2.0 * math.pi * plane / spec.planes
            for slot in range(spec.sats_per_plane):
                u0 = 2.0 * math.pi * slot / spec.sats_per_plane + 2.0 * math.pi * spec.phasing * plane / spec.n
                orbits.append(CircularOrbit(radius, inclination, raan, u0))

        return orbits

    def _build_candidate_links(self) -> list[CandidateLink]:
        planes, per_plane = self.planes, self.sats_per_plane
        links: dict[tuple[int, int], CandidateLink] = {}

        # In-plane ring: FORE of slot s meets AFT of slot s+1.
        if per_plane >= 2:
            for plane in range(planes):
                ring = per_plane if per_plane > 2 else 1
                for slot in range(ring):
                    u = self._node(plane, slot)
                    v = self._node(plane, (slot + 1) % per_plane)
                    _add_link(links, u, v, LINK_INTRA, TERMINAL_FORE, TERMINAL_AFT)

        # Adjacent planes: RIGHT of plane p meets LEFT of plane p+1, seam shifted by F slots.
        if planes >= 2 and self.spec.terminals_per_sat >= 3:
            for plane in range(planes):
                if plane == planes - 1 and planes == 2 and self.spec.phasing == 0:
                    continue

                next_plane = (plane + 1) % planes
                shift = self.spec.phasing if next_plane == 0 else 0
                for slot in range(per_plane):
                    u = self._node(plane, slot)
                    v = self._node(next_plane, (slot + shift) % per_plane)
                    _add_link(links, u, v, LINK_INTER, TERMINAL_RIGHT, TERMINAL_LEFT)

        return [links[key] for key in sorted(links)]

    def _node(self, plane: int, slot: int) -> int:
        return plane * self.sats_per_plane + slot


def _add_link(links: dict, u: int, v: int, kind: int, terminal_u: int, terminal_v: int) -> None:
    key = (min(u, v), max(u, v))
    if key in links or u == v:
        return

    links[key] = CandidateLink(u, v, kind, terminal_u, terminal_v)
