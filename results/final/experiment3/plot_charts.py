"""Build Exp3 3x4 metric grids from aggregate.csv.

Rows are N = 48, 96, 128. Columns are control traffic, PDR, stretch violation,
and delay. Each panel has one curve per method.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
CSV_PATH = HERE / "aggregate.csv"

N_ORDER = (48, 96, 128)
SERIES_SPECS = (
    {"id": "uniform", "prefix": "U", "x": (0.1, 0.3, 0.5, 0.7, 0.9), "xlabel": "ρ", "title": "Uniform", "out": "metrics_uniform.png"},
    {"id": "hotspot", "prefix": "H", "x": (0.1, 0.3, 0.5, 0.7, 0.9), "xlabel": "ρ", "title": "Hotspot", "out": "metrics_hotspot.png"},
    {"id": "bursty", "prefix": "BU", "x": (0.1, 0.3, 0.5, 0.7, 0.9), "xlabel": "ρ", "title": "Bursty", "out": "metrics_bursty.png"},
    {"id": "rf_interference", "prefix": "RF", "x": (0.0, 1.0, 3.0, 6.0, 9.0), "xlabel": "I/N", "title": "RF, ρ=0.7", "out": "metrics_rf.png"},
)

# Gray OPSPF and blue Adaptive Orbi.link match the Exp2 figures.
METHODS = (
    {"method": "B3", "label": "Link-State", "color": "#c47b2b", "marker": "o"},
    {"method": "B4", "label": "Predictive SPF", "color": "#2e8b57", "marker": "s"},
    {"method": "B5", "label": "OPSPF-like", "color": "#8a8a8a", "marker": "^"},
    {"method": "B6", "label": "LoFi", "color": "#7b4ea3", "marker": "D"},
    {"method": "O3", "label": "Adaptive Orbi.link", "color": "#0b4f8a", "marker": "v"},
)

PANELS = (
    {"key": "control_traffic_bps_per_node__mean", "ylabel": "Control traffic (kbit/s per satellite)", "scale": 0.001},
    {"key": "pdr__mean", "ylabel": "PDR ↑ (%)", "scale": 100.0},
    {"key": "stretch_violation_eps0.1__mean", "ylabel": "Stretch violation ↓ (%)", "scale": 100.0},
    {"key": "delay_p95_ms__mean", "ylabel": "Delay ↓ (ms)", "scale": 1.0},
)


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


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
    fig.suptitle(f"Exp3 {spec['title']}: traffic and delivery quality", fontsize=16)
    fig.tight_layout(rect=(0.0, 0.06, 1.0, 0.96))
    out_path = HERE / spec["out"]
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def main() -> None:
    rows = load_rows(CSV_PATH)
    for spec in SERIES_SPECS:
        print(plot_series(rows, spec))


if __name__ == "__main__":
    main()
