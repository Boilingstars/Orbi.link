"""Research Exp6 dry-run stages stay aligned with the executable plan."""

from __future__ import annotations

from pathlib import Path

from orbilink.experiments import Campaign, HyperparameterSearch, summarize_series


def test_research_plan_counts_match_the_nominal_budget(tmp_path: Path):
    campaign = Campaign("exp6", "research", tmp_path, None, None, None, None, None, None, False, 1)
    specs = HyperparameterSearch(campaign).planned_specs()
    phases = {}
    for spec in specs:
        phases[spec.phase] = phases.get(spec.phase, 0) + 1

    assert phases["search"] == 147
    assert phases["refine"] == 144
    assert phases["validation"] == 360
    assert phases["ood"] == 200
    assert phases["diagnostic"] == 48
    assert len(specs) == 899
    refine = [spec for spec in specs if spec.phase == "refine"]
    assert {spec.timing.measure_s for spec in refine} == {240.0}
    validation = [spec for spec in specs if spec.phase == "validation"]
    assert all(spec.timing.phase_pairs for spec in validation)


def test_summarize_without_manifest_does_not_crash(tmp_path: Path):
    series = tmp_path / "exp6" / "research"
    run = series / "runs" / "demo"
    run.mkdir(parents=True)
    (run / "metrics.json").write_text('{"row": {"run_id": "demo", "status": "ok", "scenario": "S", "n": 16, "method": "O1", "seed": 0, "phase": "main"}}', encoding="utf-8")
    info = summarize_series(series)
    assert info["ok"] == 1
