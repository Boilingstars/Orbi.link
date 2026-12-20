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
    assert phases["diagnostic"] == 72
    assert len(specs) == 923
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
    summary = (series / "summary.md").read_text(encoding="utf-8")
    assert "Профиль smoke" not in summary


def test_smoke_summary_keeps_the_smoke_banner(tmp_path: Path):
    series = tmp_path / "exp1" / "smoke"
    run = series / "runs" / "demo"
    run.mkdir(parents=True)
    (run / "metrics.json").write_text(
        '{"row": {"run_id": "demo", "status": "ok", "scenario": "S1", "n": 16, "method": "B1", "seed": 0, "phase": "main"}}',
        encoding="utf-8",
    )
    summarize_series(series)
    summary = (series / "summary.md").read_text(encoding="utf-8")
    assert "Профиль smoke" in summary


def test_research_exp6_report_is_not_labeled_smoke(tmp_path: Path):
    campaign = Campaign("exp6", "research", tmp_path, None, None, None, None, None, None, False, 1)
    campaign.dir.mkdir(parents=True)
    search = HyperparameterSearch(campaign)
    winners = {
        fam["id"]: {
            "method": campaign.ctx.protocols.method(fam["base"]),
            "selection_status": "NO_FEASIBLE_CONFIG",
            "candidate": f"{fam['id']}#000",
            "varied": "",
            "objective_mean": None,
            "worst_violation": None,
        }
        for fam in search.families
    }
    search._write_report([], winners, [])
    report = (campaign.dir / "selection_report.md").read_text(encoding="utf-8")
    assert "Профиль smoke" not in report
    assert "research" in report
