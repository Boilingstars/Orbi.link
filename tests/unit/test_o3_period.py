"""O3 threshold and period formulas, including the documented numerical examples."""

from __future__ import annotations

import pytest

from orbilink.routing.orbilink import DualAdaptiveThreshold


def _policy(**kwargs) -> DualAdaptiveThreshold:
    params = dict(theta0_s=0.001, alpha=0.0, beta=0.0, gamma=0.0, theta_min_s=0.0, theta_max_s=0.03,
                  period0_s=5.0, w_ref_s=0.01, period_min_s=0.5)
    params.update(kwargs)
    return DualAdaptiveThreshold(**params)


def test_base_period_when_forecast_matches_reference():
    policy = _policy()
    policy.theta[0] = 0.001
    policy.speed[0] = 0.0
    policy.features[0] = [0.0, 0.0, 0.0]
    policy._protocol = type("P", (), {"view": type("V", (), {"forecast": type("F", (), {"weight": staticmethod(lambda e: 0.01)})()})()})()
    policy._refresh_edge(0)
    assert policy.theta[0] == pytest.approx(0.001)
    assert policy.period[0] == pytest.approx(5.0)


def test_period_example_from_the_prompt():
    policy = _policy()
    policy.theta[0] = 0.001
    policy.speed[0] = 0.0003
    policy.features[0] = [0.0, 0.0, 0.0]
    policy._protocol = type("P", (), {"view": type("V", (), {"forecast": type("F", (), {"weight": staticmethod(lambda e: 0.01)})()})()})()
    policy._refresh_edge(0)
    assert policy.period[0] == pytest.approx(2.0)


def test_recovery_resets_speed_and_period():
    policy = _policy()
    policy.theta[0] = 0.001
    policy.speed[0] = 0.0003
    policy.period[0] = 2.0
    policy.features[0] = [0.0, 0.0, 0.0]
    policy._residual[0] = 0.0
    policy._residual_t[0] = 1.0
    policy._kind[0] = 1
    policy._protocol = type("P", (), {"view": type("V", (), {"forecast": type("F", (), {"weight": staticmethod(lambda e: 0.01)})()})()})()
    policy.observe(0, 1, 0.0, 2.0, False, recovered=True)
    assert policy.speed[0] == 0.0
    assert policy.period[0] == pytest.approx(5.0)


def test_zero_threshold_keeps_base_period():
    policy = _policy(theta0_s=0.0)
    policy.features[0] = [0.0, 0.0, 0.0]
    policy.speed[0] = 0.001
    policy._protocol = type("P", (), {"view": type("V", (), {"forecast": type("F", (), {"weight": staticmethod(lambda e: 0.01)})()})()})()
    policy._refresh_edge(0)
    assert policy.theta[0] == 0.0
    assert policy.period[0] == 5.0
