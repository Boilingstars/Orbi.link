"""Short model pilot on seeds 90-91, excluded from search, validation and final series.

The selection rule is written before any run. Exact repeats are skipped. The chosen
queue mode, coalesce flag and high calibration load are stored with the model hash.
"""

from __future__ import annotations

import json
import shutil
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path

import yaml

from orbilink.config import ProfileTiming, ScenarioConfig, config_dir, load_sim
from orbilink.experiments import Campaign, Context, RunSpec, _execute_run, _write_progress, labeled_run_root
from orbilink.provenance import source_hash, stable_hash, write_json

RULE = {
    "queue_default": "raw",
    "keep_raw_unless": (
        "EMA reduces mean paired loop-loss share for both B3_threshold and O1, "
        "and does not worsen either method mean PDR by more than 0.5 pp, "
        "P95 delay by more than 10 percent, or push a previously feasible Stretch cell over the limit"
    ),
    "coalesce": "enable only if simultaneous records stay correct and announcements per second fall",
    "high_rho": "largest value in {0.30, 0.35, 0.40} that B3 passes together with every lower checked level on both seeds",
    "pass": {"pdr": 0.99, "stretch_violation_eps0.1": 0.05},
    "seeds": [90, 91],
}


def run_pilot(*, out_root: Path, configs: Path | None = None, jobs: int = 1, code: str = "pilot") -> dict:
    configs = Path(configs) if configs else config_dir()
    out_root = labeled_run_root(Path(out_root), "pilot", code)
    out_root.mkdir(parents=True, exist_ok=True)
    rule_path = out_root / "selection_rule.json"
    write_json(rule_path, RULE)

    ctx = Context(configs, configs / "protocols.yaml")
    campaign = Campaign("exp1", "smoke", out_root, configs, None, None, None, None, None, True, jobs, dry_run=True)
    campaign.dir = out_root / "runs_series"
    campaign.dir.mkdir(parents=True, exist_ok=True)
    (campaign.dir / "runs").mkdir(exist_ok=True)
    (campaign.dir / "logs").mkdir(exist_ok=True)

    timing = ProfileTiming(warmup_s=10.0, measure_s=20.0, drain_s=3.0)
    confirm = ProfileTiming(warmup_s=30.0, measure_s=60.0, drain_s=5.0)
    rows = _run_specs(campaign, _repro_smooth_specs(timing), jobs=jobs)
    snapshot_rows = _snapshot_check(campaign, ctx, timing, jobs=jobs)
    choice = _choose_queue(rows)
    coalesce_specs = _coalesce_specs(timing, choice["queue_estimate"])
    coalesce_rows = _run_specs(campaign, coalesce_specs, jobs=jobs)
    rows.extend(coalesce_rows)
    choice.update(_choose_coalesce(rows, choice["queue_estimate"]))
    range_specs = _range_specs(timing, choice["queue_estimate"], choice["orbi_coalesce"])
    range_rows = _run_specs(campaign, range_specs, jobs=jobs)
    rows.extend(range_rows)
    choice.update(_choose_rho(range_rows))
    write_json(out_root / "pilot_rows.json", rows)
    _check_tape_pairs(rows)

    if choice["reference_ok"]:
        confirm_specs = _confirm_specs(confirm, choice["high_rho"], choice["queue_estimate"], choice["orbi_coalesce"])
        confirm_rows = _run_specs(campaign, confirm_specs, jobs=jobs)
        choice["confirm"] = _confirm_ok(confirm_rows)
        choice["reference_ok"] = bool(choice["confirm"]["ok"])
        rows.extend(confirm_rows)
    else:
        choice["confirm"] = {"ok": False, "reason": "reference region failed on the short window"}

    choice["source_hash"] = source_hash()
    choice["model_hash"] = stable_hash({"sim": load_sim(configs / "sim.yaml"), "choice": {k: choice[k] for k in ("queue_estimate", "orbi_coalesce", "high_rho")}})
    choice["snapshot_check"] = snapshot_rows
    write_json(out_root / "choice.yaml.json", choice)
    (out_root / "choice.yaml").write_text(yaml.safe_dump(choice, sort_keys=False, allow_unicode=True), encoding="utf-8")
    _write_report(out_root, rows, choice)
    if choice["reference_ok"]:
        _freeze_configs(configs, out_root, choice)

    status = "ok" if choice["reference_ok"] else "reference_failed"
    return {"summary_line": f"pilot {status}: queue={choice['queue_estimate']} coalesce={choice['orbi_coalesce']} high_rho={choice['high_rho']} -> {out_root}",
            "failed": 0 if choice["reference_ok"] else 1, "choice": choice}


