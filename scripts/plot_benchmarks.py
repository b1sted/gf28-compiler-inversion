#!/usr/bin/env python3
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from plot_i18n import TEXTS

BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / "results"
DEFAULT_OUTPUT_DIR = BASE_DIR / "plots"

OPT_LEVELS = ["o0", "o1", "o2", "o3"]
OPT_LABELS = ["-O0", "-O1", "-O2", "-O3"]

# Academic high-contrast palette (readable in both color and grayscale).
STYLE_MAP = {
    "naive": {
        "color": "#000000",       # black
        "marker": "o",
        "linestyle": "-",
        "fillstyle": "full",
    },
    "peasant": {
        "color": "#1f77b4",       # dark blue
        "marker": "s",
        "linestyle": "--",
        "fillstyle": "full",
    },
    "peasant_branchless": {
        "color": "#2ca02c",       # forest green
        "marker": "^",
        "linestyle": ":",
        "fillstyle": "none",
    },
    "lookup": {
        "color": "#d62728",       # dark red
        "marker": "D",
        "linestyle": "-.",
        "fillstyle": "full",
    },
}


def display_algo(algo_key: str, lang: str) -> str:
    return TEXTS[lang][f"algo_{algo_key}"]


def canonical_algo(algo_key: str) -> str:
    """Return the language-neutral algorithm name stored in CSV files."""
    return TEXTS["en"][f"algo_{algo_key}"]


def load_dataset(arch: str) -> dict:
    data = {}
    for opt in OPT_LEVELS:
        filename = RESULTS_DIR / f"results_{opt}_{arch}.csv"
        if filename.exists():
            data[opt] = pd.read_csv(filename)
        else:
            print(f"[WARN] File not found: {filename}")
    return data


def setup_academic_style():
    """Configure styles for academic publications (IEEE / Springer / RAS)."""
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
            "mathtext.fontset": "cm",
            "font.size": 10,
            "axes.labelsize": 11,
            "axes.titlesize": 11,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "legend.fontsize": 9,
            "legend.edgecolor": "#888888",
            "legend.framealpha": 1.0,
            # Tick marks point inward.
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.top": True,
            "ytick.right": True,
            "axes.edgecolor": "#000000",
            "axes.linewidth": 1.0,
            "grid.color": "#e0e0e0",
            "grid.linestyle": ":",
            "grid.linewidth": 0.8,
            "figure.autolayout": True,
        }
    )


def save_academic_figure(fig, output_dir: Path, basename: str):
    """Export all formats for reviewers and print production."""
    for ext in ["pdf", "eps", "svg", "png"]:
        path = output_dir / f"{basename}.{ext}"
        fig.savefig(path, dpi=600 if ext == "png" else None)
    print(f"[OK] Saved: {basename} (pdf, eps, svg, png)")


# -----------------------------------------------------------------------------
# Figure 1: ARM Cortex-A7 (Luckfox Pico Mini)
# -----------------------------------------------------------------------------
def plot_arm_academic(arm_data: dict, output_dir: Path, lang: str):
    t = TEXTS[lang]
    target_batch = 1000000
    fig, ax = plt.subplots(figsize=(6.5, 4.2))

    for algo_key, style in STYLE_MAP.items():
        data_label = canonical_algo(algo_key)
        label = display_algo(algo_key, lang)
        y_vals = []
        x_indices = []

        for idx, opt in enumerate(OPT_LEVELS):
            if opt in arm_data:
                df = arm_data[opt]
                row = df[(df["algorithm"] == data_label) & (df["batch_size"] == target_batch)]
                if not row.empty:
                    y_vals.append(row["throughput_Mops"].values[0])
                    x_indices.append(idx)

        if y_vals:
            ax.plot(
                x_indices,
                y_vals,
                label=label,
                color=style["color"],
                marker=style["marker"],
                fillstyle=style["fillstyle"],
                linestyle=style["linestyle"],
                linewidth=1.6,
                markersize=6,
                zorder=3,
            )

    ax.set_xticks(range(len(OPT_LEVELS)))
    ax.set_xticklabels(OPT_LABELS, fontweight="bold")
    ax.set_xlabel(t["xlabel_opt"])
    ax.set_ylabel(t["ylabel_throughput"])
    ax.grid(True, zorder=0)
    ax.legend(loc="upper left")

    save_academic_figure(fig, output_dir, "fig1_arm_cortex_a7")
    plt.close(fig)


