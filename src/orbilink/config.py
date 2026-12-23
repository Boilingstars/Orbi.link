"""Strict YAML configuration for radio, constellations, simulation, protocols and experiments.

Every YAML file maps onto frozen dataclasses. An unknown key raises ``ConfigError``
so a typo cannot fall back to a default silently. Units are SI. Gains, losses and
SNR thresholds are written in dB in YAML and exposed as linear values by properties.
"""

from __future__ import annotations

import math
import re
from dataclasses import MISSING, dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml

BOLTZMANN_J_PER_K = 1.380649e-23

RADIO_PROFILES = ("rf_parametric", "nominal_capped")
TRAFFIC_PROFILES = ("uniform", "hotspot")
FRAMING_PROFILES = ("abstract", "rfc_like")


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class RadioConfig:
    profile: str
    tx_power_w: float
    tx_gain_dbi: float
    rx_gain_dbi: float
    frequency_hz: float
    bandwidth_hz: float
    system_noise_temp_k: float
    extra_loss_db: float
    efficiency: float
    snr_min_db: float
    rate_cap_bps: float | None
    nominal_rate_bps: float | None
    max_range_m: float
    los_margin_m: float
    processing_delay_s: float
    max_doppler_hz: float | None = None
    source: str = ""

    def __post_init__(self) -> None:
        if self.profile not in RADIO_PROFILES:
            raise ConfigError(f"radio.profile must be one of {RADIO_PROFILES}, got {self.profile!r}")

        if not 0.0 < self.efficiency <= 1.0:
            raise ConfigError("radio.efficiency must be in (0, 1]")

        if self.profile == "nominal_capped" and not self.nominal_rate_bps:
            raise ConfigError("nominal_capped profile needs nominal_rate_bps")

        for name in ("tx_power_w", "frequency_hz", "bandwidth_hz", "system_noise_temp_k", "max_range_m"):
            if getattr(self, name) <= 0.0:
                raise ConfigError(f"radio.{name} must be positive")

    @property
    def tx_gain(self) -> float:
        return db_to_linear(self.tx_gain_dbi)

    @property
    def rx_gain(self) -> float:
        return db_to_linear(self.rx_gain_dbi)

    @property
    def extra_loss(self) -> float:
        return db_to_linear(self.extra_loss_db)

    @property
    def snr_min(self) -> float:
        return db_to_linear(self.snr_min_db)

    @property
    def noise_power_w(self) -> float:
        return BOLTZMANN_J_PER_K * self.system_noise_temp_k * self.bandwidth_hz


@dataclass(frozen=True)
class ConstellationSpec:
    name: str
    n: int
    planes: int
    sats_per_plane: int
    phasing: int
    altitude_m: float
    inclination_deg: float
    terminals_per_sat: int
    interplane_max_abs_lat_deg: float

    def __post_init__(self) -> None:
        if self.planes * self.sats_per_plane != self.n:
            raise ConfigError(f"{self.name}: planes*sats_per_plane={self.planes * self.sats_per_plane} != n={self.n}")

        if not 0 <= self.phasing < max(self.planes, 1):
            raise ConfigError(f"{self.name}: phasing must be in [0, planes)")

        if self.terminals_per_sat > 4:
            raise ConfigError(f"{self.name}: at most four ISL terminals are modelled")


