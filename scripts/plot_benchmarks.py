#!/usr/bin/env python3
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / "results"
OUTPUT_DIR = BASE_DIR / "plots"

OPT_LEVELS = ["o0", "o1", "o2", "o3"]
OPT_LABELS = ["-O0", "-O1", "-O2", "-O3"]

# Академическая высококонтрастная палитра (отлично читается и в цвете, и в градациях серого)
STYLE_MAP = {
    "Наивный битовый": {
        "color": "#000000",       # Черный
        "marker": "o",
        "linestyle": "-",
        "fillstyle": "full"
    },
    "Русский крестьянин": {
        "color": "#1f77b4",       # Темно-синий
        "marker": "s",
        "linestyle": "--",
        "fillstyle": "full"
    },
    "Крестьянин (branchless)": {
        "color": "#2ca02c",       # Лесной зеленый
        "marker": "^",
        "linestyle": ":",
        "fillstyle": "none"
    },
    "Таблица логарифмов": {
        "color": "#d62728",       # Бордово-красный
        "marker": "D",
        "linestyle": "-.",
        "fillstyle": "full"
    },
}


def load_dataset(arch: str) -> dict:
    data = {}
    for opt in OPT_LEVELS:
        filename = RESULTS_DIR / f"results_{opt}_{arch}.csv"
        if filename.exists():
            data[opt] = pd.read_csv(filename)
        else:
            print(f"[WARN] Файл не найден: {filename}")
    return data


def setup_academic_style():
    """Настройка стилей по стандартам научных публикаций (IEEE / Springer / РАН)."""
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
            # Засечки направлены внутрь рамки графика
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


def save_academic_figure(fig, basename: str):
    """Экспорт во все форматы для рецензентов и типографии (PDF, EPS, SVG, PNG 600 DPI)."""
    for ext in ["pdf", "eps", "svg", "png"]:
        path = OUTPUT_DIR / f"{basename}.{ext}"
        fig.savefig(path, dpi=600 if ext == "png" else None)
    print(f"[OK] Сохранён: {basename} (pdf, eps, svg, png)")


# -----------------------------------------------------------------------------
# Рис. 1: ARM Cortex-A7 (Luckfox Pico Mini)
# -----------------------------------------------------------------------------
def plot_arm_academic(arm_data: dict):
    target_batch = 1000000
    fig, ax = plt.subplots(figsize=(6.5, 4.2))

    for algo, style in STYLE_MAP.items():
        y_vals = []
        x_indices = []

        for idx, opt in enumerate(OPT_LEVELS):
            if opt in arm_data:
                df = arm_data[opt]
                row = df[(df["algorithm"] == algo) & (df["batch_size"] == target_batch)]
                if not row.empty:
                    y_vals.append(row["throughput_Mops"].values[0])
                    x_indices.append(idx)

        if y_vals:
            ax.plot(
                x_indices,
                y_vals,
                label=algo,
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
    ax.set_xlabel("Уровень оптимизации компилятора GCC")
    ax.set_ylabel("Пропускная способность, млн оп./с")
    ax.grid(True, zorder=0)
    ax.legend(loc="upper left")

    save_academic_figure(fig, "fig1_arm_cortex_a7")
    plt.close(fig)


# -----------------------------------------------------------------------------
# Рис. 2: AMD Ryzen 7 7840H (Масштабирование оптимизаций при N = 100 000)
# -----------------------------------------------------------------------------
def plot_x86_scaling_academic(x86_data: dict):
    target_batch = 100000
    fig, ax = plt.subplots(figsize=(6.5, 4.2))

    for algo, style in STYLE_MAP.items():
        y_vals = []
        x_indices = []

        for idx, opt in enumerate(OPT_LEVELS):
            if opt in x86_data:
                df = x86_data[opt]
                row = df[(df["algorithm"] == algo) & (df["batch_size"] == target_batch)]
                if not row.empty:
                    y_vals.append(row["throughput_Mops"].values[0])
                    x_indices.append(idx)

        if y_vals:
            ax.plot(
                x_indices,
                y_vals,
                label=algo,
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
    ax.set_xlabel("Уровень оптимизации компилятора GCC")
    ax.set_ylabel("Пропускная способность, млн оп./с")
    ax.grid(True, zorder=0)
    ax.legend(loc="upper left")

    save_academic_figure(fig, "fig2_x86_scaling")
    plt.close(fig)


# -----------------------------------------------------------------------------
# Рис. 3: Зависимость от размера выборки N на x86 при -O3 (+ база -O2)
# -----------------------------------------------------------------------------
def plot_x86_cache_cliff_academic(x86_data: dict):
    if "o3" not in x86_data:
        return

    df_o3 = x86_data["o3"]
    batches = [10000, 100000, 1000000, 10000000]
    batch_labels = [r"$10^4$", r"$10^5$", r"$10^6$", r"$10^7$"]

    fig, ax = plt.subplots(figsize=(6.5, 4.2))

    for algo, style in STYLE_MAP.items():
        y_vals = []
        for n in batches:
            row = df_o3[(df_o3["algorithm"] == algo) & (df_o3["batch_size"] == n)]
            y_vals.append(row["throughput_Mops"].values[0] if not row.empty else 0)

        ax.plot(
            range(len(batches)),
            y_vals,
            label=f"{algo} (-O3)",
            color=style["color"],
            marker=style["marker"],
            fillstyle=style["fillstyle"],
            linestyle=style["linestyle"],
            linewidth=1.6,
            markersize=6,
            zorder=3,
        )

    # Контрольная кривая -O2: доказывает, что выход в L3 не обрушивает скорость при внутренней векторизации
    if "o2" in x86_data:
        df_o2 = x86_data["o2"]
        y_o2 = []
        for n in batches:
            row = df_o2[(df_o2["algorithm"] == "Русский крестьянин") & (df_o2["batch_size"] == n)]
            y_o2.append(row["throughput_Mops"].values[0] if not row.empty else 0)

        ax.plot(
            range(len(batches)),
            y_o2,
            label="Русский крестьянин (-O2)",
            color="#666666",
            marker="x",
            linestyle="-",
            linewidth=1.4,
            markersize=6,
            zorder=3,
        )

    # Граница POOL_SIZE = 10^6 (x=2): переход от векторизованного rem к скалярному fallback full_chunks на -O3
    ax.axvline(x=2.0, color="#555555", linestyle="--", linewidth=1.2, zorder=1)

    ax.set_xticks(range(len(batches)))
    ax.set_xticklabels(batch_labels)
    ax.set_ylim(0, 2350)
    ax.set_xlabel("Количество операций умножения в выборке, $N$")
    ax.set_ylabel("Пропускная способность, млн оп./с")
    ax.grid(True, zorder=0)
    ax.legend(
        loc="upper center",
        ncol=2,
        fontsize=8.5,
        columnspacing=1.2,
        handletextpad=0.5,
    ).set_zorder(5)

    save_academic_figure(fig, "fig3_x86_cache_cliff")
    plt.close(fig)


def main():
    setup_academic_style()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Загрузка данных...")
    arm_data = load_dataset("arm")
    x86_data = load_dataset("x86")

    if arm_data:
        plot_arm_academic(arm_data)

    if x86_data:
        plot_x86_scaling_academic(x86_data)
        plot_x86_cache_cliff_academic(x86_data)

    print(f"\nВсе академические графики сгенерированы в каталоге '{OUTPUT_DIR}/'.")


if __name__ == "__main__":
    main()