def apply_choice(configs: Path, choice_path: Path) -> None:
    choice = yaml.safe_load(Path(choice_path).read_text(encoding="utf-8"))
    _freeze_configs(Path(configs), Path(choice_path).parent, choice)


def _add(specs, seen, tag, scenario, method_id, seed, sim_over, timing):
    key = (scenario.id, method_id, seed, tuple(sorted((k, str(v)) for k, v in sim_over.items())))
    if key in seen:
        return

    seen.add(key)
    specs.append({"tag": tag, "scenario": scenario, "method_id": method_id, "seed": seed, "sim": sim_over, "timing": timing})


def _repro_smooth_specs(timing: ProfileTiming) -> list[dict]:
    specs = []
    seen = set()

    # Reproduction at rho=0.30, seed 90, original raw mode.
    for burst in (1.0, 1.25):
        for k in (0.0, 0.1):
            scenario = ScenarioConfig(id=f"repro_b{burst}_k{k}", n=96, rho=0.3, burst_multiplier=burst, background_interference_ratio=k)
            for method_id in ("B3_threshold", "O1"):
                _add(specs, seen, "repro", scenario, method_id, 90,
                     {"queue_estimate": "raw", "orbi_coalesce": False, "snapshot_interval_s": 0.25}, timing)

    # Smoothing on both seeds, k=0.1, both burst factors.
    for seed in (90, 91):
        for burst in (1.0, 1.25):
            scenario = ScenarioConfig(id=f"smooth_b{burst}", n=96, rho=0.3, burst_multiplier=burst, background_interference_ratio=0.1)
            for method_id in ("B3_threshold", "O1"):
                for mode in ("raw", "ema"):
                    _add(specs, seen, "smooth", scenario, method_id, seed,
                         {"queue_estimate": mode, "queue_ema_tau_s": 1.0, "orbi_coalesce": False, "snapshot_interval_s": 0.25}, timing)

    return specs


def _coalesce_specs(timing: ProfileTiming, queue_estimate: str) -> list[dict]:
    specs = []
    seen = set()
    for seed in (90, 91):
        for burst in (1.0, 1.25):
            scenario = ScenarioConfig(id=f"smooth_b{burst}", n=96, rho=0.3, burst_multiplier=burst, background_interference_ratio=0.1)
            _add(specs, seen, "coalesce", scenario, "O1", seed,
                 {"queue_estimate": queue_estimate, "queue_ema_tau_s": 1.0, "orbi_coalesce": True, "snapshot_interval_s": 0.25}, timing)

    return specs


def _range_specs(timing: ProfileTiming, queue_estimate: str, coalesce: bool) -> list[dict]:
    specs = []
    seen = set()
    for seed in (90, 91):
        for rho in (0.20, 0.30, 0.35, 0.40, 0.50):
            scenario = ScenarioConfig(id=f"range_r{rho}", n=96, rho=rho, burst_multiplier=1.0, background_interference_ratio=0.1)
            for method_id in ("B3_threshold", "B5", "O1"):
                _add(specs, seen, "range", scenario, method_id, seed,
                     {"queue_estimate": queue_estimate, "orbi_coalesce": coalesce, "snapshot_interval_s": 0.25}, timing)

    return specs


def _confirm_specs(timing: ProfileTiming, high_rho: float, queue_estimate: str, coalesce: bool) -> list[dict]:
    specs = []
    for seed in (90, 91):
        scenario = ScenarioConfig(id=f"confirm_r{high_rho}", n=96, rho=high_rho, burst_multiplier=1.0, background_interference_ratio=0.1)
        for method_id in ("B3_threshold", "O1"):
            specs.append({"tag": "confirm", "scenario": scenario, "method_id": method_id, "seed": seed,
                          "sim": {"queue_estimate": queue_estimate, "orbi_coalesce": coalesce}, "timing": timing})

    return specs