@dataclass(frozen=True)
class SimConfig:
    orbit_step_s: float
    observation_interval_s: float
    spf_min_interval_s: float
    payload_bytes: int
    buffer_bytes: int
    ttl_hops: int
    max_packet_age_s: float
    max_visits_per_node: int
    detect_down_delay_s: float
    detect_up_delay_s: float
    detect_geometry_delay_s: float
    hello_interval_s: float
    hello_enabled: bool
    control_priority: bool
    framing_profile: str
    snapshot_interval_s: float
    stretch_sources: int
    stretch_destinations: int
    accuracy_nodes: int
    timeseries_interval_s: float
    model_version: int
    reservoir_size: int
    convergence_nodes: int = 128
    convergence_max_active: int = 64
    queue_estimate: str = "raw"
    queue_ema_tau_s: float = 1.0
    orbi_coalesce: bool = False
    loop_sample_limit: int = 32

    def __post_init__(self) -> None:
        if self.framing_profile not in FRAMING_PROFILES:
            raise ConfigError(f"sim.framing_profile must be one of {FRAMING_PROFILES}")

        if self.queue_estimate not in ("raw", "ema"):
            raise ConfigError("sim.queue_estimate must be 'raw' or 'ema'")

        if self.queue_ema_tau_s <= 0.0:
            raise ConfigError("sim.queue_ema_tau_s must be positive")

        if self.loop_sample_limit < 0:
            raise ConfigError("sim.loop_sample_limit must be >= 0")

        for name in ("orbit_step_s", "observation_interval_s", "snapshot_interval_s", "hello_interval_s"):
            if getattr(self, name) <= 0.0:
                raise ConfigError(f"sim.{name} must be positive")


@dataclass(frozen=True)
class FloodingConfig:
    ack_timeout_s: float
    max_retries: int
    default_hop_limit: int
    dedup_window: int


@dataclass(frozen=True)
class MethodConfig:
    method_id: str
    protocol: str
    status: str
    params: dict
    description: str = ""
    tuned: bool = False


@dataclass(frozen=True)
class ProtocolSet:
    flooding: FloodingConfig
    methods: dict
    source_file: str = ""
    frozen: bool = False
    smoke_only: bool = False
    metadata: dict = field(default_factory=dict)

    def method(self, method_id: str) -> MethodConfig:
        if method_id not in self.methods:
            raise ConfigError(f"unknown method {method_id!r}; known: {sorted(self.methods)}")

        return self.methods[method_id]


@dataclass(frozen=True)
class ScenarioConfig:
    id: str
    n: int
    dynamic: bool = True
    radio: str = "rf"
    rho: float = 0.3
    lambda_node_pkt_s: float | None = None
    burst_multiplier: float = 1.0
    burst_period_s: float = 10.0
    traffic_profile: str = "uniform"
    hotspot_fraction: float = 0.5
    hotspot_count: int = 4
    background_interference_ratio: float = 0.0
    interference_ratio: float = 0.0
    interference_rate_per_orbit: float = 0.0
    interference_duration_frac: float = 0.01
    isl_failure_rate_per_orbit: float = 0.0
    isl_failure_duration_frac: float = 0.01
    sat_failure_rate_per_orbit: float = 0.0
    sat_failure_duration_frac: float = 0.01
    scheduled_isl_failures: tuple = ()
    scheduled_sat_failures: tuple = ()
    orbit_error_rad: float = 0.0
    buffer_bytes: int | None = None
    series: str = ""
    level: str = ""
    phase_s: float = 0.0
    window_index: int = 0

    def __post_init__(self) -> None:
        if self.traffic_profile not in TRAFFIC_PROFILES:
            raise ConfigError(f"scenario {self.id}: traffic_profile must be one of {TRAFFIC_PROFILES}")

        if self.radio not in ("rf", "nominal"):
            raise ConfigError(f"scenario {self.id}: radio must be 'rf' or 'nominal'")

        if self.burst_multiplier < 1.0:
            raise ConfigError(f"scenario {self.id}: burst_multiplier must be >= 1")

        # A scheduled failure starts at start_s, or at start_frac of the measurement window.
        for spec in self.scheduled_isl_failures + self.scheduled_sat_failures:
            if set(spec) - {"start_s", "start_frac", "duration_s", "pick"}:
                raise ConfigError(f"scenario {self.id}: scheduled failure keys are start_s | start_frac, duration_s, pick")

            if ("start_s" in spec) == ("start_frac" in spec) or "duration_s" not in spec:
                raise ConfigError(f"scenario {self.id}: a scheduled failure needs duration_s and exactly one of start_s, start_frac")


