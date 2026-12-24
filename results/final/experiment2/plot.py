"""Build Exp2 comparison charts from Orbi.link_hyperparameters_3seeds.csv.

O2 is loaded from the CSV but never drawn. B5 is labelled OPSPF, O1 Orbi.link,
O3 Adaptive Orbi.link. Five bar series: OPSPF baseline, then O1 and O3 at
theta 30 ms and 60 ms.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plots"
CSV_PATH = HERE / "results.csv"
OUT_TRAFFIC = PLOTS / "traffic_by_scenario.png"
OUT_QUALITY = PLOTS / "quality_by_scenario.png"
OUT_COMBINED = PLOTS / "traffic_quality_by_scenario.png"
OUT_RF_TRAFFIC = PLOTS / "traffic_by_rf.png"
OUT_RF_QUALITY = PLOTS / "quality_by_rf.png"
RF_ORDER = ("RF0_N48", "RF1_N48", "RF3_N48", "RF6_N48", "RF9_N48")

# Scenario charts average each traffic family over rho and RF over the k sweep.
SCENARIO_ORDER = ("RF_AVG_N48", "BU_AVG_N48", "H_AVG_N48", "U_AVG_N48")
RHO_LEVELS = {
    "H_AVG_N48": ("H0.1_N48", "H0.3_N48", "H0.5_N48", "H0.7_N48", "H0.9_N48"),
    "BU_AVG_N48": ("BU0.1_N48", "BU0.3_N48", "BU0.5_N48", "BU0.7_N48", "BU0.9_N48"),
    "U_AVG_N48": ("U0.1_N48", "U0.3_N48", "U0.5_N48", "U0.7_N48", "U0.9_N48"),
}
RF_AVG_LEVELS = ("RF0_N48", "RF1_N48", "RF3_N48", "RF6_N48", "RF9_N48")

# Five series: gray OPSPF, two bluish Orbi.link, two brighter Adaptive Orbi.link.
SERIES = (
    {"method": "B5_P60", "label": "OPSPF-like", "color": "#8a8a8a"},
    {"method": "O1_P30", "label": "Orbi.link, θ=30 ms", "color": "#9ec9e8"},
    {"method": "O1_P60", "label": "Orbi.link, θ=60 ms", "color": "#5aa3d6"},
    {"method": "O3_P30", "label": "Adaptive Orbi.link, θ=30 ms", "color": "#2f7fbf"},
    {"method": "O3_P60", "label": "Adaptive Orbi.link, θ=60 ms", "color": "#0b4f8a"},
)
COMBINED_SERIES = (
    {"method": "B5_P60", "label": "OPSPF-like", "color": "#e8b44a"},
    {"method": "O1_P30", "label": "Orbi.link, θ=30 ms", "color": "#9ec9e8"},
    {"method": "O1_P60", "label": "Orbi.link, θ=60 ms", "color": "#5aa3d6"},
    {"method": "O3_P30", "label": "Adaptive Orbi.link, θ=30 ms", "color": "#2f7fbf"},
    {"method": "O3_P60", "label": "Adaptive Orbi.link, θ=60 ms", "color": "#0b4f8a"},
)

TRAFFIC_KEY = "control_traffic_bps_per_node_mean"
BITS_TO_KBIT = 1000.0

# Second chart uses the same five series as the traffic chart.
QUALITY_SERIES = SERIES
QUALITY_PANELS = (
    {"mean": "pdr_mean", "sd": "pdr_sd", "ylabel": "PDR ↑ (%)", "scale": 100.0, "ylim": (0.0, 112.0)},
    {"mean": "stretch_violation_eps0.1_mean", "sd": "stretch_violation_eps0.1_sd",
     "ylabel": "Stretch violation ↓ (%)", "scale": 100.0, "ylim": (0.0, 100.0)},
    {"mean": "delay_p95_ms_mean", "sd": "delay_p95_ms_sd", "ylabel": "Delay ↓ (ms)", "scale": 1.0, "ylim": (0.0, 2300.0)},
)


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    # The P30/P60 figures ignore later P90 rows kept in the same results table.
    return [row for row in rows if row.get("chart", "1") == "1"]


def scenario_label(row: dict) -> str:
    series = row["series"]
    rho = row["rho"]
    if row["scenario"] == "H_AVG_N48":
        return "Hotspot"
    if row["scenario"] == "BU_AVG_N48":
        return "Bursty"
    if row["scenario"] == "U_AVG_N48":
        return "Uniform"
    if series == "bursty":
        return f"Bursty\nρ={rho}"
    if series == "hotspot":
        return f"Hotspot\nρ={rho}"
    if series == "uniform":
        return f"Uniform\nρ={rho}"
    if series == "rf_interference":
        if row["scenario"] == "RF_AVG_N48":
            return "RF"
        return f"RF\nρ={rho}, I/N={row['background_interference_ratio']}"
    return row["scenario"]


def index_rows(rows: list[dict]) -> dict[tuple[str, str], dict]:
    return {(row["scenario"], row["method"]): row for row in rows}


def average_row(by_key: dict, method: str, scenarios: tuple[str, ...], scenario_id: str) -> dict:
    parts = [by_key[(scenario, method)] for scenario in scenarios]
    out = dict(parts[0])
    out["scenario"] = scenario_id
    out["rho"] = ""
    out["background_interference_ratio"] = ""
    for key in (TRAFFIC_KEY, "pdr_mean", "stretch_violation_eps0.1_mean", "delay_p95_ms_mean"):
        out[key] = str(sum(float(part[key]) for part in parts) / len(parts))
    return out


def chart_rows(rows: list[dict]) -> dict[tuple[str, str], dict]:
    by_key = index_rows(rows)
    for method in {series["method"] for series in SERIES}:
        by_key[("RF_AVG_N48", method)] = average_row(by_key, method, RF_AVG_LEVELS, "RF_AVG_N48")
        for scenario_id, levels in RHO_LEVELS.items():
            by_key[(scenario_id, method)] = average_row(by_key, method, levels, scenario_id)
    return by_key


def change_pct(baseline: float, value: float) -> float:
    if baseline <= 0.0:
        return 0.0
    return 100.0 * (value - baseline) / baseline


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


def satellite_count(by_key: dict) -> str:
    n_sats = sorted({int(row["n"]) for (scenario, method), row in by_key.items() if method == "B5_P60"})
    return str(n_sats[0]) if len(n_sats) == 1 else ", ".join(str(n) for n in n_sats)


def plot_traffic(rows: list[dict], out_path: Path) -> Path:
    apply_style()

    by_key = chart_rows(rows)
    n_txt = satellite_count(by_key)
    labels = [scenario_label(by_key[(scenario, "B5_P60")]) for scenario in SCENARIO_ORDER]
    x = np.arange(len(SCENARIO_ORDER), dtype=float)
    width = 0.15
    offsets = (np.arange(len(SERIES)) - (len(SERIES) - 1) / 2.0) * width

    fig, ax = plt.subplots(figsize=(11.4, 6.4))
    ymax = 0.0
    bars_by_series = []

    for series, offset in zip(SERIES, offsets):
        heights = []
        for scenario in SCENARIO_ORDER:
            value = float(by_key[(scenario, series["method"])][TRAFFIC_KEY]) / BITS_TO_KBIT
            heights.append(value)
            ymax = max(ymax, value)

        bars = ax.bar(
            x + offset,
            heights,
            width=width * 0.92,
            color=series["color"],
            label=series["label"],
            zorder=3,
        )
        bars_by_series.append((series, bars, heights))

    # Signed change vs OPSPF: a drop in traffic is negative.
    baseline = [
        float(by_key[(scenario, "B5_P60")][TRAFFIC_KEY]) / BITS_TO_KBIT
        for scenario in SCENARIO_ORDER
    ]
    for series, bars, heights in bars_by_series:
        if series["method"] == "B5_P60":
            continue

        for bar, value, base in zip(bars, heights, baseline):
            pct = change_pct(base, value)
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                bar.get_height() + 0.02 * ymax,
                f"{pct:.0f}%",
                ha="center",
                va="bottom",
                fontsize=12,
                color="#1a1a1a",
            )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Control traffic (kbit/s per satellite)")
    ax.set_xlabel("Scenario")
    ax.set_ylim(0.0, ymax * 1.20)
    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=2, loc="upper right")
    ax.set_title(f"Control traffic, {n_txt} satellites")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)
    return out_path


def plot_quality(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = chart_rows(rows)
    n_txt = satellite_count(by_key)
    labels = [scenario_label(by_key[(scenario, "B5_P60")]) for scenario in SCENARIO_ORDER]
    x = np.arange(len(SCENARIO_ORDER), dtype=float)
    width = 0.15
    offsets = (np.arange(len(QUALITY_SERIES)) - (len(QUALITY_SERIES) - 1) / 2.0) * width

    fig, axes = plt.subplots(1, 3, figsize=(15.4, 6.0), sharex=True)
    for ax, panel in zip(axes, QUALITY_PANELS):
        for series, offset in zip(QUALITY_SERIES, offsets):
            means = []
            for scenario in SCENARIO_ORDER:
                row = by_key[(scenario, series["method"])]
                means.append(float(row[panel["mean"]]) * panel["scale"])

            ax.bar(
                x + offset,
                means,
                width=width * 0.92,
                color=series["color"],
                label=series["label"],
                zorder=3,
            )

        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylabel(panel["ylabel"])
        ax.set_ylim(*panel["ylim"])
        ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
        ax.set_axisbelow(True)

    handles, labels_legend = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels_legend,
        frameon=False,
        ncol=5,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.02),
        borderaxespad=0.0,
    )
    fig.suptitle(f"Delivery quality at lower control traffic, {n_txt} satellites", fontsize=17)
    fig.tight_layout(rect=(0.0, 0.10, 1.0, 0.96))
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def draw_traffic(ax, by_key: dict, series_list=SERIES, pct_fontsize: float = 11.0) -> None:
    labels = [scenario_label(by_key[(scenario, "B5_P60")]) for scenario in SCENARIO_ORDER]
    x = np.arange(len(SCENARIO_ORDER), dtype=float)
    width = 0.15
    offsets = (np.arange(len(series_list)) - (len(series_list) - 1) / 2.0) * width
    ymax = 0.0
    bars_by_series = []

    for series, offset in zip(series_list, offsets):
        heights = []
        for scenario in SCENARIO_ORDER:
            value = float(by_key[(scenario, series["method"])][TRAFFIC_KEY]) / BITS_TO_KBIT
            heights.append(value)
            ymax = max(ymax, value)

        bars = ax.bar(
            x + offset,
            heights,
            width=width * 0.92,
            color=series["color"],
            label=series["label"],
            zorder=3,
        )
        bars_by_series.append((series, bars, heights))

    baseline = [
        float(by_key[(scenario, "B5_P60")][TRAFFIC_KEY]) / BITS_TO_KBIT
        for scenario in SCENARIO_ORDER
    ]
    for series, bars, heights in bars_by_series:
        if series["method"] == "B5_P60":
            continue

        for bar, value, base in zip(bars, heights, baseline):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                bar.get_height() + 0.02 * ymax,
                f"{change_pct(base, value):.0f}%",
                ha="center",
                va="bottom",
                fontsize=pct_fontsize,
                color="#1a1a1a",
            )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Control traffic (kbit/s per satellite)")
    ax.set_xlabel("Scenario")
    ax.set_ylim(0.0, ymax * 1.20)
    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)


def draw_quality_panel(ax, by_key: dict, panel: dict, series_list=QUALITY_SERIES) -> None:
    labels = [scenario_label(by_key[(scenario, "B5_P60")]) for scenario in SCENARIO_ORDER]
    x = np.arange(len(SCENARIO_ORDER), dtype=float)
    width = 0.15
    offsets = (np.arange(len(series_list)) - (len(series_list) - 1) / 2.0) * width

    for series, offset in zip(series_list, offsets):
        means = [
            float(by_key[(scenario, series["method"])][panel["mean"]]) * panel["scale"]
            for scenario in SCENARIO_ORDER
        ]
        ax.bar(
            x + offset,
            means,
            width=width * 0.92,
            color=series["color"],
            label=series["label"],
            zorder=3,
        )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel(panel["ylabel"])
    ax.set_xlabel("Scenario")
    ax.set_ylim(*panel["ylim"])
    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)


def plot_combined(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = chart_rows(rows)

    # Wide canvas: traffic occupies the first row, quality the three lower panels.
    fig = plt.figure(figsize=(17.6, 8.6))
    grid = fig.add_gridspec(2, 3, height_ratios=(1.08, 1.0), hspace=0.18, wspace=0.28)
    ax_traffic = fig.add_subplot(grid[0, :])
    quality_axes = [fig.add_subplot(grid[1, i]) for i in range(3)]

    draw_traffic(ax_traffic, by_key, COMBINED_SERIES, pct_fontsize=13.0)
    for ax, panel in zip(quality_axes, QUALITY_PANELS):
        draw_quality_panel(ax, by_key, panel, COMBINED_SERIES)

    handles, labels_legend = ax_traffic.get_legend_handles_labels()
    fig.legend(
        handles,
        labels_legend,
        frameon=False,
        ncol=5,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.006),
        borderaxespad=0.0,
    )
    fig.subplots_adjust(left=0.06, right=0.985, top=0.98, bottom=0.135, hspace=0.18, wspace=0.28)
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out_path


def rf_label(row: dict) -> str:
    return f"I/N={row['background_interference_ratio']}"


def plot_rf_traffic(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = index_rows(rows)
    n_txt = str(int(by_key[(RF_ORDER[0], "B5_P60")]["n"]))
    labels = [rf_label(by_key[(scenario, "B5_P60")]) for scenario in RF_ORDER]
    x = np.arange(len(RF_ORDER), dtype=float)
    width = 0.15
    offsets = (np.arange(len(SERIES)) - (len(SERIES) - 1) / 2.0) * width

    fig, ax = plt.subplots(figsize=(11.4, 6.4))
    ymax = 0.0
    bars_by_series = []
    for series, offset in zip(SERIES, offsets):
        heights = []
        for scenario in RF_ORDER:
            value = float(by_key[(scenario, series["method"])][TRAFFIC_KEY]) / BITS_TO_KBIT
            heights.append(value)
            ymax = max(ymax, value)
        bars = ax.bar(x + offset, heights, width=width * 0.92, color=series["color"], label=series["label"], zorder=3)
        bars_by_series.append((series, bars, heights))

    baseline = [float(by_key[(scenario, "B5_P60")][TRAFFIC_KEY]) / BITS_TO_KBIT for scenario in RF_ORDER]
    for series, bars, heights in bars_by_series:
        if series["method"] == "B5_P60":
            continue
        for bar, value, base in zip(bars, heights, baseline):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                bar.get_height() + 0.02 * ymax,
                f"{change_pct(base, value):.0f}%",
                ha="center",
                va="bottom",
                fontsize=12,
                color="#1a1a1a",
            )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Control traffic (kbit/s per satellite)")
    ax.set_xlabel("Background interference, ρ=0.7")
    ax.set_ylim(0.0, ymax * 1.20)
    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=2, loc="upper right")
    ax.set_title(f"Control traffic under RF interference, {n_txt} satellites")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)
    return out_path


def plot_rf_quality(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = index_rows(rows)
    n_txt = str(int(by_key[(RF_ORDER[0], "B5_P60")]["n"]))
    labels = [rf_label(by_key[(scenario, "B5_P60")]) for scenario in RF_ORDER]
    x = np.arange(len(RF_ORDER), dtype=float)
    width = 0.15
    offsets = (np.arange(len(QUALITY_SERIES)) - (len(QUALITY_SERIES) - 1) / 2.0) * width

    fig, axes = plt.subplots(1, 3, figsize=(15.4, 6.0), sharex=True)
    for ax, panel in zip(axes, QUALITY_PANELS):
        for series, offset in zip(QUALITY_SERIES, offsets):
            means = [float(by_key[(scenario, series["method"])][panel["mean"]]) * panel["scale"] for scenario in RF_ORDER]
            ax.bar(x + offset, means, width=width * 0.92, color=series["color"], label=series["label"], zorder=3)
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylabel(panel["ylabel"])
        ax.set_ylim(*panel["ylim"])
        ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
        ax.set_axisbelow(True)

    handles, labels_legend = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels_legend, frameon=False, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 0.02), borderaxespad=0.0)
    fig.suptitle(f"Delivery quality under RF interference, {n_txt} satellites", fontsize=17)
    fig.tight_layout(rect=(0.0, 0.10, 1.0, 0.96))
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    return out_path


def main() -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    rows = load_rows(CSV_PATH)
    print(plot_traffic(rows, OUT_TRAFFIC))
    print(plot_quality(rows, OUT_QUALITY))
    print(plot_combined(rows, OUT_COMBINED))
    print(plot_rf_traffic(rows, OUT_RF_TRAFFIC))
    print(plot_rf_quality(rows, OUT_RF_QUALITY))


if __name__ == "__main__":
    main()