def _snapshot_check(campaign: Campaign, ctx: Context, timing: ProfileTiming, jobs: int = 1) -> list[dict]:
    scenario = ScenarioConfig(id="snap_default", n=96, rho=0.3, burst_multiplier=1.0, background_interference_ratio=0.1)
    specs = []
    for interval in (0.25, 5.0):
        specs.append({"tag": "snapshot", "scenario": replace(scenario, id=f"snap_{interval}"), "method_id": "B3_threshold",
                      "seed": 90, "sim": {"snapshot_interval_s": interval, "queue_estimate": "raw", "orbi_coalesce": False},
                      "timing": timing})

    return _run_specs(campaign, specs, jobs=jobs)


def _pilot_worker(payload: dict) -> dict:
    ctx = Context(Path(payload["configs"]), Path(payload["protocols"]))
    ctx.sim = replace(ctx.sim, **payload["sim"])
    method = ctx.protocols.method(payload["method_id"])
    spec = RunSpec("pilot", "research", payload["scenario"], method, payload["seed"], payload["timing"], payload["tag"])
    source = source_hash()
    run_id = spec.run_id(ctx, source)
    result = _execute_run(ctx, spec, run_id, Path(payload["series_dir"]), Path(payload["out_root"]))
    metrics = {}
    metrics_path = Path(payload["series_dir"]) / "runs" / run_id / "metrics.json"
    if metrics_path.exists():
        metrics = json.loads(metrics_path.read_text(encoding="utf-8")).get("row") or {}

    over = payload["sim"]
    scenario = payload["scenario"]
    return {"tag": payload["tag"], "run_id": run_id, "status": result["status"], "method": payload["method_id"],
            "seed": payload["seed"], "scenario": scenario.id, "rho": scenario.rho,
            "burst_multiplier": scenario.burst_multiplier, "k": scenario.background_interference_ratio,
            "queue_estimate": over.get("queue_estimate", "raw"), "orbi_coalesce": over.get("orbi_coalesce", False),
            **{k: metrics.get(k) for k in (
                "pdr", "delay_p95_ms", "stretch_violation_eps0.1", "lost", "lost_loop", "lost_buffer_overflow",
                "lost_max_age", "loop_revisits", "control_traffic_bps_per_node", "updates_initiated_per_s",
                "records_initiated_per_s", "retransmissions", "ack_packets", "tape_hash", "generated")}}


def _run_specs(campaign: Campaign, specs: list[dict], jobs: int = 1) -> list[dict]:
    payloads = []
    for item in specs:
        payloads.append({
            "configs": str(campaign.configs),
            "protocols": str(campaign.ctx.protocols_path),
            "series_dir": str(campaign.dir),
            "out_root": str(campaign.out_root),
            "sim": dict(item["sim"]),
            "method_id": item["method_id"],
            "seed": item["seed"],
            "scenario": item["scenario"],
            "timing": item["timing"],
            "tag": item["tag"],
        })
        _write_progress(campaign.out_root, {"event": "queued", "experiment": "pilot", "method": item["method_id"], "seed": item["seed"]})

    if jobs <= 1 or len(payloads) <= 1:
        return [_pilot_worker(payload) for payload in payloads]

    rows = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_pilot_worker, payload) for payload in payloads]
        for fut in as_completed(futures):
            rows.append(fut.result())

    return rows


