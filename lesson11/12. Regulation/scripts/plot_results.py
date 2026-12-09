"""Draw the E1–E3 figures from the experiment CSVs."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import FixedLocator, FuncFormatter, MultipleLocator
import numpy as np


RES = Path(__file__).resolve().parents[1] / "res"
INK = "#202830"
COLORS = ("#0072B2", "#D55E00", "#007F68")
STYLES = (("o", "-"), ("s", "--"), ("^", "-."))
MODELS = ("L1", "L2", "Elastic Net")
CALIBRATION = ("Nearly unregularized", "L2 C=1", "L2 C=0.01")
NAMES = (
    "fig-01-regularization-path",
    "fig-02-cv-selection",
    "fig-03-nested-cv-workflow",
    "fig-04-calibration",
)


def read_rows(data, name):
    with (data / name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def column(rows, key):
    return np.array([float(row[key]) for row in rows])


def axis_style(ax, letter, title):
    ax.set_title(f"{letter}  {title}", loc="left", fontweight="bold", pad=8)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#DDE3E8", linewidth=0.55)
    ax.spines[["top", "right"]].set_visible(False)


def log_axis(ax, ticks):
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    ax.set_xlabel("Inverse regularization strength, C")


def regularization_path(data):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.4), layout="constrained")
    rows = read_rows(data, "E1-path.csv")
    for i, model in enumerate(MODELS[:2]):
        selected = [row for row in rows if row["model"] == model]
        marker, line = STYLES[i]
        for ax, key in zip(axes, ("nonzero", "validation_auc")):
            ax.plot(column(selected, "C"), column(selected, key),
                    label=model, color=COLORS[i], marker=marker, linestyle=line)
    for ax in axes:
        log_axis(ax, [0.001, 0.01, 0.1, 1, 10, 100])
    axis_style(axes[0], "a", "Coefficient support")
    axes[0].set(ylabel="Nonzero coefficients", ylim=(-1.2, 32))
    axes[0].yaxis.set_major_locator(MultipleLocator(10))
    axes[0].legend(frameon=False, loc="center right")
    axis_style(axes[1], "b", "Validation discrimination")
    axes[1].set(ylabel="Validation ROC AUC", ylim=(0.46, 1.025))
    axes[1].axhline(0.5, color="#8D969E", linewidth=0.65, linestyle=":")
    return fig


def cv_selection(data):
    rows = read_rows(data, "E2-cv-grid.csv")
    winner = next(row for row in rows if row["selected"] == "1")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.35), layout="constrained")
    ticks = sorted(set(column(rows, "C")))
    grid, outer = axes
    for i, model in enumerate(MODELS):
        group = [row for row in rows if row["model"] == model]
        marker, line = STYLES[i]
        grid.plot(column(group, "C"), column(group, "mean_auc"), label=model,
                  color=COLORS[i], marker=marker, linestyle=line)
    choice = float(winner["mean_auc"])
    grid.scatter([float(winner["C"])], [choice], s=96, facecolors="none",
                 edgecolors=INK, linewidths=0.9, zorder=5)
    axis_style(grid, "a", "Candidate selection")
    log_axis(grid, ticks)
    grid.set_ylabel("Mean five-fold ROC AUC")
    grid.legend(loc="lower right", frameon=False)

    folds = read_rows(data, "E2-nested-folds.csv")
    for row in folds:
        i = MODELS.index(row["model"])
        outer.plot(int(row["fold"]), float(row["outer_auc"]), marker=STYLES[i][0],
                   color=COLORS[i], markersize=5)
    outer.axhline(choice, linestyle=":", color="#5D7080", linewidth=1.0,
                  label="Best ordinary CV mean")
    axis_style(outer, "b", "Outer-fold evaluation")
    outer.legend(loc="lower right", frameon=False)
    outer.set(xlabel="Outer fold", ylabel="Held-out ROC AUC",
              xticks=list(range(1, len(folds) + 1)))
    auc = np.r_[column(rows, "mean_auc"), column(folds, "outer_auc")]
    low = np.floor(auc.min() * 100) / 100
    for ax in axes:
        ax.set_ylim(low, 1.002)
        ax.yaxis.set_major_locator(MultipleLocator(0.01))
    return fig


def nested_workflow(data):
    first = read_rows(data, "E2-nested-folds.csv")[0]
    fig, ax = plt.subplots(figsize=(7.2, 1.9))
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.02, top=0.97)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")

    def box(left, right, y, label, fill):
        height = 0.36
        ax.add_patch(FancyBboxPatch((left, y - height / 2), right - left, height,
                                    boxstyle="round,pad=0,rounding_size=0.014",
                                    facecolor=fill, edgecolor="#B9C5CF", linewidth=0.8))
        ax.text((left + right) / 2, y, label, ha="center", va="center", linespacing=1.4)

    def arrow(start, end):
        ax.annotate("", xy=end, xytext=start,
                    arrowprops=dict(arrowstyle="-|>", color="#5D7080",
                                    linewidth=0.85, shrinkA=0, shrinkB=0))

    box(0.032, 0.187, 0.52, f"Development\nn={int(first['n_train']) + int(first['n_outer'])}", "#F4F6F9")
    box(0.265, 0.42, 0.76, f"Outer training\nn={first['n_train']}", "#EAF3FA")
    box(0.481, 0.737, 0.76,
        "Inner 4-fold CV\nFit scaler + model\nSelect by inner AUC",
        "#EAF3FA")
    box(0.796, 0.98, 0.76, "Refit pipeline\non outer training", "#EAF3FA")
    box(0.265, 0.42, 0.24, f"Outer holdout\nn={first['n_outer']}", "#FAF0E8")
    box(0.796, 0.98, 0.24, f"Score holdout\nROC AUC {float(first['outer_auc']):.4f}",
        "#FAF0E8")
    for start, end in (
        ((0.192, 0.57), (0.26, 0.72)), ((0.192, 0.46), (0.26, 0.28)),
        ((0.426, 0.76), (0.474, 0.76)), ((0.744, 0.76), (0.789, 0.76)),
        ((0.426, 0.24), (0.789, 0.24)), ((0.888, 0.569), (0.888, 0.431)),
    ):
        arrow(start, end)
    return fig


def calibration(data):
    rows = read_rows(data, "E3-calibration.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.8), layout="constrained",
                             sharex=True, sharey=True)
    for i, (ax, label) in enumerate(zip(axes, CALIBRATION)):
        group = [row for row in rows if row["model"] == label and int(row["n"]) > 0]
        x, y = column(group, "mean_probability"), column(group, "observed_fraction")
        ax.plot([0, 1], [0, 1], linestyle=":", color="#707C86", linewidth=1.0)
        marker, line = STYLES[i]
        ax.plot(x, y, color=COLORS[i], marker=marker, linestyle=line)
        for x_value, y_value, row in zip(x, y, group):
            align = "right" if x_value > 0.82 or y_value >= 0.98 else "left"
            dx = -4 if align == "right" else 4
            dy = -5 if y_value > 0.82 else 5
            ax.annotate(f"n={row['n']}", (x_value, y_value), xytext=(dx, dy),
                        textcoords="offset points", ha=align,
                        va="top" if dy < 0 else "bottom", fontsize=7.2,
                        color=INK, bbox=dict(fc="white", ec="none", alpha=0.88, pad=0.45))
        brier = float(group[0]["brier"])
        ax.text(0.03, 0.965, f"Brier {brier:.3f}", transform=ax.transAxes, va="top", fontsize=8)
        axis_style(ax, "abc"[i], label)
        ax.set_aspect("equal", adjustable="box")
        ax.set(xlim=(-0.04, 1.04), ylim=(-0.04, 1.04),
               xticks=[0, .25, .5, .75, 1], yticks=[0, .25, .5, .75, 1])
    axes[0].set_ylabel("Observed malignant fraction")
    fig.supxlabel("Mean predicted probability of malignancy", fontsize=9)
    return fig


def build_figures(data, out):
    out.mkdir(parents=True, exist_ok=True)
    params = {
        "font.family": "DejaVu Sans",
        "font.size": 8.6,
        "axes.labelsize": 9,
        "axes.titlesize": 9.6,
        "axes.linewidth": 0.75,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "lines.linewidth": 1.35,
        "lines.markersize": 4.1,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": "#536473",
        "xtick.color": INK,
        "ytick.color": INK,
        "pdf.fonttype": 42,
    }
    with plt.rc_context(params):
        builders = (regularization_path, cv_selection, nested_workflow, calibration)
        for name, builder in zip(NAMES, builders):
            fig = builder(data)
            fig.savefig(out / f"{name}.png", dpi=320, facecolor="white")
            fig.savefig(out / f"{name}.pdf", facecolor="white")
            plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=RES / "data")
    parser.add_argument("--out", type=Path, default=RES)
    args = parser.parse_args()
    build_figures(args.data, args.out)
