"""Analytical B3/B5/O3 modes and the N-dependent reference period.

T_N = clip(T_ref * N / N_ref, period_min, period_max). O3 uses the existing dual
threshold with alpha = beta = gamma = 0 and period0_s = T_N. B3 and B5 keep their
absolute thresholds and use the same T_N for refresh or weight period.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import yaml

from orbilink.config import ConfigError, MethodConfig, config_dir, load_protocols
from orbilink.provenance import source_hash, stable_hash


MODE_ORDER = ("precise", "balanced", "economy")
FAMILY_ORDER = ("B3", "B5", "O3")


def load_analytical(path: str | Path | None = None) -> dict:
    path = Path(path) if path else config_dir() / "analytical.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: analytical config must be a mapping")

    required = {"n_ref", "w_ref_s", "period_min_s", "period_max_s", "theta_min_s", "theta_max_s",
                "expiry_factor", "lifetime_factor", "period_floor_s", "modes", "representatives"}
    missing = required - set(data)
    if missing:
        raise ConfigError(f"{path}: missing keys {sorted(missing)}")

    if float(data["w_ref_s"]) <= 0.0:
        raise ConfigError("analytical.w_ref_s must be positive")

    modes = data["modes"]
    if set(modes) != set(MODE_ORDER):
        raise ConfigError(f"analytical.modes must be {list(MODE_ORDER)}")

    for name, body in modes.items():
        if float(body["theta_ref_s"]) <= 0.0 or float(body["t_ref_s"]) <= 0.0:
            raise ConfigError(f"analytical.modes.{name} needs positive theta_ref_s and t_ref_s")

    return data


def period_n(n: int, t_ref_s: float, cfg: dict | None = None) -> float:
    cfg = cfg or load_analytical()
    raw = float(t_ref_s) * float(n) / float(cfg["n_ref"])
    return min(float(cfg["period_max_s"]), max(float(cfg["period_min_s"]), raw))


def epsilon(theta_ref_s: float, cfg: dict | None = None) -> float:
    cfg = cfg or load_analytical()
    return float(theta_ref_s) / float(cfg["w_ref_s"])


def method_id(family: str, mode: str) -> str:
    return f"{family}_{mode}"


def resolve_method(method: MethodConfig, n: int, cfg: dict | None = None) -> MethodConfig:
    mode = method.params.get("analytical_mode")
    family = method.params.get("analytical_family")
    if not mode and not family:
        return method

    if mode not in MODE_ORDER or family not in FAMILY_ORDER:
        raise ConfigError(f"{method.method_id}: analytical_family/mode must be one of {FAMILY_ORDER}/{MODE_ORDER}")

    cfg = cfg or load_analytical()
    body = cfg["modes"][mode]
    theta = float(body["theta_ref_s"])
    t_n = period_n(n, float(body["t_ref_s"]), cfg)
    lifetime = float(cfg["lifetime_factor"]) * t_n
    params = _resolved_params(family, mode, theta, t_n, lifetime, cfg)
    return replace(method, params=params, tuned=True)


def resolve_methods(methods: list[MethodConfig], n: int, cfg: dict | None = None) -> list[MethodConfig]:
    cfg = cfg or load_analytical()
    return [resolve_method(method, n, cfg) for method in methods]


def analytical_method_ids() -> list[str]:
    return [method_id(family, mode) for family in FAMILY_ORDER for mode in MODE_ORDER]


def representative_ids(cfg: dict | None = None) -> dict[str, str]:
    cfg = cfg or load_analytical()
    return {family: method_id(family, cfg["representatives"][family]) for family in FAMILY_ORDER}


def comparison_methods(cfg: dict | None = None) -> list[str]:
    reps = representative_ids(cfg)
    return [reps["B3"], "B4", reps["B5"], "O3_precise", "O3_balanced", "O3_economy"]


def write_analytical_freeze(configs: Path, out_path: Path, *, queue_estimate: str, profile: str) -> Path:
    configs = Path(configs)
    cfg = load_analytical(configs / "analytical.yaml")
    protocols = load_protocols(configs / "protocols.yaml")
    base = yaml.safe_load((configs / "protocols.yaml").read_text(encoding="utf-8"))
    methods = base["methods"]
    for family in FAMILY_ORDER:
        for mode in MODE_ORDER:
            mid = method_id(family, mode)
            if mid not in methods:
                raise ConfigError(f"protocols.yaml is missing analytical method {mid}")

    reps = representative_ids(cfg)
    methods[reps["B3"]] = {**methods[reps["B3"]], "tuned": True}
    methods[reps["B5"]] = {**methods[reps["B5"]], "tuned": True}
    for mode in MODE_ORDER:
        methods[method_id("O3", mode)] = {**methods[method_id("O3", mode)], "tuned": True}

    # Keep the original B3/B5/O1/O2/O3 entries so Exp1 and optional Exp6 stay reproducible.
    base["methods"] = methods
    base["frozen_metadata"] = {
        "kind": "analytical",
        "source_hash": source_hash(),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": profile,
        "queue_estimate": queue_estimate,
        "n_ref": cfg["n_ref"],
        "w_ref_s": cfg["w_ref_s"],
        "modes": deepcopy(cfg["modes"]),
        "representatives": reps,
        "representative_rule": "a priori balanced; Exp6 is optional and was not used for selection",
        "selection": {family: {"candidate": reps[family], "status": "ANALYTICAL"} for family in FAMILY_ORDER},
        "untuned_smoke": False,
        "calibration_complete": True,
        "partial": False,
        "analytical_hash": stable_hash(cfg),
        "protocol_ids": analytical_method_ids(),
        "base_methods": sorted(protocols.methods),
    }
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(yaml.safe_dump(base, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out_path


EXP3_METHOD_IDS = ("B3", "B4", "B5", "B6", "O3")


def write_exp3_freeze(configs: Path, out_path: Path, *, queue_estimate: str, profile: str) -> Path:
    """Compact freeze of the five Exp3 methods; analytical modes stay available elsewhere."""
    configs = Path(configs)
    protocols = load_protocols(configs / "protocols.yaml")
    base = yaml.safe_load((configs / "protocols.yaml").read_text(encoding="utf-8"))
    missing = [mid for mid in EXP3_METHOD_IDS if mid not in base["methods"]]
    if missing:
        raise ConfigError(f"protocols.yaml is missing Exp3 methods {missing}")

    for mid in EXP3_METHOD_IDS:
        base["methods"][mid] = {**base["methods"][mid], "tuned": True}

    base["frozen_metadata"] = {
        "kind": "exp3_fixed",
        "source_hash": source_hash(),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": profile,
        "queue_estimate": queue_estimate,
        "selection_rule": "pilot seeds 204-205 chose theta0=0.060 s and T_weight=120 s; "
                          "B5/B6 taken from results/exp3_pre_b5b6; B3 matches B5 weight refresh",
        "selection": {mid: {"candidate": mid, "status": "FIXED"} for mid in EXP3_METHOD_IDS},
        "untuned_smoke": False,
        "calibration_complete": True,
        "partial": False,
        "protocol_ids": list(EXP3_METHOD_IDS),
        "base_methods": sorted(protocols.methods),
    }
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(yaml.safe_dump(base, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out_path


def runtime_stats(sim, spec) -> dict:
    params = spec.method.params
    row = {
        "analytical_mode": params.get("analytical_mode"),
        "analytical_family": params.get("analytical_family"),
        "theta_ref_s": params.get("theta_ref_s", params.get("weight_threshold_s", (params.get("threshold") or {}).get("theta0_s"))),
        "t_n_s": params.get("t_n_s", params.get("refresh_s", params.get("weight_period_s", params.get("period_s")))),
        "queue_estimate": getattr(getattr(sim, "cfg", None), "queue_estimate", None),
        "queue_ema_tau_s": getattr(getattr(sim, "cfg", None), "queue_ema_tau_s", None),
    }
    periods = []
    thetas = []
    for protocol in getattr(sim, "protocols", []) or []:
        threshold = getattr(protocol, "threshold", None)
        if threshold is None:
            continue

        period_map = getattr(threshold, "period", None)
        theta_map = getattr(threshold, "theta", None)
        if isinstance(period_map, dict):
            periods.extend(float(v) for v in period_map.values())

        if isinstance(theta_map, dict):
            thetas.extend(float(v) for v in theta_map.values())

    if periods:
        row["t_e_mean_s"] = sum(periods) / len(periods)
        row["t_e_min_s"] = min(periods)
        row["t_e_max_s"] = max(periods)
    else:
        row["t_e_mean_s"] = None
        row["t_e_min_s"] = None
        row["t_e_max_s"] = None

    if thetas:
        ordered = sorted(thetas)
        row["theta_e_mean_s"] = sum(thetas) / len(thetas)
        row["theta_e_min_s"] = min(thetas)
        row["theta_e_max_s"] = max(thetas)
        row["theta_e_median_s"] = ordered[len(ordered) // 2]
        row["theta_e_p95_s"] = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
        theta_max = (params.get("threshold") or {}).get("theta_max_s")
        row["theta_e_sat_fraction"] = (
            sum(1 for value in thetas if theta_max is not None and value >= float(theta_max) - 1e-15) / len(thetas)
        )
    else:
        row["theta_e_mean_s"] = None
        row["theta_e_min_s"] = None
        row["theta_e_max_s"] = None
        row["theta_e_median_s"] = None
        row["theta_e_p95_s"] = None
        row["theta_e_sat_fraction"] = None

    row["w_ref_s"] = (params.get("threshold") or {}).get("w_ref_s")
    return row


def _resolved_params(family: str, mode: str, theta: float, t_n: float, lifetime: float, cfg: dict) -> dict:
    common = {
        "analytical_family": family,
        "analytical_mode": mode,
        "theta_ref_s": theta,
        "t_n_s": t_n,
        "epsilon": epsilon(theta, cfg),
    }
    if family == "B3":
        return {
            **common,
            "refresh_s": t_n,
            "weight_threshold_s": theta,
            "min_ls_interval_s": 0.5,
            "max_age_s": lifetime,
        }

    if family == "B5":
        return {
            **common,
            "weight_threshold_s": theta,
            "weight_period_s": t_n,
            "weight_validity_s": lifetime,
            "avail_refresh_s": t_n,
        }

    return {
        **common,
        "period_s": t_n,
        "avail_period_s": t_n,
        "expiry_factor": float(cfg["expiry_factor"]),
        "threshold": {
            "kind": "dual",
            "theta0_s": theta,
            "alpha": 0.0,
            "beta": 0.0,
            "gamma": 0.0,
            "theta_min_s": float(cfg["theta_min_s"]),
            "theta_max_s": float(cfg["theta_max_s"]),
            "feature_interval_s": 1.0,
            "ema_tau_s": 5.0,
            "period0_s": t_n,
            "w_ref_s": float(cfg["w_ref_s"]),
            "period_min_s": float(cfg["period_floor_s"]),
        },
    }