def _choose_queue(rows: list[dict]) -> dict:
    smooth = [r for r in rows if r["tag"] == "smooth" and r["status"] == "ok"]
    keep_raw = False
    reasons = []
    for method in ("B3_threshold", "O1"):
        raw = [r for r in smooth if r["method"] == method and r["queue_estimate"] == "raw"]
        ema = [r for r in smooth if r["method"] == method and r["queue_estimate"] == "ema"]
        paired = _pair(raw, ema)
        if not paired:
            keep_raw = True
            reasons.append(f"{method}: missing paired smoothing rows")
            continue

        loop_raw = _mean([_loop_share(a) for a, _b in paired])
        loop_ema = _mean([_loop_share(b) for _a, b in paired])
        if loop_ema is None or loop_raw is None or not (loop_ema < loop_raw):
            keep_raw = True
            reasons.append(f"{method}: EMA did not reduce loop-loss share ({loop_raw} -> {loop_ema})")

        pdr_raw = _mean([a["pdr"] for a, _b in paired])
        pdr_ema = _mean([b["pdr"] for _a, b in paired])
        if pdr_raw is not None and pdr_ema is not None and (pdr_raw - pdr_ema) > 0.005:
            keep_raw = True
            reasons.append(f"{method}: EMA PDR drop {(pdr_raw - pdr_ema) * 100:.3f} pp")

        d_raw = _mean([a["delay_p95_ms"] for a, _b in paired])
        d_ema = _mean([b["delay_p95_ms"] for _a, b in paired])
        if d_raw and d_ema and d_ema > 1.10 * d_raw:
            keep_raw = True
            reasons.append(f"{method}: EMA P95 delay grew more than 10%")

        for a, b in paired:
            raw_ok = a.get("stretch_violation_eps0.1") is not None and a["stretch_violation_eps0.1"] <= 0.05
            ema_bad = b.get("stretch_violation_eps0.1") is None or b["stretch_violation_eps0.1"] > 0.05
            if raw_ok and ema_bad:
                keep_raw = True
                reasons.append(f"{method}: EMA left the Stretch limit on {a['scenario']} seed {a['seed']}")

    queue_estimate = "raw" if keep_raw else "ema"
    return {"queue_estimate": queue_estimate, "reasons": reasons, "rule": RULE}


def _choose_coalesce(rows: list[dict], queue_estimate: str) -> dict:
    base = [r for r in rows if r["method"] == "O1" and r["queue_estimate"] == queue_estimate and not r["orbi_coalesce"]
            and r["tag"] in ("smooth", "repro") and r["status"] == "ok"]
    coal = [r for r in rows if r["tag"] == "coalesce" and r["status"] == "ok"]
    paired = []
    for a in coal:
        match = [b for b in base if b["seed"] == a["seed"] and b["scenario"] == a["scenario"]]
        if match:
            paired.append((match[0], a))

    enable = False
    reason = "no paired coalesce rows"
    if paired:
        upd_before = _mean([a["updates_initiated_per_s"] for a, _b in paired])
        upd_after = _mean([b["updates_initiated_per_s"] for _a, b in paired])
        pdr_before = _mean([a["pdr"] for a, _b in paired])
        pdr_after = _mean([b["pdr"] for _a, b in paired])
        rec_before = _mean([a["records_initiated_per_s"] for a, _b in paired])
        rec_after = _mean([b["records_initiated_per_s"] for _a, b in paired])
        traffic_gain = upd_before is not None and upd_after is not None and upd_after < upd_before
        pdr_ok = pdr_before is None or pdr_after is None or (pdr_before - pdr_after) <= 0.005
        enable = bool(traffic_gain and pdr_ok)
        reason = (f"updates/s {upd_before} -> {upd_after}, records/s {rec_before} -> {rec_after}, "
                  f"pdr {pdr_before} -> {pdr_after}")

    return {"orbi_coalesce": enable, "coalesce": {"enable": enable, "reason": reason, "pairs": len(paired)}}


def _choose_rho(range_rows: list[dict]) -> dict:
    high_rho = None
    reasons = []
    range_rows = [r for r in range_rows if r["tag"] == "range" and r["method"] == "B3_threshold" and r["status"] == "ok"]
    for rho in (0.30, 0.35, 0.40):
        needed = [0.20, 0.30, 0.35, 0.40]
        needed = [x for x in needed if x <= rho]
        ok = True
        for level in needed:
            for seed in (90, 91):
                match = [r for r in range_rows if abs(r["rho"] - level) < 1e-12 and r["seed"] == seed]
                if not match or not _passes(match[0]):
                    ok = False

        if ok:
            high_rho = rho

    reference_ok = high_rho is not None
    if high_rho is None:
        high_rho = 0.30
        reasons.append("B3 did not pass the reference region on both seeds")

    return {"high_rho": high_rho, "reference_ok": reference_ok, "rho_reasons": reasons}


def _check_tape_pairs(rows: list[dict]) -> None:
    groups = {}
    for row in rows:
        groups.setdefault((row["scenario"], row["seed"], row["burst_multiplier"], row["k"]), []).append(row)

    for key, items in groups.items():
        hashes = {item.get("tape_hash") for item in items if item.get("tape_hash")}
        generated = {item.get("generated") for item in items if item.get("generated") is not None}
        if len(hashes) > 1 or len(generated) > 1:
            raise RuntimeError(f"pilot tape mismatch for {key}: hashes={hashes} generated={generated}")