@dataclass(frozen=True)
class ProfileTiming:
    """Windows of one run profile; ``sizes`` and ``levels`` optionally narrow the series grid."""

    warmup_s: float
    drain_s: float
    measure_s: float | None = None
    measure_orbits: float | None = None
    static_measure_s: float | None = None
    static_failure_measure_s: float | None = None
    failure_measure_s: float | None = None
    phase_windows: int | None = None
    phase_pairs: bool = False
    sizes: tuple | None = None
    levels: tuple | None = None

    def __post_init__(self) -> None:
        if (self.measure_s is None) == (self.measure_orbits is None):
            raise ConfigError("profile timing needs exactly one of measure_s or measure_orbits")

        for name in ("sizes", "levels"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, tuple(value))


@dataclass(frozen=True)
class SeriesConfig:
    id: str
    sizes: tuple
    levels: tuple
    base: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ExperimentConfig:
    name: str
    stage: str
    description: str
    requires_frozen: bool
    methods: tuple
    seeds: dict
    profiles: dict
    scenario_defaults: dict
    series: tuple
    search: dict = field(default_factory=dict)
    sweep: dict = field(default_factory=dict)
    historical: bool = False
    legacy: dict = field(default_factory=dict)

    def scenarios(self, profile: str) -> list[ScenarioConfig]:
        if profile not in self.profiles:
            raise ConfigError(f"{self.name}: unknown profile {profile!r}")

        # Expand every series level over its sizes, defaults first, level last.
        timing = self.profiles[profile]
        out: list[ScenarioConfig] = []
        for series in self.series:
            for level in series.levels:
                level = dict(level)
                level_id = level.pop("id")
                if timing.levels is not None and level_id not in timing.levels:
                    continue

                pinned = "n" in level
                if pinned:
                    sizes = (int(level["n"]),)
                elif timing.sizes is not None:
                    sizes = timing.sizes
                else:
                    sizes = series.sizes

                for n in sizes:
                    merged = {**self.scenario_defaults, **series.base, **level, "n": int(n)}
                    merged["id"] = level_id if pinned else f"{level_id}_N{n}"
                    merged["series"] = series.id
                    merged["level"] = level_id
                    out.append(scenario_from_mapping(merged, f"{self.name}/{series.id}/{level_id}"))

        return out


def load_radio(path: str | Path) -> RadioConfig:
    return _strict(RadioConfig, _read_yaml(path), str(path))


def load_constellations(path: str | Path) -> dict[int, ConstellationSpec]:
    data = _read_yaml(path)
    _check_keys(data, {"shell", "sizes"}, str(path))

    shell = data["shell"]
    _check_keys(shell, {"altitude_m", "inclination_deg", "terminals_per_sat", "interplane_max_abs_lat_deg"}, f"{path}:shell")

    # Merge the common shell into every per-size layout; a size may override a shell key.
    specs: dict[int, ConstellationSpec] = {}
    for n_key, layout in data["sizes"].items():
        n = int(n_key)
        layout = dict(layout)
        layout.pop("note", None)
        _check_keys(layout, {"planes", "sats_per_plane", "phasing", *shell}, f"{path}:sizes.{n}")
        specs[n] = ConstellationSpec(name=f"walker_delta_N{n}", n=n, **{**shell, **layout})

    return specs


def load_sim(path: str | Path) -> SimConfig:
    return _strict(SimConfig, _read_yaml(path), str(path))


def load_protocols(path: str | Path) -> ProtocolSet:
    data = _read_yaml(path)
    _check_keys(data, {"flooding", "methods", "frozen_metadata"}, str(path))

    # Each method keeps its own parameter dict; protocol classes validate it.
    flooding = _strict(FloodingConfig, data["flooding"], f"{path}:flooding")
    methods: dict[str, MethodConfig] = {}
    for method_id, body in data["methods"].items():
        _check_keys(body, {"protocol", "status", "params", "description", "tuned"}, f"{path}:methods.{method_id}")
        methods[method_id] = MethodConfig(
            method_id=method_id,
            protocol=body["protocol"],
            status=body.get("status", "baseline"),
            params=dict(body.get("params") or {}),
            description=body.get("description", ""),
            tuned=bool(body.get("tuned", False)),
        )

    # A file frozen by the smoke profile of Exp6 is a demonstration, not a calibration.
    metadata = data.get("frozen_metadata") or {}
    return ProtocolSet(flooding=flooding, methods=methods, source_file=str(path), frozen="frozen_metadata" in data,
                       smoke_only=bool(metadata.get("untuned_smoke", False) or metadata.get("partial", False)),
                       metadata=dict(metadata))


