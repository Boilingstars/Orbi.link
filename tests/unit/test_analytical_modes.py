"""Analytical N-scaling, unique family modes, freeze without Exp6, and choice checks."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from orbilink.analytical import (
    comparison_methods,
    epsilon,
    load_analytical,
    period_n,
    representative_ids,
    resolve_method,
    write_analytical_freeze,
)
from orbilink.cli import main
from orbilink.config import load_protocols
from orbilink.experiments import Campaign
from orbilink.provenance import source_hash
from orbilink.routing.base import parse_params
from orbilink.routing.link_state import LinkStateParams
from orbilink.routing.orbilink import OrbiLinkParams
from orbilink.routing.predictive_ls import PredictiveLsParams

from conftest import CONFIGS


def test_period_scaling_and_positive_theta():
    cfg = load_analytical(CONFIGS / "analytical.yaml")
    assert period_n(48, 5.0, cfg) == pytest.approx(2.5)
    assert period_n(96, 5.0, cfg) == pytest.approx(5.0)
    assert period_n(256, 5.0, cfg) == pytest.approx(5.0 * 256 / 96)
    assert period_n(512, 5.0, cfg) == pytest.approx(5.0 * 512 / 96)
    assert period_n(512, 30.0, cfg) == pytest.approx(60.0)
    for mode, body in cfg["modes"].items():
        assert body["theta_ref_s"] > 0.0
        assert epsilon(body["theta_ref_s"], cfg) == pytest.approx(body["theta_ref_s"] / cfg["w_ref_s"])
        for n in (48, 96, 256, 512):
            t_n = period_n(n, body["t_ref_s"], cfg)
            assert 2.5 <= t_n <= 60.0


def test_three_unique_modes_resolve_for_each_family():
    protocols = load_protocols(CONFIGS / "protocols.yaml")
    cfg = load_analytical(CONFIGS / "analytical.yaml")
    seen = set()
    parsers = {"B3": LinkStateParams, "B5": PredictiveLsParams, "O3": OrbiLinkParams}
    for family in ("B3", "B5", "O3"):
        params_at_96 = []
        for mode in ("precise", "balanced", "economy"):
            method = resolve_method(protocols.method(f"{family}_{mode}"), 96, cfg)
            parse_params(parsers[family], method.params, method.method_id)
            key = (family, method.params["theta_ref_s"], method.params["t_n_s"])
            assert key not in seen
            seen.add(key)
            params_at_96.append(method.params)
            scaled = resolve_method(protocols.method(f"{family}_{mode}"), 512, cfg)
            assert scaled.params["t_n_s"] == pytest.approx(period_n(512, cfg["modes"][mode]["t_ref_s"], cfg))

        assert len({(p["theta_ref_s"], p["t_n_s"]) for p in params_at_96}) == 3

    assert comparison_methods(cfg) == ["B3_balanced", "B4", "B5_balanced", "O3_precise", "O3_balanced", "O3_economy"]
    assert representative_ids(cfg)["B3"] == "B3_balanced"


def test_analytical_freeze_is_usable_without_exp6(tmp_path: Path):
    out = tmp_path / "frozen_protocols.yaml"
    write_analytical_freeze(CONFIGS, out, queue_estimate="ema", profile="research")
    loaded = load_protocols(out)
    assert loaded.frozen
    assert loaded.metadata["kind"] == "analytical"
    assert loaded.metadata["source_hash"] == source_hash()
    assert loaded.metadata["queue_estimate"] == "ema"
    campaign = Campaign("exp3", "research", tmp_path, CONFIGS, str(out), None, None, None, None, False, 1, dry_run=True)
    specs = campaign.plan()
    assert len(specs) == 300
    assert {spec.method.method_id for spec in specs} == {"B3", "B4", "B5", "B6", "O3"}
    assert {spec.scenario.n for spec in specs} == {48, 96, 128}
    assert all(spec.seed == 200 for spec in specs)


def test_research_plan_counts_without_exp6(tmp_path: Path):
    freeze = tmp_path / "frozen_protocols.yaml"
    write_analytical_freeze(CONFIGS, freeze, queue_estimate="ema", profile="research")
    counts = {}
    for name in ("exp1", "exp0", "exp3", "exp2", "exp4"):
        protocols = None if name in ("exp0", "exp2") else str(freeze)
        campaign = Campaign(name, "research", tmp_path, CONFIGS, protocols, None, None, None, None, False, 1, dry_run=True)
        counts[name] = len(campaign.plan())

    assert counts == {"exp1": 192, "exp0": 80, "exp3": 300, "exp2": 720, "exp4": 270}


def test_research_queue_refuses_missing_choice(tmp_path: Path, capsys):
    code = main(["queue", "--profile", "research", "--out", str(tmp_path / "plans")])
    assert code == 1
    assert "explicit --pilot-choice" in capsys.readouterr().out


def test_choice_mismatch_is_an_error(tmp_path: Path, capsys):
    choice = tmp_path / "choice.yaml"
    choice.write_text(yaml.safe_dump({"queue_estimate": "ema", "orbi_coalesce": False, "high_rho": 0.3}), encoding="utf-8")
    out = tmp_path / "series"
    out.mkdir()
    (out / "campaign_manifest.json").write_text('{"choice": {"queue_estimate": "raw"}, "experiments": {}}', encoding="utf-8")
    code = main(["queue", "--profile", "research", "--resume", "--out", str(out), "--pilot-choice", str(choice)])
    assert code == 1
    assert "resume choice mismatch" in capsys.readouterr().out
