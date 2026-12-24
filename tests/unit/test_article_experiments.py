"""Article numbering: screening moved to Exp0, threshold sweep Exp1, parameter choice Exp2."""

from __future__ import annotations

from pathlib import Path

from orbilink.analytical import write_exp3_freeze
from orbilink.experiments import Campaign
from orbilink.config import ConfigError

from conftest import CONFIGS

import pytest


def test_exp0_is_the_old_screening_plan(tmp_path: Path):
    campaign = Campaign("exp0", "research", tmp_path, CONFIGS, None, None, None, None, None, False, 1, dry_run=True)
    specs = campaign.plan()
    assert len(specs) == 80
    assert {spec.seed for spec in specs} == {0}


def test_exp1_research_plan_has_192_threshold_points(tmp_path: Path):
    freeze = tmp_path / "frozen_protocols.yaml"
    write_exp3_freeze(CONFIGS, freeze, queue_estimate="ema", profile="research")
    campaign = Campaign("exp1", "research", tmp_path, CONFIGS, str(freeze), None, None, None, None, False, 1, dry_run=True)
    specs = campaign.plan()
    assert len(specs) == 192
    assert {spec.scenario.n for spec in specs} == {48, 64, 96, 128}
    assert {spec.scenario.level for spec in specs} == {"H0.7"}
    assert {spec.scenario.rho for spec in specs} == {0.7}
    assert {spec.seed for spec in specs} == {200, 201, 202}
    by_n = {}
    for spec in specs:
        by_n.setdefault(spec.scenario.n, set()).add(spec.method.method_id)
    expected = {f"B5_th{ms:03d}" for ms in (10, 30, 60, 90, 120, 150, 180, 210)} | {f"O3_th{ms:03d}" for ms in (10, 30, 60, 90, 120, 150, 180, 210)}
    assert by_n[48] == expected
    assert by_n[64] == expected
    assert by_n[96] == expected
    assert by_n[128] == expected
    assert 256 not in by_n
    b5 = next(spec for spec in specs if spec.method.method_id == "B5_th060")
    o3 = next(spec for spec in specs if spec.method.method_id == "O3_th060")
    assert b5.method.params["weight_period_s"] == 120.0
    assert b5.method.params["weight_validity_s"] == 360.0
    assert b5.method.params["avail_refresh_s"] == 30.0
    assert o3.method.params["period_s"] == 120.0
    assert o3.method.params["avail_period_s"] == 30.0
    assert o3.method.params["confirm_live_availability"] is False
    assert o3.method.params["threshold"]["kind"] == "scaled"
    assert o3.method.params["threshold"]["theta_max_s"] == pytest.approx(0.180)
    assert {spec.timing.measure_s for spec in specs} == {180.0}


def test_exp4_research_plan_uses_three_seeds_and_per_n_thresholds(tmp_path: Path):
    freeze = tmp_path / "frozen_protocols.yaml"
    write_exp3_freeze(CONFIGS, freeze, queue_estimate="ema", profile="research")
    campaign = Campaign("exp4", "research", tmp_path, CONFIGS, str(freeze), None, None, None, None, False, 1, dry_run=True)
    specs = campaign.plan()
    assert len(specs) == 270
    assert {spec.seed for spec in specs} == {200, 201, 202}
    assert {spec.scenario.n for spec in specs} == {48, 96, 128}
    assert {spec.method.method_id for spec in specs} == {"B3", "B4", "B5", "B6", "O3"}

    b5_48 = next(spec for spec in specs if spec.scenario.n == 48 and spec.method.method_id == "B5")
    o3_48 = next(spec for spec in specs if spec.scenario.n == 48 and spec.method.method_id == "O3")
    b5_96 = next(spec for spec in specs if spec.scenario.n == 96 and spec.method.method_id == "B5")
    o3_96 = next(spec for spec in specs if spec.scenario.n == 96 and spec.method.method_id == "O3")
    b5_128 = next(spec for spec in specs if spec.scenario.n == 128 and spec.method.method_id == "B5")
    o3_128 = next(spec for spec in specs if spec.scenario.n == 128 and spec.method.method_id == "O3")
    assert b5_48.method.params["weight_threshold_s"] == 0.060
    assert o3_48.method.params["threshold"]["theta0_s"] == 0.060
    assert b5_96.method.params["weight_threshold_s"] == 0.120
    assert o3_96.method.params["threshold"]["theta0_s"] == 0.120
    assert o3_96.method.params["threshold"]["theta_max_s"] == 0.360
    assert b5_128.method.params["weight_threshold_s"] == 0.060
    assert o3_128.method.params["threshold"]["theta0_s"] == 0.060
    assert o3_128.method.params["threshold"]["w_ref_s"] != o3_48.method.params["threshold"]["w_ref_s"]
    assert "w_ref_mode" not in o3_128.method.params


def test_exp2_research_plan_has_540_points_at_180s(tmp_path: Path):
    campaign = Campaign("exp2", "research", tmp_path, CONFIGS, None, None, None, None, None, False, 1, dry_run=True)
    specs = campaign.plan()
    assert len(specs) == 720
    assert {spec.seed for spec in specs} == {204, 206, 207}
    assert {spec.timing.measure_s for spec in specs} == {180.0}
    assert {spec.scenario.n for spec in specs} == {48}
    assert {spec.scenario.level for spec in specs} == {
        "U0.1", "U0.3", "U0.5", "U0.7", "U0.9",
        "H0.1", "H0.3", "H0.5", "H0.7", "H0.9",
        "BU0.1", "BU0.3", "BU0.5", "BU0.7", "BU0.9",
        "RF0", "RF1", "RF3", "RF6", "RF9",
    }
    assert not any(spec.method.method_id.startswith("O2") for spec in specs)
    assert any(spec.method.method_id == "B5_P60" for spec in specs)
    assert any(spec.method.method_id == "B5_P90" for spec in specs)
    b5 = Campaign("exp2", "research", tmp_path, CONFIGS, None, None, None, ["B5_P60"], None, False, 1, dry_run=True)
    assert len(b5.plan()) == 60
    params = b5.plan()[0].method.params
    assert params["weight_threshold_s"] == 0.060
    assert params["weight_period_s"] == 30.0
    b5_p90 = Campaign("exp2", "research", tmp_path, CONFIGS, None, None, None, ["B5_P90"], None, False, 1, dry_run=True)
    p90 = b5_p90.plan()[0].method.params
    assert p90["weight_threshold_s"] == 0.090
    assert p90["weight_period_s"] == 45.0
    o3_p90 = Campaign("exp2", "research", tmp_path, CONFIGS, None, None, None, ["O3_P90"], None, False, 1, dry_run=True)
    o3 = o3_p90.plan()[0].method.params
    assert o3["threshold"]["theta0_s"] == 0.090
    assert o3["threshold"]["theta_max_s"] == 0.270
    assert o3["period_s"] == 45.0
