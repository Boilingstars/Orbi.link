"""Optuna 5.1 tell needs a live Trial; Exp6 calibration keeps pilot k=0.1."""

from __future__ import annotations

import json
import time
from pathlib import Path

from orbilink.experiments import Campaign, HyperparameterSearch


def _fake_execute(campaign: Campaign, specs):
    rows = []
    for spec in specs:
        run_id = spec.run_id(campaign.ctx, campaign.source)
        run_dir = campaign.dir / "runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        row = {
            "run_id": run_id,
            "status": "ok",
            "scenario": spec.scenario.id,
            "method": spec.method.method_id,
            "seed": spec.seed,
            "n": spec.scenario.n,
            "phase": spec.phase,
            "stretch_samples": 100,
            "stretch_violation_eps0.1": 0.04,
            "control_traffic_bps_per_node": 1000.0 + spec.method.params.get("period_s", 0.0),
            "measure_s": 300.0,
            "pdr": 0.999,
            "delay_mean_ms": 50.0,
            "delay_p95_ms": 80.0,
            "goodput_bps": 1.0e7,
            "delivered": 1000,
            "generated": 1001,
        }
        (run_dir / "metrics.json").write_text(json.dumps({"row": row}), encoding="utf-8")
        (run_dir / "status.json").write_text('{"status": "ok"}', encoding="utf-8")
        rows.append(row)

    return rows


def test_first_o1_pair_is_told_complete_with_constraint(tmp_path: Path, monkeypatch):
    campaign = Campaign("exp6", "research", tmp_path, None, None, None, None, None, None, False, 1)
    campaign.dir.mkdir(parents=True)
    search = HyperparameterSearch(campaign)
    search.started = time.perf_counter()
    family = next(item for item in search.families if item["id"] == "O1")
    monkeypatch.setattr(Campaign, "execute", lambda self, specs: _fake_execute(self, specs))

    scored, _, specs = search._search_family(family, {}, limit=2)
    study = search._studies["O1"]

    assert len(specs) == 6
    assert [trial.state.name for trial in study.trials[:2]] == ["COMPLETE", "COMPLETE"]
    assert all(trial.value is not None for trial in study.trials[:2])
    assert all("cells" in trial.constraints for trial in study.trials[:2])
    assert all(row["complete"] for row in scored)


def test_resume_tells_running_o1_trials(tmp_path: Path, monkeypatch):
    campaign = Campaign("exp6", "research", tmp_path, None, None, None, None, None, None, False, 1)
    campaign.dir.mkdir(parents=True)
    search = HyperparameterSearch(campaign)
    family = next(item for item in search.families if item["id"] == "O1")
    search._research_candidates(family, {})
    seen: set = set()
    first = search._ask_candidate(family, seen)
    second = search._ask_candidate(family, seen)
    search._store_ask("O1", first)
    search._store_ask("O1", second)
    assert [trial.state.name for trial in search._studies["O1"].trials[:2]] == ["RUNNING", "RUNNING"]

    resumed = Campaign("exp6", "research", tmp_path, None, None, None, None, None, None, True, 1)
    search2 = HyperparameterSearch(resumed)
    search2.started = time.perf_counter()
    monkeypatch.setattr(Campaign, "execute", lambda self, specs: _fake_execute(self, specs))
    scored, _, _ = search2._search_family(family, {}, limit=2)
    study = search2._studies["O1"]

    assert [trial.state.name for trial in study.trials[:2]] == ["COMPLETE", "COMPLETE"]
    assert all(trial.value is not None for trial in study.trials[:2])
    assert all("cells" in trial.constraints for trial in study.trials[:2])
    assert all(row["complete"] for row in scored)


def test_exp6_calibration_levels_keep_pilot_interference():
    campaign = Campaign("exp6", "research", Path("/tmp"), None, None, None, None, None, None, False, 1)
    levels = {scenario.level: scenario for scenario in campaign.exp.scenarios("research") if scenario.n == 96}
    assert levels["moderate"].background_interference_ratio == 0.1
    assert levels["high"].background_interference_ratio == 0.1
    assert levels["failures"].background_interference_ratio == 0.1
    assert levels["high"].rho == 0.3
    assert levels["moderate"].burst_multiplier == 1.0
