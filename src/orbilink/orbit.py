"""Orbit propagation in one Earth-centred inertial frame.

``KeplerPropagator`` moves synthetic circular orbits in closed form: two-body
motion, no J2, no drag, no third bodies. On a circular orbit the closed form is
exact for that model, so there is no integration error at any sample time.
It is valid for synthetic Walker shells only and is not TLE or SGP4.

``Sgp4Propagator`` is an adapter for real TLE sets through the optional ``sgp4``
package. It returns TEME coordinates; the two frames are not mixed in one run.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

MU_EARTH_M3_S2 = 3.986004418e14
EARTH_RADIUS_M = 6_371_000.0
SPEED_OF_LIGHT_M_S = 299_792_458.0


@dataclass(frozen=True)
class CircularOrbit:
    radius_m: float
    inclination_rad: float
    raan_rad: float
    arg_lat0_rad: float


class KeplerPropagator:
    """Closed-form circular two-body propagation for a whole catalog."""

    def __init__(self, orbits: list[CircularOrbit], arg_lat_offset_rad: np.ndarray | None = None) -> None:
        self.radius = np.array([o.radius_m for o in orbits], dtype=float)
        self.inclination = np.array([o.inclination_rad for o in orbits], dtype=float)
        self.raan = np.array([o.raan_rad for o in orbits], dtype=float)
        self.arg_lat0 = np.array([o.arg_lat0_rad for o in orbits], dtype=float)
        self.mean_motion = np.sqrt(MU_EARTH_M3_S2 / self.radius**3)

        # A reproducible true-vs-catalog error shifts the argument of latitude.
        if arg_lat_offset_rad is not None:
            self.arg_lat0 = self.arg_lat0 + np.asarray(arg_lat_offset_rad, dtype=float)

        self._cos_i = np.cos(self.inclination)
        self._sin_i = np.sin(self.inclination)
        self._cos_raan = np.cos(self.raan)
        self._sin_raan = np.sin(self.raan)

    @property
    def size(self) -> int:
        return int(self.radius.size)

    def positions(self, t: float) -> np.ndarray:
        cached = self._cache_get("pos", t)
        if cached is not None:
            return cached

        cos_u, sin_u = self._arg_lat_trig(t)

        # Rotate the in-plane position by inclination and RAAN.
        x = self.radius * (self._cos_raan * cos_u - self._sin_raan * sin_u * self._cos_i)
        y = self.radius * (self._sin_raan * cos_u + self._cos_raan * sin_u * self._cos_i)
        z = self.radius * (sin_u * self._sin_i)
        pos = np.column_stack((x, y, z))
        self._cache_put("pos", t, pos)
        return pos

    def velocities(self, t: float) -> np.ndarray:
        cached = self._cache_get("vel", t)
        if cached is not None:
            return cached

        cos_u, sin_u = self._arg_lat_trig(t)

        # Derivative of the position with respect to u, times du/dt.
        speed = self.radius * self.mean_motion
        vx = speed * (-self._cos_raan * sin_u - self._sin_raan * cos_u * self._cos_i)
        vy = speed * (-self._sin_raan * sin_u + self._cos_raan * cos_u * self._cos_i)
        vz = speed * (cos_u * self._sin_i)
        vel = np.column_stack((vx, vy, vz))
        self._cache_put("vel", t, vel)
        return vel

    def latitudes(self, t: float) -> np.ndarray:
        cached = self._cache_get("lat", t)
        if cached is not None:
            return cached

        _, sin_u = self._arg_lat_trig(t)
        lat = np.arcsin(np.clip(sin_u * self._sin_i, -1.0, 1.0))
        self._cache_put("lat", t, lat)
        return lat

    def periods(self) -> np.ndarray:
        return 2.0 * math.pi / self.mean_motion

    def min_separation_m(self) -> float:
        """Closest approach of any pair over a period.

        Equal-period circular motion gives ``|A cos nt + B sin nt|`` with a closed-form
        minimum. This catches slots that land on top of each other; it is not a
        flight-safety keep-out.
        """
        pos = self.positions(0.0)
        along = self.velocities(0.0) / self.mean_motion[0]
        diff_a = pos[:, None, :] - pos[None, :, :]
        diff_b = along[:, None, :] - along[None, :, :]
        aa = np.einsum("ijk,ijk->ij", diff_a, diff_a)
        bb = np.einsum("ijk,ijk->ij", diff_b, diff_b)
        ab = np.einsum("ijk,ijk->ij", diff_a, diff_b)

        # Minimum over one period of |A cos + B sin|^2.
        minsq = 0.5 * (aa + bb) - np.hypot(0.5 * (aa - bb), ab)
        n = pos.shape[0]
        minsq = minsq[np.triu_indices(n, 1)]
        return float(np.sqrt(max(0.0, float(minsq.min()))))

    def _arg_lat_trig(self, t: float) -> tuple[np.ndarray, np.ndarray]:
        u = self.arg_lat0 + self.mean_motion * float(t)
        return np.cos(u), np.sin(u)

    def _cache_get(self, kind: str, t: float):
        cache = getattr(self, "_step_cache", None)
        if cache is None:
            return None

        return cache.get((kind, float(t)))

    def _cache_put(self, kind: str, t: float, value: np.ndarray) -> None:
        cache = getattr(self, "_step_cache", None)
        if cache is None:
            self._step_cache = cache = {}

        # One orbit at 1 s stays far below the process memory budget.
        if len(cache) > 24000:
            cache.clear()

        cache[(kind, float(t))] = value


class Sgp4Propagator:
    """TLE adapter over the optional ``sgp4`` package; positions in TEME, metres."""

    def __init__(self, tle_pairs: list[tuple[str, str]], epoch_jd: float | None = None) -> None:
        from sgp4.api import Satrec

        self.sats = [Satrec.twoline2rv(l1, l2) for l1, l2 in tle_pairs]
        self.epoch_jd = epoch_jd if epoch_jd is not None else self.sats[0].jdsatepoch + self.sats[0].jdsatepochF

    @property
    def size(self) -> int:
        return len(self.sats)

    def positions(self, t: float) -> np.ndarray:
        return self._state(t)[0]

    def velocities(self, t: float) -> np.ndarray:
        return self._state(t)[1]

    def latitudes(self, t: float) -> np.ndarray:
        r = self.positions(t)
        return np.arcsin(r[:, 2] / np.linalg.norm(r, axis=1))

    def _state(self, t: float) -> tuple[np.ndarray, np.ndarray]:
        jd = self.epoch_jd + t / 86400.0
        jd_int, jd_frac = math.floor(jd), jd - math.floor(jd)

        # Propagate every satellite and fail loudly on an SGP4 error code.
        pos = np.empty((self.size, 3))
        vel = np.empty((self.size, 3))
        for i, sat in enumerate(self.sats):
            err, r_km, v_km_s = sat.sgp4(jd_int, jd_frac)
            if err != 0:
                raise RuntimeError(f"SGP4 error {err} for satellite {i}")

            pos[i] = np.array(r_km) * 1e3
            vel[i] = np.array(v_km_s) * 1e3

        return pos, vel


def orbital_period_s(altitude_m: float) -> float:
    radius = EARTH_RADIUS_M + altitude_m
    return 2.0 * math.pi * math.sqrt(radius**3 / MU_EARTH_M3_S2)
