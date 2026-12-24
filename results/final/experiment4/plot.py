"""Build Exp4 scenario charts from results.csv.

Rows are N = 48, 96, 128. The delivery figure compares stretch violation and
delay across failure and planned-switch scenarios. Predictive SPF stays on the
chart, but the Y scale is set from the other methods. The recovery figure shows
detection latency and 100% convergence for the unplanned failure scenarios.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plots"
CSV_PATH = HERE / "results.csv"
CSV_RHO01 = HERE / "results_rho01.csv"
CSV_RHO07 = HERE / "results_rho07.csv"
OUT_METRICS = PLOTS / "metrics_by_scenario.png"
OUT_RECOVERY = PLOTS / "recovery_by_scenario.png"
OUT_METRICS_RHO01 = PLOTS / "metrics_by_scenario_rho01.png"
OUT_RECOVERY_RHO01 = PLOTS / "recovery_by_scenario_rho01.png"
OUT_METRICS_RHO07 = PLOTS / "metrics_by_scenario_rho07.png"
OUT_RECOVERY_RHO07 = PLOTS / "recovery_by_scenario_rho07.png"

N_ORDER = (48, 96, 128)
METRIC_N_ORDER = (48, 128, 96)
SCENARIOS = (
    {"level": "isl_5s", "label": "ISL 5 s"},
    {"level": "isl_30s", "label": "ISL 30 s"},
    {"level": "isl_120s", "label": "ISL 120 s"},
    {"level": "sat_60s", "label": "Sat 60 s"},
    {"level": "multi_isl", "label": "Multi ISL"},
    {"level": "planned", "label": "Planned"},
)
RECOVERY_SCENARIOS = tuple(item for item in SCENARIOS if item["level"] != "planned")

METHODS = (
    {"method": "B3", "label": "Link-State", "color": "#e8b44a"},
    {"method": "B4", "label": "Predictive SPF", "color": "#c0c0c0"},
    {"method": "B5", "label": "OPSPF-like", "color": "#e07a2f"},
    {"method": "B6", "label": "LoFi", "color": "#7b4ea3"},
    {"method": "O3", "label": "Adaptive ΔOPSPF", "color": "#0b4f8a"},
)

METRIC_PANELS = (
    {"key": "stretch_violation_eps0.1__mean", "ylabel": "Stretch violation ↓ (%)", "scale": 100.0, "ylim": None, "ymin0": True},
    {"key": "delay_p95_ms__mean", "ylabel": "Delay ↓ (ms)", "scale": 1.0, "ylim": None, "ymin0": False},
)
SCALE_EXCLUDE = {"B4"}
RECOVERY_PANELS = (
    {"key": "detection_latency_mean_s__mean", "ylabel": "Detection latency (s)", "scale": 1.0, "ylim": (0.0, 0.45)},
    {"key": "convergence100_mean_s__mean", "ylabel": "Convergence ↓ (s)", "scale": 1.0, "ylim": (0.0, 0.70)},
)
RECOVERY_PANELS_AUTO = (
    {"key": "detection_latency_mean_s__mean", "ylabel": "Detection latency (s)", "scale": 1.0, "ylim": None, "ymin0": True},
    {"key": "convergence100_mean_s__mean", "ylabel": "Convergence ↓ (s)", "scale": 1.0, "ylim": None, "ymin0": True},
)

BAR_WIDTH = 0.15


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    # results.csv keeps rho=0.1, rho=0.3, rho=0.7 and older threshold reruns.
    return [row for row in rows if row.get("chart", "1") == "1"]


def apply_style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["STIXGeneral", "DejaVu Serif"],
        "font.size": 12,
        "axes.titlesize": 13,
        "axes.labelsize": 12,
        "xtick.labelsize": 10,
        "ytick.labelsize": 11,
        "legend.fontsize": 12,
    })


def index_rows(rows: list[dict]) -> dict[tuple[str, int, str], dict]:
    return {(row["level"], int(row["n"]), row["method"]): row for row in rows}


def metric_value(row: dict, panel: dict) -> float:
    raw = row[panel["key"]]
    if raw in ("", "NA", None):
        raise ValueError(f"missing {panel['key']} for {row['scenario']} {row['method']}")
    return float(raw) * panel["scale"]


def panel_limits(rows: list[dict], panel: dict, exclude: set[str] | None = None) -> tuple[float, float]:
    values = [
        metric_value(row, panel)
        for row in rows
        if exclude is None or row["method"] not in exclude
    ]
    if panel.get("ymin0", True):
        ymax = max(values) if values else 1.0
        return 0.0, ymax * 1.18 if ymax > 0 else 1.0

    ymin = min(values)
    ymax = max(values)
    pad = max(0.4, 0.18 * (ymax - ymin))
    return ymin - pad, ymax + pad


def draw_grouped_bars(ax, by_key, n: int, scenarios: tuple[dict, ...], panel: dict, ylim: tuple[float, float] | None = None) -> None:
    x = np.arange(len(scenarios), dtype=float)
    offsets = (np.arange(len(METHODS)) - (len(METHODS) - 1) / 2.0) * BAR_WIDTH
    ymax = 0.0
    for method, offset in zip(METHODS, offsets):
        heights = [
            metric_value(by_key[(scenario["level"], n, method["method"])], panel)
            for scenario in scenarios
        ]
        ymax = max(ymax, max(heights))
        ax.bar(
            x + offset,
            heights,
            width=BAR_WIDTH * 0.92,
            color=method["color"],
            label=method["label"],
            zorder=3,
        )
    ax.set_xticks(x)
    ax.set_xticklabels([scenario["label"] for scenario in scenarios], rotation=20, ha="right")
    if ylim is not None:
        ax.set_ylim(*ylim)
    elif panel["ylim"] is None:
        ax.set_ylim(0.0, ymax * 1.18 if ymax > 0 else 1.0)
    else:
        ax.set_ylim(*panel["ylim"])
    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)


def plot_grid(
    rows: list[dict],
    scenarios: tuple[dict, ...],
    panels: tuple[dict, ...],
    out_path: Path,
    scale_exclude: set[str] | None = None,
    n_order: tuple[int, ...] = N_ORDER,
) -> Path:
    apply_style()
    by_key = index_rows(rows)
    fig, axes = plt.subplots(3, len(panels), figsize=(4.3 * len(panels) + 1.2, 10.4), sharex=False)
    if len(panels) == 1:
        axes = np.array([[axes]])

    limits = [panel_limits(rows, panel, scale_exclude) for panel in panels] if scale_exclude else [None] * len(panels)

    for row_idx, n in enumerate(n_order):
        for col_idx, panel in enumerate(panels):
            ax = axes[row_idx][col_idx]
            draw_grouped_bars(ax, by_key, n, scenarios, panel, ylim=limits[col_idx])
            if col_idx == 0:
                ax.set_ylabel(f"N={n}\n{panel['ylabel']}")
            else:
                ax.set_ylabel(panel["ylabel"])
            if row_idx == 0:
                ax.set_title(panel["ylabel"].split(" (")[0].replace(" ↑", "").replace(" ↓", ""))
            if row_idx == len(n_order) - 1:
                ax.set_xlabel("Scenario")

    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 0.01))
    fig.tight_layout(rect=(0.0, 0.06, 1.0, 1.0))
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def main() -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    rows = [row for row in load_rows(CSV_PATH) if row.get("rho", "0.3") in ("", "0.3")]
    print(plot_grid(rows, SCENARIOS, METRIC_PANELS, OUT_METRICS, scale_exclude=SCALE_EXCLUDE, n_order=METRIC_N_ORDER))
    print(plot_grid(rows, RECOVERY_SCENARIOS, RECOVERY_PANELS, OUT_RECOVERY))
    if CSV_RHO01.exists():
        rows_rho01 = load_rows(CSV_RHO01)
        print(plot_grid(rows_rho01, SCENARIOS, METRIC_PANELS, OUT_METRICS_RHO01, scale_exclude=SCALE_EXCLUDE, n_order=METRIC_N_ORDER))
        print(plot_grid(rows_rho01, RECOVERY_SCENARIOS, RECOVERY_PANELS, OUT_RECOVERY_RHO01))
    if CSV_RHO07.exists():
        rows_rho07 = load_rows(CSV_RHO07)
        print(plot_grid(rows_rho07, SCENARIOS, METRIC_PANELS, OUT_METRICS_RHO07, scale_exclude=SCALE_EXCLUDE, n_order=METRIC_N_ORDER))
        print(plot_grid(rows_rho07, RECOVERY_SCENARIOS, RECOVERY_PANELS_AUTO, OUT_RECOVERY_RHO07))


if __name__ == "__main__":
    main()
