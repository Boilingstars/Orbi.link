"""Build Exp3 3x4 metric grids from results.csv.

Rows are N = 48, 128, 96. Columns are control traffic, PDR, stretch violation,
and delay. Each panel has one curve per method.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plots"
CSV_PATH = HERE / "results.csv"

N_ORDER = (48, 128, 96)
SERIES_SPECS = (
    {"id": "uniform", "prefix": "U", "x": (0.1, 0.3, 0.5, 0.7, 0.9), "xlabel": "ρ", "out": "metrics_uniform.png"},
    {"id": "hotspot", "prefix": "H", "x": (0.1, 0.3, 0.5, 0.7, 0.9), "xlabel": "ρ", "out": "metrics_hotspot.png"},
    {"id": "bursty", "prefix": "BU", "x": (0.1, 0.3, 0.5, 0.7, 0.9), "xlabel": "ρ", "out": "metrics_bursty.png"},
    {"id": "rf_interference", "prefix": "RF", "x": (0.0, 1.0, 3.0, 6.0, 9.0), "xlabel": "I/N", "out": "metrics_rf.png"},
)

# OPSPF-like orange, Link-State pale orange as in Exp2, light gray Predictive SPF.
METHODS = (
    {"method": "B3", "label": "Link-State", "color": "#e8b44a", "marker": "o"},
    {"method": "B4", "label": "Predictive SPF", "color": "#c0c0c0", "marker": "s"},
    {"method": "B5", "label": "OPSPF-like", "color": "#e07a2f", "marker": "^"},
    {"method": "B6", "label": "LoFi", "color": "#7b4ea3", "marker": "D"},
    {"method": "O3", "label": "Adaptive Orbi.link", "color": "#0b4f8a", "marker": "v"},
)

PANELS = (
    {"key": "control_traffic_bps_per_node__mean", "ylabel": "Control traffic (kbit/s per satellite)", "scale": 0.001},
    {"key": "pdr__mean", "ylabel": "PDR ↑ (%)", "scale": 100.0},
    {"key": "stretch_violation_eps0.1__mean", "ylabel": "Stretch violation ↓ (%)", "scale": 100.0},
    {"key": "delay_p95_ms__mean", "ylabel": "Delay ↓ (ms)", "scale": 1.0},
)

# Shared Hotspot scales for the B5/O3 comparison figure.
HOTSPOT_B5_O3_METHODS = tuple(method for method in METHODS if method["method"] in ("B5", "O3"))
HOTSPOT_B5_O3_YLIMS = (
    (0.0, 500.0),
    (50.0, 100.0),
    (0.0, 90.0),
    (0.0, 2000.0),
)
HOTSPOT_B5_O3_OUT = "metrics_hotspot_b5_o3.png"
VERTICAL_N_ORDER = (48, 128, 96)
VERTICAL_PANELS = PANELS[:2]
VERTICAL_OUT = {
    "bursty": "metrics_bursty_vertical.png",
    "hotspot": "metrics_hotspot_vertical.png",
}


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    # results.csv keeps the full experiment history; figures use the chart rows.
    return [row for row in rows if row.get("chart", "1") == "1"]


def apply_style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["STIXGeneral", "DejaVu Serif"],
        "font.size": 12,
        "axes.titlesize": 13,
        "axes.labelsize": 12,
        "xtick.labelsize": 11,
        "ytick.labelsize": 11,
        "legend.fontsize": 12,
    })


def level_id(prefix: str, x_value: float) -> str:
    if prefix == "RF":
        return f"RF{int(x_value)}"
    return f"{prefix}{x_value:.1f}"


def index_rows(rows: list[dict]) -> dict[tuple[str, int, str], dict]:
    return {(row["level"], int(row["n"]), row["method"]): row for row in rows}


def plot_series(rows: list[dict], spec: dict) -> Path:
    apply_style()
    by_key = index_rows(rows)
    fig, axes = plt.subplots(3, 4, figsize=(16.8, 10.6), sharex=True)

    for row_idx, n in enumerate(N_ORDER):
        for col_idx, panel in enumerate(PANELS):
            ax = axes[row_idx][col_idx]
            for method in METHODS:
                xs = []
                ys = []
                for x_value in spec["x"]:
                    row = by_key[(level_id(spec["prefix"], x_value), n, method["method"])]
                    xs.append(x_value)
                    ys.append(float(row[panel["key"]]) * panel["scale"])
                ax.plot(
                    xs,
                    ys,
                    color=method["color"],
                    marker=method["marker"],
                    markersize=6.5,
                    linewidth=1.6,
                    label=method["label"],
                )

            if col_idx == 0:
                ax.set_ylabel(f"N={n}\n{panel['ylabel']}")
            else:
                ax.set_ylabel(panel["ylabel"])
            ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
            ax.set_axisbelow(True)
            if row_idx == 0:
                ax.set_title(panel["ylabel"].split(" (")[0].replace(" ↑", "").replace(" ↓", ""))
            if row_idx == len(N_ORDER) - 1:
                ax.set_xlabel(spec["xlabel"])

    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 0.01))
    fig.tight_layout(rect=(0.0, 0.06, 1.0, 1.0))
    out_path = PLOTS / spec["out"]
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def plot_hotspot_b5_o3(rows: list[dict]) -> Path:
    apply_style()
    spec = next(item for item in SERIES_SPECS if item["id"] == "hotspot")
    by_key = index_rows(rows)
    fig, axes = plt.subplots(3, 4, figsize=(16.8, 10.6), sharex=True, sharey="col")

    for row_idx, n in enumerate(N_ORDER):
        for col_idx, panel in enumerate(PANELS):
            ax = axes[row_idx][col_idx]
            for method in HOTSPOT_B5_O3_METHODS:
                xs = []
                ys = []
                for x_value in spec["x"]:
                    row = by_key[(level_id(spec["prefix"], x_value), n, method["method"])]
                    xs.append(x_value)
                    ys.append(float(row[panel["key"]]) * panel["scale"])
                ax.plot(
                    xs,
                    ys,
                    color=method["color"],
                    marker=method["marker"],
                    markersize=6.5,
                    linewidth=1.6,
                    label=method["label"],
                )

            ax.set_ylim(*HOTSPOT_B5_O3_YLIMS[col_idx])
            ax.set_xlim(0.05, 0.95)
            if col_idx == 0:
                ax.set_ylabel(f"N={n}\n{panel['ylabel']}")
            else:
                ax.set_ylabel(panel["ylabel"])
            ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
            ax.set_axisbelow(True)
            if row_idx == 0:
                ax.set_title(panel["ylabel"].split(" (")[0].replace(" ↑", "").replace(" ↓", ""))
            if row_idx == len(N_ORDER) - 1:
                ax.set_xlabel(spec["xlabel"])

    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=2, loc="lower center", bbox_to_anchor=(0.5, 0.01))
    fig.tight_layout(rect=(0.0, 0.06, 1.0, 1.0))
    out_path = PLOTS / HOTSPOT_B5_O3_OUT
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def plot_curve(ax, by_key: dict, spec: dict, n: int, panel: dict) -> None:
    for method in METHODS:
        xs = []
        ys = []
        for x_value in spec["x"]:
            row = by_key[(level_id(spec["prefix"], x_value), n, method["method"])]
            xs.append(x_value)
            ys.append(float(row[panel["key"]]) * panel["scale"])
        ax.plot(
            xs,
            ys,
            color=method["color"],
            marker=method["marker"],
            markersize=6.5,
            linewidth=1.6,
            label=method["label"],
        )

    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)


def plot_vertical(rows: list[dict], series_id: str) -> Path:
    apply_style()
    spec = next(item for item in SERIES_SPECS if item["id"] == series_id)
    by_key = index_rows(rows)
    traffic, pdr = VERTICAL_PANELS

    fig, axes = plt.subplots(3, 2, figsize=(9.2, 13.4))
    for row_idx, n in enumerate(VERTICAL_N_ORDER):
        ax_traffic = axes[row_idx][0]
        ax_pdr = axes[row_idx][1]
        plot_curve(ax_traffic, by_key, spec, n, traffic)
        plot_curve(ax_pdr, by_key, spec, n, pdr)

        ax_traffic.set_ylabel(f"N={n}\n{traffic['ylabel']}")
        ax_pdr.set_ylabel(pdr["ylabel"])
        ax_traffic.set_box_aspect(1)
        ax_pdr.set_box_aspect(1)

        if row_idx == 0:
            ax_traffic.set_title("Control traffic")
            ax_pdr.set_title("PDR")
        if row_idx == len(VERTICAL_N_ORDER) - 1:
            ax_traffic.set_xlabel(spec["xlabel"])
            ax_pdr.set_xlabel(spec["xlabel"])

    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 0.01))
    fig.tight_layout(rect=(0.0, 0.05, 1.0, 1.0))
    out_path = PLOTS / VERTICAL_OUT[series_id]
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def main() -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    rows = load_rows(CSV_PATH)
    for spec in SERIES_SPECS:
        print(plot_series(rows, spec))
    print(plot_hotspot_b5_o3(rows))
    print(plot_vertical(rows, "bursty"))
    print(plot_vertical(rows, "hotspot"))


if __name__ == "__main__":
    main()