# -----------------------------------------------------------------------------
# Figure 2: AMD Ryzen 7 7840H (optimization scaling at N = 100,000)
# -----------------------------------------------------------------------------
def plot_x86_scaling_academic(x86_data: dict, output_dir: Path, lang: str):
    t = TEXTS[lang]
    target_batch = 100000
    fig, ax = plt.subplots(figsize=(6.5, 4.2))

    for algo_key, style in STYLE_MAP.items():
        data_label = canonical_algo(algo_key)
        label = display_algo(algo_key, lang)
        y_vals = []
        x_indices = []

        for idx, opt in enumerate(OPT_LEVELS):
            if opt in x86_data:
                df = x86_data[opt]
                row = df[(df["algorithm"] == data_label) & (df["batch_size"] == target_batch)]
                if not row.empty:
                    y_vals.append(row["throughput_Mops"].values[0])
                    x_indices.append(idx)

        if y_vals:
            ax.plot(
                x_indices,
                y_vals,
                label=label,
                color=style["color"],
                marker=style["marker"],
                fillstyle=style["fillstyle"],
                linestyle=style["linestyle"],
                linewidth=1.6,
                markersize=6,
                zorder=3,
            )

    ax.set_xticks(range(len(OPT_LEVELS)))
    ax.set_xticklabels(OPT_LABELS, fontweight="bold")
    ax.set_xlabel(t["xlabel_opt"])
    ax.set_ylabel(t["ylabel_throughput"])
    ax.grid(True, zorder=0)
    ax.legend(loc="upper left")

    save_academic_figure(fig, output_dir, "fig2_x86_scaling")
    plt.close(fig)


# -----------------------------------------------------------------------------
# Figure 3: sample-size scaling on x86 at -O3 (+ -O2 baseline)
# -----------------------------------------------------------------------------
def plot_x86_cache_cliff_academic(x86_data: dict, output_dir: Path, lang: str):
    if "o3" not in x86_data:
        return

    t = TEXTS[lang]
    df_o3 = x86_data["o3"]
    batches = [10000, 100000, 1000000, 10000000]
    batch_labels = [r"$10^4$", r"$10^5$", r"$10^6$", r"$10^7$"]

    fig, ax = plt.subplots(figsize=(6.5, 4.2))

    for algo_key, style in STYLE_MAP.items():
        data_label = canonical_algo(algo_key)
        label = display_algo(algo_key, lang)
        y_vals = []
        for n in batches:
            row = df_o3[(df_o3["algorithm"] == data_label) & (df_o3["batch_size"] == n)]
            y_vals.append(row["throughput_Mops"].values[0] if not row.empty else 0)

        ax.plot(
            range(len(batches)),
            y_vals,
            label=f"{label} (-O3)",
            color=style["color"],
            marker=style["marker"],
            fillstyle=style["fillstyle"],
            linestyle=style["linestyle"],
            linewidth=1.6,
            markersize=6,
            zorder=3,
        )

    # -O2 control curve: shows that leaving L3 does not collapse speed with inner vectorization.
    if "o2" in x86_data:
        df_o2 = x86_data["o2"]
        peasant_label = canonical_algo("peasant")
        y_o2 = []
        for n in batches:
            row = df_o2[(df_o2["algorithm"] == peasant_label) & (df_o2["batch_size"] == n)]
            y_o2.append(row["throughput_Mops"].values[0] if not row.empty else 0)

        ax.plot(
            range(len(batches)),
            y_o2,
            label=t["o2_peasant"],
            color="#666666",
            marker="x",
            linestyle="-",
            linewidth=1.4,
            markersize=6,
            zorder=3,
        )

    # POOL_SIZE = 10^6 boundary (x=2): vectorized rem switches to scalar full_chunks fallback at -O3.
    ax.axvline(x=2.0, color="#555555", linestyle="--", linewidth=1.2, zorder=1)

    ax.set_xticks(range(len(batches)))
    ax.set_xticklabels(batch_labels)
    ax.set_ylim(0, 2350)
    ax.set_xlabel(t["xlabel_ops"])
    ax.set_ylabel(t["ylabel_throughput"])
    ax.grid(True, zorder=0)
    ax.legend(
        loc="upper center",
        ncol=2,
        fontsize=8.5,
        columnspacing=1.2,
        handletextpad=0.5,
    ).set_zorder(5)

    save_academic_figure(fig, output_dir, "fig3_x86_cache_cliff")
    plt.close(fig)


def parse_args():
    parser = argparse.ArgumentParser(description="Build benchmark plots from results/*.csv")
    parser.add_argument(
        "--lang",
        choices=["en", "ru", "both"],
        default="both",
        help="Figure label language (default: both creates en/ and ru/ subdirectories)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output root directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    langs = ["en", "ru"] if args.lang == "both" else [args.lang]

    setup_academic_style()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    print("Loading data...")
    arm_data = load_dataset("arm")
    x86_data = load_dataset("x86")

    for lang in langs:
        output_dir = args.out_dir / lang
        output_dir.mkdir(parents=True, exist_ok=True)

        if arm_data:
            plot_arm_academic(arm_data, output_dir, lang)

        if x86_data:
            plot_x86_scaling_academic(x86_data, output_dir, lang)
            plot_x86_cache_cliff_academic(x86_data, output_dir, lang)

        print(f"Generated figures [{lang}] in '{output_dir}/'.")

    print(f"\nAll academic figures generated in '{args.out_dir}/'.")


if __name__ == "__main__":
    main()
