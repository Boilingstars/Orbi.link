"""RF link budget, rate and the radio part of availability."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from orbilink.config import db_to_linear
from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.rf_channel import RadioModel

BOLTZMANN = 1.380649e-23


def test_snr_matches_free_space_budget(radio_cfg):
    radio = RadioModel(radio_cfg)
    d = 3.0e6

    # gamma = P_t G_t G_r / (k T B L_s) * (c / (4 pi nu d))^2, computed independently.
    noise = BOLTZMANN * radio_cfg.system_noise_temp_k * radio_cfg.bandwidth_hz
    gains = radio_cfg.tx_power_w * db_to_linear(radio_cfg.tx_gain_dbi) * db_to_linear(radio_cfg.rx_gain_dbi)
    path = (SPEED_OF_LIGHT_M_S / (4.0 * math.pi * radio_cfg.frequency_hz * d)) ** 2
    expected = gains / (noise * db_to_linear(radio_cfg.extra_loss_db)) * path
    assert radio.snr(d) == pytest.approx(expected, rel=1e-12)


def test_snr_falls_with_square_of_distance(radio_cfg):
    radio = RadioModel(radio_cfg)
    assert radio.snr(1.0e6) / radio.snr(2.0e6) == pytest.approx(4.0, rel=1e-12)


def test_interference_lowers_sinr(radio_cfg):
    radio = RadioModel(radio_cfg)
    assert radio.snr(2.0e6, 1.0) == pytest.approx(radio.snr(2.0e6) / 2.0, rel=1e-12)


def test_capacity_shannon_with_efficiency_and_cap(radio_cfg):
    radio = RadioModel(radio_cfg)
    gamma = 100.0
    shannon = radio_cfg.efficiency * radio_cfg.bandwidth_hz * math.log2(1.0 + gamma)
    assert radio.capacity(gamma) == pytest.approx(min(shannon, radio_cfg.rate_cap_bps), rel=1e-12)
    assert radio.capacity(1e12) == radio_cfg.rate_cap_bps


def test_threshold_decides_availability(radio_cfg):
    radio = RadioModel(radio_cfg)
    edge = radio.range_at_snr(radio.snr_min)
    assert radio.snr_ok(radio.snr(edge * 0.999))
    assert not radio.snr_ok(radio.snr(edge * 1.001))


def test_nominal_capped_profile_is_constant_above_threshold(radio_cfg):
    cfg = replace(radio_cfg, profile="nominal_capped", nominal_rate_bps=10.0e6)
    radio = RadioModel(cfg)
    assert radio.capacity(radio.snr_min * 2) == 10.0e6
    assert radio.capacity(radio.snr_min * 0.5) == 0.0


def test_noise_figure_is_not_applied_twice(radio_cfg):
    radio = RadioModel(radio_cfg)
    assert radio.noise_power_w == pytest.approx(BOLTZMANN * radio_cfg.system_noise_temp_k * radio_cfg.bandwidth_hz, rel=1e-6)


def test_doppler_shift(radio_cfg):
    radio = RadioModel(radio_cfg)
    assert float(radio.doppler_hz(1000.0)) == pytest.approx(1000.0 * radio_cfg.frequency_hz / SPEED_OF_LIGHT_M_S)
