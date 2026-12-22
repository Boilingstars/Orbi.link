"""Exp3 O3 scaled threshold, live-availability confirm, freeze and plan counts."""

from __future__ import annotations

from pathlib import Path

import pytest

from orbilink.analytical import write_exp3_freeze
from orbilink.config import load_protocols
from orbilink.experiments import Campaign
from orbilink.provenance import source_hash, stable_hash
from orbilink.routing.orbilink import OrbiLinkProtocol, ScaledForecastThreshold
from orbilink.topology import PotentialGraph

from conftest import CONFIGS
from fakes import FLOODING, FakeView, capture_originations, orbilink_method

W_REF = 0.013374362527278517
THETA0 = 0.060


def _scaled(**extra):
    params = {
        "kind": "scaled",
        "theta0_s": THETA0,
        "w_ref_s": W_REF,
        "theta_max_s": 3.0 * THETA0,
        "period0_s": 120.0,
    }
    params.update(extra)
    return params


def _o3(view, w_pred: float, confirm_live: bool = False) -> tuple[OrbiLinkProtocol, list]:
    view.forecast.weights[0] = w_pred
    view.w[0] = w_pred
    method = orbilink_method(
        _scaled(),
        period_s=120.0,
        avail_period_s=30.0,
        confirm_live_availability=confirm_live,
    )
    proto = OrbiLinkProtocol(view, method, FLOODING)
    return proto, capture_originations(proto)


def test_scaled_theta_follows_forecast_weight():
    policy = ScaledForecastThreshold(THETA0, W_REF, theta_max_s=3.0 * THETA0, period0_s=120.0)
    view = FakeView(PotentialGraph(2, [(0, 1)], physical=False), 0)
    proto = OrbiLinkProtocol(view, orbilink_method(_scaled(), period_s=120.0), FLOODING)
    policy.start(proto)

    view.forecast.weights[0] = W_REF
    assert policy.value(0) == pytest.approx(0.060)
    view.forecast.weights[0] = 2.0 * W_REF
    assert policy.value(0) == pytest.approx(0.120)
    view.forecast.weights[0] = 4.0 * W_REF
    assert policy.value(0) == pytest.approx(0.180)


def test_scaled_period_does_not_shrink_with_residual_speed():
    view = FakeView(PotentialGraph(2, [(0, 1)], physical=False), 0)
    proto, _sent = _o3(view, W_REF)
    proto.on_init()
    for t, dw in ((1.0, 0.01), (1.1, 0.20), (1.2, -0.20), (1.3, 0.40)):
        view.t = t
        view.w[0] = W_REF + dw
        proto.on_local_observation([0], "periodic")

    assert proto.threshold.period_of(0) == pytest.approx(120.0)
    assert not hasattr(proto.threshold, "speed")


def test_strict_threshold_does_not_send_on_equality():
    view = FakeView(PotentialGraph(2, [(0, 1)], physical=False), 0)
    proto, sent = _o3(view, W_REF)
    proto.on_init()
    view.t = 1.0
    view.w[0] = W_REF + THETA0
    proto.on_local_observation([0], "periodic")
    assert len(sent) == 1

    view.t = 1.5
    view.w[0] = W_REF + THETA0 + 1e-9
    proto.on_local_observation([0], "periodic")
    assert len(sent) == 2


def test_healthy_isl_is_not_confirmed_every_avail_period():
    view = FakeView(PotentialGraph(2, [(0, 1)], physical=False), 0)
    proto, sent = _o3(view, W_REF, confirm_live=False)
    proto.on_init()
    view.t = 30.0
    proto.on_local_observation([0], "periodic")
    assert len(sent) == 1

    view.t = 120.0
    proto.on_local_observation([0], "periodic")
    assert len(sent) == 2
    assert view.counts["origination_reason_period"] == 1


def test_standing_availability_mismatch_is_confirmed():
    view = FakeView(PotentialGraph(2, [(0, 1)], physical=False), 0)
    proto, sent = _o3(view, W_REF, confirm_live=False)
    proto.on_init()
    view.t = 1.0
    view.up[0] = False
    proto.on_local_observation([0], "detect")
    assert len(sent) == 2
    assert view.counts["origination_reason_avail_change"] == 1

    view.t = 31.0
    proto.on_local_observation([0], "periodic")
    assert len(sent) == 3
    assert view.counts["origination_reason_avail_confirm"] == 1

    view.t = 32.0
    view.up[0] = True
    view.w[0] = W_REF
    proto.on_local_observation([0], "detect")
    assert view.counts["origination_reason_avail_change"] == 2


def test_o1_keeps_live_availability_confirm():
    view = FakeView(PotentialGraph(2, [(0, 1)], physical=False), 0)
    proto = OrbiLinkProtocol(view, orbilink_method({"kind": "fixed", "theta_s": 0.0625}, period_s=5.0), FLOODING)
    sent = capture_originations(proto)
    proto.on_init()
    view.t = 5.0
    proto.on_local_observation([0], "periodic")
    assert len(sent) == 2


def test_exp3_freeze_kind_and_plan_counts(tmp_path: Path):
    freeze = tmp_path / "frozen_protocols.yaml"
    write_exp3_freeze(CONFIGS, freeze, queue_estimate="ema", profile="research")
    loaded = load_protocols(freeze)
    assert loaded.metadata["kind"] == "exp3_fixed"
    assert loaded.metadata["source_hash"] == source_hash()
    assert loaded.method("O3").params["confirm_live_availability"] is False
    assert loaded.method("B5").params["weight_period_s"] == 120.0
    assert loaded.method("B3").params["refresh_s"] == 120.0

    campaign = Campaign("exp3", "research", tmp_path, CONFIGS, str(freeze), None, None, None, None, False, 1, dry_run=True)
    assert len(campaign.plan()) == 300
    filtered = Campaign("exp3", "research", tmp_path, CONFIGS, str(freeze), None, None, ["B3", "B4", "O3"], None, False, 1, dry_run=True)
    assert len(filtered.plan()) == 180
    full = Campaign("exp3", "full", tmp_path, CONFIGS, str(freeze), None, None, None, None, False, 1, dry_run=True)
    assert len(full.plan()) == 900

    b5 = loaded.method("B5")
    assert stable_hash({"protocol": b5.protocol, "params": b5.params})[:10] == "0727ba7d77"


def test_exp3_research_starts_with_priority_cells(tmp_path: Path):
    freeze = tmp_path / "frozen_protocols.yaml"
    write_exp3_freeze(CONFIGS, freeze, queue_estimate="ema", profile="research")
    campaign = Campaign("exp3", "research", tmp_path, CONFIGS, str(freeze), None, None, ["B3", "B4", "O3"], None, False, 1, dry_run=True)
    first = [spec.scenario.id for spec in campaign.plan()[:15]]
    assert first.count("U0.3_N48") == 3
    assert first.count("BU0.3_N128") == 3
    assert first.count("RF3_N128") == 3