def load_experiment(path: str | Path) -> ExperimentConfig:
    data = _read_yaml(path)
    allowed = {"name", "stage", "description", "requires_frozen", "methods", "seeds", "profiles", "scenario_defaults", "series", "search", "series_from", "sweep", "historical", "legacy"}
    _check_keys(data, allowed, str(path))

    # Reuse the exact series plan (and defaults) of another experiment file.
    if "series_from" in data:
        if "series" in data or "scenario_defaults" in data:
            raise ConfigError(f"{path}: series_from excludes series and scenario_defaults")

        source = _read_yaml(Path(path).parent / f"{data['series_from']}.yaml")
        data["series"] = source["series"]
        data["scenario_defaults"] = source.get("scenario_defaults") or {}

    profiles = {name: _strict(ProfileTiming, body, f"{path}:profiles.{name}") for name, body in data["profiles"].items()}

    # Series keep raw level dicts; ScenarioConfig validates the merged result.
    series = []
    for body in data["series"]:
        _check_keys(body, {"id", "sizes", "levels", "base"}, f"{path}:series")
        series.append(SeriesConfig(
            id=body["id"],
            sizes=tuple(body.get("sizes") or ()),
            levels=tuple(body["levels"]),
            base=dict(body.get("base") or {}),
        ))

    return ExperimentConfig(
        name=data["name"],
        stage=data.get("stage", ""),
        description=data.get("description", ""),
        requires_frozen=bool(data.get("requires_frozen", False)),
        methods=tuple(data["methods"]),
        seeds={k: tuple(v) for k, v in data["seeds"].items()},
        profiles=profiles,
        scenario_defaults=dict(data.get("scenario_defaults") or {}),
        series=tuple(series),
        search=dict(data.get("search") or {}),
        sweep=dict(data.get("sweep") or {}),
        historical=bool(data.get("historical", False)),
        legacy=dict(data.get("legacy") or {}),
    )


def scenario_from_mapping(data: dict, where: str) -> ScenarioConfig:
    data = dict(data)
    for key in ("scheduled_isl_failures", "scheduled_sat_failures"):
        if key in data:
            data[key] = tuple(dict(x) for x in data[key])

    return _strict(ScenarioConfig, data, where)


def config_dir() -> Path:
    cwd_configs = Path.cwd() / "configs"
    if cwd_configs.is_dir():
        return cwd_configs

    return Path(__file__).resolve().parents[2] / "configs"


def db_to_linear(db: float) -> float:
    return 10.0 ** (db / 10.0)


def linear_to_db(x: float) -> float:
    if x <= 0.0:
        return -math.inf

    return 10.0 * math.log10(x)


def _read_yaml(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.load(fh, Loader=_SciLoader)

    if not isinstance(data, dict):
        raise ConfigError(f"{path}: top level must be a mapping")

    return data


def _strict(cls, data: Any, where: str):
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: expected a mapping")

    names = {f.name for f in fields(cls)}
    _check_keys(data, names, where)

    missing = [f.name for f in fields(cls) if f.default is MISSING and f.default_factory is MISSING and f.name not in data]
    if missing:
        raise ConfigError(f"{where}: missing keys {missing}")

    return cls(**data)


def _check_keys(data: Any, allowed: set, where: str) -> None:
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: expected a mapping")

    unknown = set(data) - set(allowed)
    if unknown:
        raise ConfigError(f"{where}: unknown keys {sorted(unknown)}")


class _SciLoader(yaml.SafeLoader):
    """SafeLoader that also reads ``1.0e9`` (no exponent sign) as a float."""


_SciLoader.add_implicit_resolver(
    "tag:yaml.org,2002:float",
    re.compile(r"^[-+]?(?:[0-9][0-9_]*)(?:\.[0-9_]*)?[eE][-+]?[0-9]+$"),
    list("-+0123456789"),
)
