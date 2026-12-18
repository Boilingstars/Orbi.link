"""O2 threshold policy: formula, bounds, local features and fixed-threshold equivalence."""

from __future__ import annotations

import math

import pytest

from orbilink.config import ConfigError
from orbilink.control.messages import WEIGHT_NONE
from orbilink.control.timers import TIMER_FEATURES
from orbilink.routing.orbilink import AdaptiveThreshold, FixedThreshold, OrbiLinkProtocol
from orbilink.topology import PotentialGraph

from fakes import FLOODING, FakeView, capture_originations, orbilink_method

ADAPTIVE = {"kind": "adaptive", "theta0_s": 0.001, "alpha": 1.0, "beta": 1.0, "gamma": 1.0,
            "theta_min_s": 0.0, "theta_max_s": 0.03, "feature_interval_s": 1.0, "ema_tau_s": 5.0}


def test_formula_and_bounds():
    policy = AdaptiveThreshold(0.001, 1.0, 1.0, 1.0, 0.0005, 0.002)
    assert policy.formula(0.0, 0.0, 0.0) == pytest.approx(0.001)
    assert policy.formula(0.5, 0.0, 0.0) == pytest.approx(0.001 / 1.5)
    assert policy.formula(1.0, 1.0, 1.0) == 0.0005


def test_upper_bound_clips_large_theta0():
    assert AdaptiveThreshold(0.01, 1.0, 1.0, 1.0, 0.0, 0.002).formula(0.0, 0.0, 0.0) == 0.002


def test_theta_falls_with_every_feature():
    policy = AdaptiveThreshold(0.001, 1.0, 2.0, 3.0, 0.0, 1.0)
    base = policy.formula(0.1, 0.1, 0.1)
    assert policy.formula(0.2, 0.1, 0.1) < base
    assert policy.formula(0.1, 0.2, 0.1) < base
    assert policy.formula(0.1, 0.1, 0.2) < base


def test_zero_coefficients_equal_fixed_threshold():
    policy = AdaptiveThreshold(0.001, 0.0, 0.0, 0.0, 0.0, 0.03)
    fixed = FixedThreshold(0.001)
    for u, v, e in ((0.0, 0.0, 0.0), (1.0, 0.5, 0.25), (0.3, 1.0, 1.0)):
        assert policy.formula(u, v, e) == fixed.value(0)


def test_invalid_parameters_are_rejected():
    with pytest.raises(ConfigError):
        AdaptiveThreshold(0.001, -1.0, 0.0, 0.0, 0.0, 0.03)

    with pytest.raises(ConfigError):
        AdaptiveThreshold(0.001, 1.0, 0.0, 0.0, 0.01, 0.001)

    with pytest.raises(ConfigError):
        FixedThreshold(-0.1)


def test_queue_feature_lowers_theta_by_the_ema():
    view, proto = _adaptive()
    proto.on_init()
    assert TIMER_FEATURES in view.timers

    # A half-full own buffer: u moves by one EMA step towards 0.5; no SPF yet, so v = 0.
    view.queue[0] = view.buffer_bits / 2
    view.t = 1.0
    proto.on_timer(TIMER_FEATURES)
    u = (1.0 - math.exp(-1.0 / 5.0)) * 0.5
    assert proto.threshold.features[0][0] == pytest.approx(u)
    assert proto.threshold.value(0) == pytest.approx(0.001 / (1.0 + u))
    assert view.times["threshold_update_s"]


def test_importance_comes_from_own_routing_tree():
    view, proto = _adaptive()
    proto.on_init()
    proto.next_hop(1)
    view.t = 1.0
    proto.on_timer(TIMER_FEATURES)

    # In a two-node graph the only destination leaves over the only own edge.
    assert proto.threshold.features[0][1] == pytest.approx(1.0 - math.exp(-1.0 / 5.0))


def test_availability_is_never_held_back_by_theta():
    view, proto = _adaptive(theta0=10.0, theta_max=10.0)
    sent = capture_originations(proto)
    proto.on_init()
    view.t = 0.5
    view.up[0] = False
    proto.on_local_observation([0], "detect")
    assert sent[-1].entries[0].avail == -1
    assert sent[-1].entries[0].weight_kind == WEIGHT_NONE


def test_features_use_only_local_view():
    view, proto = _adaptive()
    proto.on_init()
    view.t = 1.0
    proto.on_timer(TIMER_FEATURES)
    assert not any(hasattr(view, name) for name in ("truth", "true_up", "true_weight", "_sim"))


def _adaptive(theta0: float = 0.001, theta_max: float = 0.03):
    graph = PotentialGraph(2, [(0, 1)], physical=False)
    view = FakeView(graph, 0)
    spec = dict(ADAPTIVE, theta0_s=theta0, theta_max_s=theta_max)
    proto = OrbiLinkProtocol(view, orbilink_method(spec), FLOODING)
    capture_originations(proto)
    return view, proto
