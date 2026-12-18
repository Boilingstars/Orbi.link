"""RF-ISL link budget: SNR/SINR, rate and the radio part of availability.

All quantities are linear inside this module. Free-space budget:

    gamma = P_t G_t G_r / (P_n L_s) * (c / (4 pi nu d))^2,   P_n = k_B T_s B

T_s already contains the receiver noise figure, so the figure is not applied twice.
With interference I the actual value is gamma = P_r / (P_n + I); the forecast never
sees I. Rate is eta * B * log2(1 + gamma), an engineering model and not a modem
specification, optionally capped by the hardware rate. The ``nominal_capped`` profile
replaces the Shannon rate by a fixed nominal rate whenever SNR >= gamma_min.
The parameters are synthetic and are not Starlink or OneWeb characteristics.
"""

from __future__ import annotations

import math

import numpy as np

from orbilink.config import RadioConfig
from orbilink.orbit import SPEED_OF_LIGHT_M_S


class RadioModel:
    def __init__(self, cfg: RadioConfig) -> None:
        self.cfg = cfg
        self.noise_power_w = cfg.noise_power_w
        self.snr_min = cfg.snr_min
        wavelength = SPEED_OF_LIGHT_M_S / cfg.frequency_hz
        self._budget = cfg.tx_power_w * cfg.tx_gain * cfg.rx_gain / (self.noise_power_w * cfg.extra_loss) * (wavelength / (4.0 * math.pi)) ** 2

    def snr(self, distance_m, interference_ratio=0.0):
        d = np.asarray(distance_m, dtype=float)

        # Interference is expressed as I / P_n, so SINR = SNR / (1 + I / P_n).
        with np.errstate(divide="ignore"):
            gamma = self._budget / d**2

        gamma = gamma / (1.0 + np.asarray(interference_ratio, dtype=float))
        return float(gamma) if gamma.ndim == 0 else gamma

    def capacity(self, snr):
        gamma = np.asarray(snr, dtype=float)
        cfg = self.cfg

        # Shannon-type rate with efficiency, or a fixed rate above threshold.
        if cfg.profile == "nominal_capped":
            rate = np.where(gamma >= self.snr_min, float(cfg.nominal_rate_bps), 0.0)
        else:
            rate = cfg.efficiency * cfg.bandwidth_hz * np.log2(1.0 + gamma)

        if cfg.rate_cap_bps:
            rate = np.minimum(rate, cfg.rate_cap_bps)

        return float(rate) if np.ndim(rate) == 0 else rate

    def snr_ok(self, snr):
        return np.asarray(snr) >= self.snr_min

    def doppler_hz(self, rel_velocity_along_los_m_s):
        return np.asarray(rel_velocity_along_los_m_s) * self.cfg.frequency_hz / SPEED_OF_LIGHT_M_S

    def range_at_snr(self, snr_target: float) -> float:
        return math.sqrt(self._budget / snr_target)
