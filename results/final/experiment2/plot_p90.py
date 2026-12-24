"""Build Exp2 charts that keep P30 and P60 and add the new P90 points.

The original five-series figures are left untouched. Every series is labelled
with its threshold, including OPSPF-like at 60 ms and 90 ms.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from plot import (
    BITS_TO_KBIT,
    QUALITY_PANELS,
    RF_AVG_LEVELS,
    RF_ORDER,
    RHO_LEVELS,
    SCENARIO_ORDER,
    TRAFFIC_KEY,
    apply_style,
    average_row,
    change_pct,
    index_rows,
    load_rows,
    rf_label,
    scenario_label,
)

HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plots"
CSV_PATH = HERE / "results_p30_p60_p90.csv"
OUT_TRAFFIC = PLOTS / "traffic_by_scenario_p30_p60_p90.png"
OUT_QUALITY = PLOTS / "quality_by_scenario_p30_p60_p90.png"
OUT_COMBINED = PLOTS / "traffic_quality_by_scenario_p30_p60_p90.png"
OUT_RF_TRAFFIC = PLOTS / "traffic_by_rf_p30_p60_p90.png"
OUT_RF_QUALITY = PLOTS / "quality_by_rf_p30_p60_p90.png"

# Keep P30 and P60, add P90. OPSPF-like is drawn at both 60 ms and 90 ms.
SERIES = (
    {"method": "B5_P60", "label": "OPSPF-like, θ=60 ms", "color": "#8a8a8a"},
    {"method": "B5_P90", "label": "OPSPF-like, θ=90 ms", "color": "#5c5c5c"},
    {"method": "O1_P30", "label": "Orbi.link, θ=30 ms", "color": "#c5e2f4"},
    {"method": "O1_P60", "label": "Orbi.link, θ=60 ms", "color": "#5aa3d6"},
    {"method": "O1_P90", "label": "Orbi.link, θ=90 ms", "color": "#2f6f9f"},
    {"method": "O3_P30", "label": "Adaptive Orbi.link, θ=30 ms", "color": "#7eb6e0"},
    {"method": "O3_P60", "label": "Adaptive Orbi.link, θ=60 ms", "color": "#2f7fbf"},
    {"method": "O3_P90", "label": "Adaptive Orbi.link, θ=90 ms", "color": "#0b4f8a"},
)
COMBINED_SERIES = (
    {"method": "B5_P60", "label": "OPSPF-like, θ=60 ms", "color": "#e8b44a"},
    {"method": "B5_P90", "label": "OPSPF-like, θ=90 ms", "color": "#c4922e"},
    {"method": "O1_P30", "label": "Orbi.link, θ=30 ms", "color": "#c5e2f4"},
    {"method": "O1_P60", "label": "Orbi.link, θ=60 ms", "color": "#5aa3d6"},
    {"method": "O1_P90", "label": "Orbi.link, θ=90 ms", "color": "#2f6f9f"},
    {"method": "O3_P30", "label": "Adaptive Orbi.link, θ=30 ms", "color": "#7eb6e0"},
    {"method": "O3_P60", "label": "Adaptive Orbi.link, θ=60 ms", "color": "#2f7fbf"},
    {"method": "O3_P90", "label": "Adaptive Orbi.link, θ=90 ms", "color": "#0b4f8a"},
)

BASELINE = "B5_P60"
BAR_WIDTH = 0.10


def chart_rows(rows: list[dict]) -> dict[tuple[str, str], dict]:
    by_key = index_rows(rows)
    for method in {series["method"] for series in SERIES}:
        by_key[("RF_AVG_N48", method)] = average_row(by_key, method, RF_AVG_LEVELS, "RF_AVG_N48")
        for scenario_id, levels in RHO_LEVELS.items():
            by_key[(scenario_id, method)] = average_row(by_key, method, levels, scenario_id)
    return by_key


def draw_traffic(ax, by_key: dict, scenarios: tuple[str, ...], labels: list[str],
                 series_list=SERIES, pct_fontsize: float = 9.0) -> None:
    x = np.arange(len(scenarios), dtype=float)
    offsets = (np.arange(len(series_list)) - (len(series_list) - 1) / 2.0) * BAR_WIDTH
    ymax = 0.0
    bars_by_series = []

    for series, offset in zip(series_list, offsets):
        heights = []
        for scenario in scenarios:
            value = float(by_key[(scenario, series["method"])][TRAFFIC_KEY]) / BITS_TO_KBIT
            heights.append(value)
            ymax = max(ymax, value)
        bars = ax.bar(
            x + offset,
            heights,
            width=BAR_WIDTH * 0.92,
            color=series["color"],
            label=series["label"],
            zorder=3,
        )
        bars_by_series.append((series, bars, heights))

    baseline = [float(by_key[(scenario, BASELINE)][TRAFFIC_KEY]) / BITS_TO_KBIT for scenario in scenarios]
    for series, bars, heights in bars_by_series:
        if series["method"] == BASELINE:
            continue
        for bar, value, base in zip(bars, heights, baseline):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                bar.get_height() + 0.015 * ymax,
                f"{change_pct(base, value):.0f}%",
                ha="center",
                va="bottom",
                fontsize=pct_fontsize,
                color="#1a1a1a",
                rotation=90,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Control traffic (kbit/s per satellite)")
    ax.set_ylim(0.0, ymax * 1.36)
    ax.yaxis.grid(True, linestyle="-", linewidth=0.8, color="#d0d0d0", alpha=0.35, zorder=0)
    ax.set_axisbelow(True)


def draw_quality(ax, by_key: dict, scenarios: tuple[str, ...], labels: list[str],
                 panel: dict, series_list=SERIES) -> None:
    x = np.arange(len(scenarios), dtype=float)
    offsets = (np.arange(len(series_list)) - (len(series_list) - 1) / 2.0) * BAR_WIDTH
    for series, offset in zip(series_list, offsets):
        means = [
            float(by_key[(scenario, series["method"])][panel["mean"]]) * panel["scale"]
            for scenario in scenarios
        ]
        ax.bar(
            x + offset,
            means,
            width=BAR_WIDTH * 0.92,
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


def plot_traffic(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = chart_rows(rows)
    labels = [scenario_label(by_key[(scenario, BASELINE)]) for scenario in SCENARIO_ORDER]
    fig, ax = plt.subplots(figsize=(14.8, 6.6))
    draw_traffic(ax, by_key, SCENARIO_ORDER, labels)
    ax.set_xlabel("Scenario")
    ax.legend(frameon=False, ncol=4, loc="upper right", fontsize=11)
    ax.set_title("Control traffic, 48 satellites")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)
    return out_path


def plot_quality(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = chart_rows(rows)
    labels = [scenario_label(by_key[(scenario, BASELINE)]) for scenario in SCENARIO_ORDER]
    fig, axes = plt.subplots(1, 3, figsize=(17.6, 6.2), sharex=True)
    for ax, panel in zip(axes, QUALITY_PANELS):
        draw_quality(ax, by_key, SCENARIO_ORDER, labels, panel)
        ax.set_xlabel("Scenario")
    handles, labels_legend = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels_legend, frameon=False, ncol=4, loc="lower center",
               bbox_to_anchor=(0.5, 0.01), borderaxespad=0.0, fontsize=11)
    fig.suptitle("Delivery quality at lower control traffic, 48 satellites", fontsize=17)
    fig.tight_layout(rect=(0.0, 0.12, 1.0, 0.96))
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.22)
    plt.close(fig)
    return out_path


def plot_combined(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = chart_rows(rows)
    labels = [scenario_label(by_key[(scenario, BASELINE)]) for scenario in SCENARIO_ORDER]
    fig = plt.figure(figsize=(18.4, 8.8))
    grid = fig.add_gridspec(2, 3, height_ratios=(1.08, 1.0))
    ax_traffic = fig.add_subplot(grid[0, :])
    quality_axes = [fig.add_subplot(grid[1, i]) for i in range(3)]

    draw_traffic(ax_traffic, by_key, SCENARIO_ORDER, labels, COMBINED_SERIES, pct_fontsize=13.0)
    ax_traffic.set_xlabel("Scenario")
    for ax, panel in zip(quality_axes, QUALITY_PANELS):
        draw_quality(ax, by_key, SCENARIO_ORDER, labels, panel, COMBINED_SERIES)
        ax.set_xlabel("Scenario")

    handles, labels_legend = ax_traffic.get_legend_handles_labels()
    fig.legend(handles, labels_legend, frameon=False, ncol=4, loc="lower center",
               bbox_to_anchor=(0.5, 0.006), borderaxespad=0.0, fontsize=11)
    fig.subplots_adjust(left=0.055, right=0.99, top=0.98, bottom=0.16, hspace=0.20, wspace=0.28)
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out_path


def plot_rf_traffic(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = index_rows(rows)
    labels = [rf_label(by_key[(scenario, BASELINE)]) for scenario in RF_ORDER]
    fig, ax = plt.subplots(figsize=(14.8, 6.6))
    draw_traffic(ax, by_key, RF_ORDER, labels)
    ax.set_xlabel("Background interference, ρ=0.7")
    ax.legend(frameon=False, ncol=4, loc="upper right", fontsize=11)
    ax.set_title("Control traffic under RF interference, 48 satellites")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)
    return out_path


def plot_rf_quality(rows: list[dict], out_path: Path) -> Path:
    apply_style()
    by_key = index_rows(rows)
    labels = [rf_label(by_key[(scenario, BASELINE)]) for scenario in RF_ORDER]
    fig, axes = plt.subplots(1, 3, figsize=(17.6, 6.2), sharex=True)
    for ax, panel in zip(axes, QUALITY_PANELS):
        draw_quality(ax, by_key, RF_ORDER, labels, panel)
        ax.set_xlabel("Background interference, ρ=0.7")
    handles, labels_legend = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels_legend, frameon=False, ncol=4, loc="lower center",
               bbox_to_anchor=(0.5, 0.01), borderaxespad=0.0, fontsize=11)
    fig.suptitle("Delivery quality under RF interference, 48 satellites", fontsize=17)
    fig.tight_layout(rect=(0.0, 0.12, 1.0, 0.96))
    fig.savefig(out_path, dpi=160, bbox_inches="tight", pad_inches=0.22)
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
