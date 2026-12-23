"""Scale-threshold formula for the Exp0 diagnostic series."""

from __future__ import annotations

from pathlib import Path

import pytest

from orbilink.config import load_protocols
from orbilink.experiments import Campaign, Context, resolve_scale_threshold
from orbilink.routing.orbilink import ScaledForecastThreshold

from conftest import CONFIGS


def test_scaled_threshold_clip_and_fallback():
    threshold = ScaledForecastThreshold(theta0_s=0.060, w_ref_s=0.010, theta_max_s=0.180, theta_min_s=0.0)
    protocol = type("P", (), {})()
    protocol.view = type("V", (), {})()
    protocol.view.forecast = type("F", (), {"weight": staticmethod(lambda e: {0: 0.005, 1: 0.010, 2: 0.040, 3: None, 4: -1.0}[e])})()
    assert threshold._theta_of(0, protocol) == pytest.approx(0.030)
    assert threshold._theta_of(1, protocol) == pytest.approx(0.060)
    assert threshold._theta_of(2, protocol) == pytest.approx(0.180)
    assert threshold._theta_of(3, protocol) == pytest.approx(0.060)
    assert threshold._theta_of(4, protocol) == pytest.approx(0.060)


def test_legacy_o3_keeps_fixed_rf_reference():
    protocols = load_protocols(CONFIGS / "protocols.yaml")
    legacy = protocols.method("O3_legacy")
    current = protocols.method("O3")
    assert legacy.params["threshold"]["w_ref_s"] == current.params["threshold"]["w_ref_s"]
    assert legacy.params["period_s"] == 120.0
    assert protocols.method("B5").params["weight_threshold_s"] == 0.060


def test_scale_threshold_effective_reference_and_n96_alias():
    ctx = Context(CONFIGS, CONFIGS / "protocols.yaml")
    protocols = ctx.protocols
    a0_48 = resolve_scale_threshold(protocols.method("O3_norm_a0"), 48, ctx)
    a05_48 = resolve_scale_threshold(protocols.method("O3_norm_a05"), 48, ctx)
    a0_96 = resolve_scale_threshold(protocols.method("O3_norm_a0"), 96, ctx)
    a05_96 = resolve_scale_threshold(protocols.method("O3_norm_a05"), 96, ctx)
    a05_128 = resolve_scale_threshold(protocols.method("O3_norm_a05"), 128, ctx)
    assert a0_48.params["threshold"]["theta0_s"] == 0.060
    assert a0_48.params["threshold"]["theta_max_s"] == 0.180
    assert a05_48.params["threshold"]["w_ref_s"] > a0_48.params["threshold"]["w_ref_s"]
    assert a0_96.params["threshold"]["w_ref_s"] == a05_96.params["threshold"]["w_ref_s"]
    assert a05_128.params["threshold"]["w_ref_s"] < a0_96.params["threshold"]["w_ref_s"]
    # Median ISL keeps theta0 after N normalization when alpha=0.
    assert abs(a0_48.params["threshold"]["w_ref_s"] - resolve_scale_threshold(protocols.method("O3_norm_a0"), 48, ctx).params["threshold"]["w_ref_s"]) < 1e-15
    assert "w_ref_mode" not in a0_48.params


def test_scale_threshold_research_plan_has_33_unique_runs(tmp_path: Path):
    campaign = Campaign("exp0_scale_threshold", "research", tmp_path, CONFIGS, None, None, None, None, None, False, 1, dry_run=True)
    specs = campaign.plan()
    assert len(specs) == 33
    assert {spec.seed for spec in specs} == {200, 201, 202}
    assert {spec.scenario.n for spec in specs} == {48, 96, 128}
    assert not any(spec.method.method_id == "O3_norm_a05" and spec.scenario.n == 96 for spec in specs)
    n96 = [spec for spec in specs if spec.scenario.n == 96 and spec.method.method_id == "O3_norm_a0"]
    assert len(n96) == 3
    b5 = next(spec for spec in specs if spec.method.method_id == "B5")
    assert b5.method.params["weight_threshold_s"] == 0.060
    assert b5.method.params["weight_period_s"] == 120.0
