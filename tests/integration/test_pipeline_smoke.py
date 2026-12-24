"""End-to-end campaign pipeline on a tiny experiment, and one short run per constellation size."""

from __future__ import annotations

import shutil

import pytest
import yaml

from orbilink.config import ConfigError, ScenarioConfig, load_constellations
from orbilink.constellation import Constellation
from orbilink.experiments import World, make_tape, read_csv, run_campaign, simulate, summarize_results
from orbilink.provenance import read_json
from orbilink.rf_channel import RadioModel

from conftest import CONFIGS

TINY = """\
name: tiny
stage: screening
description: pipeline smoke test
requires_frozen: false
methods: [B3_threshold, O1, B7]
seeds: {smoke: [0], full: [0]}
profiles:
  smoke: {warmup_s: 1.0, measure_s: 4.0, drain_s: 0.5}
  full: {warmup_s: 1.0, measure_s: 4.0, drain_s: 0.5}
scenario_defaults: {radio: rf, rho: 0.05}
series:
  - id: tiny
    levels:
      - {id: T1, n: 16, dynamic: false}
      - id: T2
        n: 16
        scheduled_isl_failures:
          - {start_frac: 0.3, duration_s: 1.0, pick: active}
"""

SERIES_FILES = ("manifest.json", "runs.csv", "results.csv", "control_breakdown.csv", "events.csv", "metrics_timeseries.csv", "summary.md")


@pytest.fixture
def tiny_configs(tmp_path):
    configs = tmp_path / "configs"
    shutil.copytree(CONFIGS, configs)
    (configs / "experiments" / "tiny.yaml").write_text(TINY, encoding="utf-8")
    return configs


def test_campaign_writes_every_artifact_and_resumes(tiny_configs, tmp_path):
    out = tmp_path / "results"
    first = run_campaign(name="tiny", profile="smoke", out_root=out, configs=tiny_configs)
    assert first["failed"] == 0

    # Series tables, one row per run, and the per-run files.
    run_dirs = sorted((out / "runs").glob("tiny_smoke_*"))
    assert len(run_dirs) == 1
    series = run_dirs[0] / "tiny" / "smoke"
    for name in SERIES_FILES:
        assert (series / name).exists(), name

    rows = read_csv(series / "runs.csv")
    assert len(rows) == 6
    assert {r["status"] for r in rows} == {"ok"}
    for row in rows:
        run_dir = series / "runs" / row["run_id"]
        assert read_json(run_dir / "status.json")["status"] == "ok"
        assert (run_dir / "metrics.json").exists()

    # The same tape is used by every method of a scenario.
    for scenario in ("T1", "T2"):
        assert len({r["tape_hash"] for r in rows if r["scenario"] == scenario}) == 1

    # A resumed campaign skips every finished run.
    again = run_campaign(name="tiny", profile="smoke", out_root=out, configs=tiny_configs, resume=True)
    assert "6 resumed" in again["summary_line"]
    assert any("6/6 ok" in line for line in summarize_results(out))


def test_dry_run_writes_manifest_without_runs(tiny_configs, tmp_path):
    out = tmp_path / "results"
    result = run_campaign(name="tiny", profile="full", out_root=out, configs=tiny_configs, dry_run=True)
    run_dirs = sorted((out / "runs").glob("tiny_full_*"))
    assert len(run_dirs) == 1
    manifest = read_json(run_dirs[0] / "tiny" / "full" / "manifest.json")
    assert manifest["dry_run"] is True
    assert manifest["counts"]["runs"] == 6
    assert manifest["estimate"]["cpu_hours"] > 0
    assert not (run_dirs[0] / "tiny" / "full" / "runs").exists()
    assert "dry-run" in result["summary_line"]


def test_full_series_refuses_missing_or_smoke_frozen_file(tiny_configs, tmp_path):
    text = TINY.replace("name: tiny", "name: tinyfrozen").replace("requires_frozen: false", "requires_frozen: true")
    (tiny_configs / "experiments" / "tinyfrozen.yaml").write_text(text, encoding="utf-8")
    out = tmp_path / "results"

    # Dry-run plans the series without a frozen file and writes no runs.
    planned = run_campaign(name="tinyfrozen", profile="full", out_root=out, configs=tiny_configs, dry_run=True)
    assert planned["failed"] == 0
    run_dirs = sorted((out / "runs").glob("tinyfrozen_full_*"))
    assert len(run_dirs) == 1
    assert not (run_dirs[0] / "tinyfrozen" / "full" / "runs").exists()

    with pytest.raises(ConfigError):
        run_campaign(name="tinyfrozen", profile="full", out_root=out, configs=tiny_configs)

    frozen = yaml.safe_load((tiny_configs / "protocols.yaml").read_text(encoding="utf-8"))
    frozen["frozen_metadata"] = {"untuned_smoke": True}
    path = tmp_path / "frozen_smoke.yaml"
    path.write_text(yaml.safe_dump(frozen), encoding="utf-8")
    with pytest.raises(ConfigError):
        run_campaign(name="tinyfrozen", profile="full", out_root=out, configs=tiny_configs, protocols_path=str(path))


@pytest.mark.parametrize("n", [16, 48, 64, 96, 128, 256, 512])
def test_every_constellation_size_runs(n, sim_cfg, protocols, radio_cfg):
    world = World.orbital(Constellation(load_constellations(CONFIGS / "constellations.yaml")[n]), RadioModel(radio_cfg), True)
    scenario = ScenarioConfig(id=f"size{n}", n=n, lambda_node_pkt_s=0.5)
    tape = make_tape(sim_cfg, world, scenario, 0, 0.5, 1.5, 2.0)
    # B4 keeps this check short on N = 1024; flooding methods at scale are in tests/perf.
    observer = simulate(world, tape, sim_cfg, scenario, protocols.method("B4"), protocols, (0.5, 1.0, 0.5), 0)
    r = observer.result
    assert r["conservation_ok"]
    assert r["generated"] > 0
    assert r["delivered"] + r["lost"] + r["unfinished"] == r["generated"]
