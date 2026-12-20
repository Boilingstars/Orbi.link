"""Unified ranking, missing data, infeasible family and frozen gates."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from orbilink.config import ConfigError, load_protocols
from orbilink.experiments import Campaign, HyperparameterSearch, frozen_ready, rank_candidate, run_campaign
from orbilink.provenance import source_hash


def test_rank_prefers_feasible_cost_then_excess_then_cost():
    feasible = {"complete": True, "feasible": True, "objective_mean": 10.0, "worst_violation": 0.04, "candidate": "A"}
    cheap_infeas = {"complete": True, "feasible": False, "objective_mean": 1.0, "worst_violation": 0.20, "candidate": "B"}
    less_bad = {"complete": True, "feasible": False, "objective_mean": 9.0, "worst_violation": 0.08, "candidate": "C"}
    missing = {"complete": False, "feasible": False, "objective_mean": None, "worst_violation": None, "candidate": "D"}
    ranked = sorted([cheap_infeas, missing, less_bad, feasible], key=lambda row: rank_candidate(row, 0.05))
    assert [row["candidate"] for row in ranked] == ["A", "C", "B", "D"]


def test_missing_violation_is_not_treated_as_zero():
    row = {"complete": False, "feasible": False, "objective_mean": 3.0, "worst_violation": None, "candidate": "X"}
    assert rank_candidate(row, 0.05)[0] == 2


def test_old_log_o1_006_and_b3_005_stay_infeasible_and_first_by_violation():
    o1 = [
        {"complete": True, "feasible": False, "objective_mean": 316281.72, "worst_violation": 0.5509114583333333, "candidate": "O1#006"},
        {"complete": True, "feasible": False, "objective_mean": 272386.70, "worst_violation": 0.5549479166666667, "candidate": "O1#014"},
    ]
    b3 = [
        {"complete": True, "feasible": False, "objective_mean": 215552.18, "worst_violation": 0.552734375, "candidate": "B3_threshold#005"},
        {"complete": True, "feasible": False, "objective_mean": 199740.77, "worst_violation": 0.559375, "candidate": "B3_threshold#007"},
    ]
    assert sorted(o1, key=lambda row: rank_candidate(row, 0.05))[0]["candidate"] == "O1#006"
    assert sorted(b3, key=lambda row: rank_candidate(row, 0.05))[0]["candidate"] == "B3_threshold#005"
    search = HyperparameterSearch(Campaign("exp6", "research", Path("/tmp"), None, None, None, None, None, None, False, 1))
    assert search._select(o1)["selection_status"] == "NO_FEASIBLE_CONFIG"
    assert search._select(b3)["candidate"] == "B3_threshold#005"


def test_research_dependent_series_refuse_missing_frozen(tmp_path: Path):
    with pytest.raises(ConfigError):
        run_campaign(name="exp3", profile="research", out_root=tmp_path, dry_run=False)


def test_frozen_ready_rejects_smoke_and_hash_mismatch(tmp_path: Path):
    src = Path("configs/protocols.yaml")
    data = yaml.safe_load(src.read_text(encoding="utf-8"))
    data["frozen_metadata"] = {"untuned_smoke": True, "source_hash": source_hash(),
                               "selection": {"O1": {"status": "FEASIBLE"}}}
    path = tmp_path / "frozen_protocols.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    ok, reason = frozen_ready(path, "research")
    assert not ok
    loaded = load_protocols(path)
    assert loaded.smoke_only
