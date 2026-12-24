"""Build Exp1 O3 threshold curves from results.csv.

X is the Adaptive Orbi.link threshold. The left axis is PDR or stretch
violation; the right axis is control traffic. Traffic curves are dashed
and keep the same colour as the matching N. B5 is not drawn.
The stretch figure is a 2x2 grid, one panel per constellation size.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plots"
CSV_PATH = HERE / "results.csv"
OUT_PDR = PLOTS / "pdr_by_threshold.png"
OUT_STRETCH = PLOTS / "stretch_by_threshold.png"

N_SERIES = (
    {"n": 48, "label": "N=48", "color": "#9ec9e8", "marker": "o"},
    {"n": 64, "label": "N=64", "color": "#5aa3d6", "marker": "s"},
    {"n": 96, "label": "N=96", "color": "#2f7fbf", "marker": "^"},
    {"n": 128, "label": "N=128", "color": "#0b4f8a", "marker": "D"},
)

TRAFFIC_KEY = "control_traffic_bps_per_node_mean"
BITS_TO_KBIT = 1000.0


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    # The article figures use the Hotspot threshold sweep stored as chart rows.
    return [row for row in rows if row.get("chart", "1") == "1"]


def apply_style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["STIXGeneral", "DejaVu Serif"],
        "font.size": 15,
        "axes.titlesize": 17,
        "axes.labelsize": 15,
        "xtick.labelsize": 14,
        "ytick.labelsize": 14,
        "legend.fontsize": 13,
    })


def o3_rows(rows: list[dict], n: int) -> list[dict]:
    selected = [
        row for row in rows
        if int(row["n"]) == n and row["family"] == "O3"
    ]
    selected.sort(key=lambda row: float(row["threshold_s"]))
    if not selected:
        raise SystemExit(f"no O3 rows for N={n}")
    return selected


def padded_limits(values: list[float], floor: float | None = None, ceil: float | None = None) -> tuple[float, float]:
    ymin = min(values)
    ymax = max(values)
    pad = max(0.08 * (ymax - ymin), 0.02 * max(abs(ymax), 1.0))
    lo = ymin - pad
    hi = ymax + pad
    if floor is not None:
        lo = max(floor, lo)
    if ceil is not None:
        hi = min(ceil, hi)
    return lo, hi


def plot_metric(rows: list[dict], out_path: Path, *, metric_key: str, ylabel: str,
                scale: float, floor: float | None = None, ceil: float | None = None) -> Path:
    apply_style()
    fig, ax = plt.subplots(figsize=(11.2, 6.6))
    ax_traffic = ax.twinx()
    metric_vals: list[float] = []
    traffic_vals: list[float] = []
    xticks: set[float] = set()

    for series in N_SERIES:
        selected = o3_rows(rows, series["n"])
        xs = [1000.0 * float(row["threshold_s"]) for row in selected]
        ys = [scale * float(row[metric_key]) for row in selected]
        traffic = [float(row[TRAFFIC_KEY]) / BITS_TO_KBIT for row in selected]
        xticks.update(xs)
        metric_vals.extend(ys)
        traffic_vals.extend(traffic)
        ax.plot(
            xs,
            ys,
            color=series["color"],
            marker=series["marker"],
            markersize=8,
            linewidth=1.8,
            linestyle="-",
            zorder=3,
        )
        ax_traffic.plot(
            xs,
            traffic,
            color=series["color"],
            marker=series["marker"],
            markersize=7,
            linewidth=1.6,
            linestyle="--",
            zorder=2,
        )

    ax.set_xticks(sorted(xticks))
    ax.set_xlabel("Threshold (ms)")
    ax.set_ylabel(ylabel)
    ax.set_ylim(*padded_limits(metric_vals, floor=floor, ceil=ceil))
    ax_traffic.set_ylabel("Control traffic ↓ (kbit/s per satellite)")
    ax_traffic.set_ylim(*padded_limits(traffic_vals, floor=0.0))
    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)

    handles = [
        Line2D([0], [0], color=series["color"], marker=series["marker"], linewidth=1.8,
               markersize=8, label=series["label"])
        for series in N_SERIES
    ]
    handles.append(Line2D([0], [0], color="#444444", linewidth=1.6, linestyle="--", label="Control traffic"))
    ax.legend(
        handles=handles,
        frameon=False,
        ncol=5,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.16),
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def plot_stretch_grid(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 9.2), sharex=True)
    xticks: set[float] = set()

    for ax, series in zip(axes.flat, N_SERIES):
        selected = o3_rows(rows, series["n"])
        xs = [1000.0 * float(row["threshold_s"]) for row in selected]
        stretch = [100.0 * float(row["stretch_violation_eps0.1_mean"]) for row in selected]
        traffic = [float(row[TRAFFIC_KEY]) / BITS_TO_KBIT for row in selected]
        xticks.update(xs)

        ax_traffic = ax.twinx()
        ax.plot(
            xs,
            stretch,
            color=series["color"],
            marker=series["marker"],
            markersize=8,
            linewidth=1.8,
            linestyle="-",
            zorder=3,
        )
        ax_traffic.plot(
            xs,
            traffic,
            color=series["color"],
            marker=series["marker"],
            markersize=7,
            linewidth=1.6,
            linestyle="--",
            zorder=2,
        )

        ax.set_title(series["label"])
        ax.set_ylim(*padded_limits(stretch, floor=0.0, ceil=100.0))
        ax_traffic.set_ylim(*padded_limits(traffic, floor=0.0))
        ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
        ax.set_axisbelow(True)

        if series["n"] in (48, 96):
            ax.set_ylabel("Stretch violation ↓ (%)")
        if series["n"] in (64, 128):
            ax_traffic.set_ylabel("Control traffic ↓ (kbit/s per satellite)")
        if series["n"] in (96, 128):
            ax.set_xlabel("Threshold (ms)")

    for ax in axes.flat:
        ax.set_xticks(sorted(xticks))

    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def main() -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    rows = load_rows(CSV_PATH)
    print(plot_metric(
        rows,
        OUT_PDR,
        metric_key="pdr_mean",
        ylabel="PDR ↑ (%)",
        scale=100.0,
        floor=0.0,
        ceil=100.0,
    ))
    print(plot_stretch_grid(rows, OUT_STRETCH))


if __name__ == "__main__":
    main()