def _passes(row: dict) -> bool:
    pdr = row.get("pdr")
    viol = row.get("stretch_violation_eps0.1")
    return pdr is not None and viol is not None and pdr >= 0.99 and viol <= 0.05


def _pair(raw, ema):
    out = []
    for a in raw:
        match = [b for b in ema if b["seed"] == a["seed"] and b["scenario"] == a["scenario"] and b["method"] == a["method"]]
        if match:
            out.append((a, match[0]))

    return out


def _loop_share(row: dict) -> float | None:
    generated = row.get("generated") or 0
    if not generated:
        return 0.0

    return (row.get("lost_loop") or 0) / generated


def _mean(values):
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def _confirm_ok(rows: list[dict]) -> dict:
    b3 = [r for r in rows if r["method"] == "B3_threshold"]
    ok = bool(b3) and all(r["status"] == "ok" and _passes(r) for r in b3)
    return {"ok": ok, "rows": [{k: r.get(k) for k in ("method", "seed", "pdr", "stretch_violation_eps0.1")} for r in rows]}


def _write_report(out_root: Path, rows: list[dict], choice: dict) -> None:
    lines = ["# Пилот модели", "", f"Выбор: queue={choice['queue_estimate']}, coalesce={choice['orbi_coalesce']}, high_rho={choice['high_rho']}",
             f"Опорная область подтверждена: {choice['reference_ok']}", ""]
    for reason in choice.get("reasons") or []:
        lines.append(f"- {reason}")

    lines += ["", "## Прогоны", ""]
    for row in rows:
        lines.append(
            f"{row['tag']} {row['scenario']} {row['method']} s{row['seed']} {row['queue_estimate']} "
            f"pdr={row.get('pdr')} viol={row.get('stretch_violation_eps0.1')} loop={row.get('lost_loop')} "
            f"upd/s={row.get('updates_initiated_per_s')} rec/s={row.get('records_initiated_per_s')}"
        )

    (out_root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _freeze_configs(configs: Path, out_root: Path, choice: dict) -> None:
    overlay = out_root / "configs"
    if overlay.exists():
        shutil.rmtree(overlay)

    shutil.copytree(configs, overlay)
    sim = yaml.safe_load((overlay / "sim.yaml").read_text(encoding="utf-8"))
    sim["queue_estimate"] = choice["queue_estimate"]
    sim["orbi_coalesce"] = bool(choice["orbi_coalesce"])
    (overlay / "sim.yaml").write_text(yaml.safe_dump(sim, sort_keys=False, allow_unicode=True), encoding="utf-8")
    exp6 = yaml.safe_load((overlay / "experiments" / "exp6.yaml").read_text(encoding="utf-8"))
    for series in exp6["series"]:
        for level in series["levels"]:
            if level.get("id") == "high":
                level["rho"] = float(choice["high_rho"])

            if level.get("id") in ("moderate", "high", "failures"):
                level["background_interference_ratio"] = 0.1

    (overlay / "experiments" / "exp6.yaml").write_text(yaml.safe_dump(exp6, sort_keys=False, allow_unicode=True), encoding="utf-8")
    # Keep the repository configs aligned with the frozen pilot choice.
    repo_sim = yaml.safe_load((configs / "sim.yaml").read_text(encoding="utf-8"))
    repo_sim["queue_estimate"] = choice["queue_estimate"]
    repo_sim["orbi_coalesce"] = bool(choice["orbi_coalesce"])
    (configs / "sim.yaml").write_text(yaml.safe_dump(repo_sim, sort_keys=False, allow_unicode=True), encoding="utf-8")
    repo_exp6 = yaml.safe_load((configs / "experiments" / "exp6.yaml").read_text(encoding="utf-8"))
    for series in repo_exp6["series"]:
        for level in series["levels"]:
            if level.get("id") == "high":
                level["rho"] = float(choice["high_rho"])

            if level.get("id") in ("moderate", "high", "failures"):
                level["background_interference_ratio"] = 0.1

    (configs / "experiments" / "exp6.yaml").write_text(yaml.safe_dump(repo_exp6, sort_keys=False, allow_unicode=True), encoding="utf-8")
