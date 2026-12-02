"""Run the worksheet experiments and write figures and tables under res/.

From the course directory:
    python scripts/complete_worksheet.py

Requires requirements.txt and matplotlib. The supplied datasets are read as-is.
"""

import json
import platform
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, ScalarFormatter
import numpy as np
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits

import run_experiments as course


RESULTS = course.BASE / "res"
RAW = RESULTS / "raw"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
BLUE = "#245E8C"
ORANGE = "#9E491F"
TEAL = "#1B7066"
INK = "#253444"
LIGHT = "#E1E6EB"


def read_run(name: str, expected_rows: int) -> pd.DataFrame:
    data = pd.read_csv(RAW / f"{name}.csv")
    if len(data) != expected_rows or data.isna().any().any():
        raise ValueError(f"{name}: expected {expected_rows} complete rows, got {len(data)}")
    auc = data.filter(like="auc").to_numpy()
    if not np.isfinite(auc).all() or ((auc < 0) | (auc > 1)).any():
        raise ValueError(f"{name}: AUC outside [0, 1]")
    return data


def table(name: str, frame: pd.DataFrame) -> None:
    frame.to_csv(TABLES / f"{name}.csv", index=False)


def figure(name: str, fig: plt.Figure) -> None:
    fig.savefig(FIGURES / f"{name}.png", dpi=230, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def auc_axis(ax: plt.Axes, limits: tuple[float, float] = (0.0, 1.04)) -> None:
    ax.set_ylim(*limits)
    ax.set_ylabel("ROC AUC")
    ax.grid(axis="y", alpha=0.8, linewidth=0.7)
    ax.set_axisbelow(True)


def chance(ax: plt.Axes) -> None:
    ax.axhline(0.5, color="#626E78", linestyle=":", linewidth=1.2, label="Chance (0.50)")


def run_experiments() -> None:
    """Reuse the course functions, with an explicit results destination."""
    for experiment in (course.e1, course.e2, course.e3, course.e4, course.e5, course.e6, course.e7):
        experiment(RAW)
        print(f"Completed {experiment.__name__.upper()}", flush=True)

    original_k = course.K_SELECT
    sweep = [read_run("E4-feature-selection", 200).assign(k=original_k)]
    try:
        for k in (5, 50):
            course.K_SELECT = k
            # Use separate destinations to keep the default E4 evidence intact.
            destination = RAW / f"E4-k{k}"
            destination.mkdir(exist_ok=True)
            course.e4(destination)
            runs = read_run(f"E4-k{k}/E4-feature-selection", 200)
            sweep.append(runs.assign(k=k))
            print(f"Completed E4 with k={k}", flush=True)
    finally:
        course.K_SELECT = original_k
    pd.concat(sweep, ignore_index=True).sort_values(
        ["k", "repeat", "fold", "method"]
    ).to_csv(RAW / "E4-k-sweep.csv", index=False)


def q1_depth() -> None:
    data = read_run("E1-complexity", 6)
    data["auc_gap"] = data.train_auc - data.validation_auc
    table("Q1-depth", data)
    x = np.arange(len(data))

    fig, ax = plt.subplots(figsize=(7.6, 3.05), layout="constrained")
    regions = (
        (-0.50, 0.50, "#FDF1E5", "Underfit"),
        (0.50, 2.50, "#E6F2EB", "Suitable"),
        (2.50, len(data) - 0.50, "#F8E9E7", "Overfit"),
    )
    for low, high, color, label in regions:
        ax.axvspan(low, high, color=color, zorder=0)
        ax.text((low + high) / 2, 0.97, label, transform=ax.get_xaxis_transform(),
                va="top", ha="center", color=INK, fontsize=9)
    ax.plot(x, data.train_auc, "o-", color=BLUE, label="Training")
    ax.plot(x, data.validation_auc, "s--", color=ORANGE, label="Validation")
    ax.set_xticks(x, data.depth.replace("unlimited", "Unlimited"))
    ax.set_xlabel("Maximum tree depth")
    ax.set_xlim(-0.55, len(data) - 0.45)
    auc_axis(ax, (0.82, 1.026))
    ax.legend(loc="lower center", ncol=2)
    figure("Q1-depth", fig)


def q2_learning() -> None:
    data = read_run("E1-sample-features", 80)
    paired = data.pivot(index=["n", "repeat"], columns="noise_features", values="validation_auc")
    delta = (paired[0] - paired[course.N_NOISE]).groupby("n").mean().rename("validation_gap")
    summary = data.groupby(["n", "noise_features"], as_index=False).agg(
        runs=("repeat", "size"),
        train_mean=("train_auc", "mean"),
        validation_mean=("validation_auc", "mean"),
        validation_sd=("validation_auc", "std"),
    ).merge(delta, on="n")
    table("Q2-learning", summary)

    fig, ax = plt.subplots(figsize=(7.6, 3.05), layout="constrained")
    for noise, style, color, label in ((0, "o-", BLUE, "30 original features"),
                                       (course.N_NOISE, "s--", ORANGE, "+300 noise features")):
        group = summary[summary.noise_features == noise]
        mean = group.validation_mean
        ax.plot(group.n, mean, style, color=color, label=label)
        ax.fill_between(group.n, mean - group.validation_sd, mean + group.validation_sd,
                        color=color, alpha=0.14, linewidth=0)
    ax.set_xticks(course.TRAIN_SIZES)
    ax.set_xlabel("Training records per fit")
    auc_axis(ax, (0.925, 1.003))
    ax.legend(loc="lower right")
    figure("Q2-learning", fig)


def q3_stability() -> None:
    cv = read_run("E2-cv", 50)
    stats = cv.groupby("model", as_index=False).auc.agg(
        folds="size", mean="mean", sd="std", minimum="min", maximum="max"
    )
    table("Q3-cv", stats)
    deletion = read_run("E2-case-deletion", 398).sort_values(
        ["mean_absolute_probability_change", "removed_train_index"], ascending=[False, True]
    )
    leaders = deletion.head(3).copy()
    leaders["changed_validation_predictions"] = np.rint(
        leaders.mean_absolute_probability_change * len(course.load_wdbc()[1])
    ).astype(int)
    table("Q3-top-deletions", leaders)

    fig, axes = plt.subplots(1, 2, figsize=(8.0, 2.85), layout="constrained")
    for name, color, style, label in (("tree", ORANGE, "s-", "Unrestricted tree"),
                                      ("logistic", BLUE, "o-", "Logistic regression")):
        scores = np.sort(cv.loc[cv.model == name, "auc"])
        axes[0].plot(range(1, len(scores) + 1), scores, style, color=color,
                     markersize=3.3, label=label)
    auc_axis(axes[0], (0.86, 1.014))
    axes[0].set_xlabel("Sorted CV fold (25 per model)")
    axes[0].legend(loc="lower right", fontsize=8)
    axes[1].plot(np.arange(1, len(deletion) + 1),
                 deletion.mean_absolute_probability_change, color=TEAL, linewidth=1.7)
    axes[1].scatter(range(1, 4), leaders.mean_absolute_probability_change, s=21, color=ORANGE,
                    zorder=3, label="Top 3")
    axes[1].set(xlabel="Deletion cases ranked by impact", ylabel="Mean |probability change|")
    axes[1].set_xscale("log")
    axes[1].legend()
    figure("Q3-stability", fig)


def q4_preprocessing() -> None:
    scaling = read_run("E3-scaling", 2)
    table("Q4-scaling", scaling)
    selection = read_run("E4-k-sweep", 600)
    # Average the five folds within each repeat before describing variability.
    repeat_means = selection.groupby(["k", "method", "repeat"], as_index=False).auc.mean()
    stats = repeat_means.groupby(["k", "method"], as_index=False).auc.agg(
        repeats="size", mean="mean", repeat_sd="std"
    )
    table("Q4-feature-selection", stats)

    fig, axes = plt.subplots(1, 2, figsize=(8.0, 2.85), layout="constrained")
    axes[0].bar([0, 1], scaling.auc, width=0.52, color=[ORANGE, BLUE])
    axes[0].set_xticks([0, 1], ["All rows", "Training rows"])
    for x, auc in enumerate(scaling.auc):
        axes[0].text(x, auc - 0.07, f"{auc:.4f}", color="white", ha="center")
    axes[0].set_title("E3  Scaling fit scope", loc="left")
    auc_axis(axes[0])
    for method, style, color, label in (("global_selection_leaky", "s--", ORANGE, "Global selection"),
                                        ("fold_pipeline", "o-", BLUE, "Fold-local pipeline")):
        group = stats[stats.method == method]
        axes[1].plot(group.k, group["mean"], style, color=color, label=label)
    axes[1].set_xticks([5, 20, 50])
    axes[1].set_xlabel("Number of selected features (k)")
    axes[1].set_title("E4  Null features", loc="left")
    auc_axis(axes[1], (0.34, 1.025))
    chance(axes[1])
    axes[1].legend(loc="upper left", fontsize=8)
    figure("Q4-preprocessing", fig)


def q5_groups() -> None:
    data = read_run("E5-patient-split", 20)
    stats = data.groupby("method", as_index=False).agg(
        repeats=("repeat", "size"), auc_mean=("auc", "mean"), auc_sd=("auc", "std"),
        overlap_mean=("overlap_patients", "mean"),
        overlap_min=("overlap_patients", "min"), overlap_max=("overlap_patients", "max"),
    )
    table("Q5-patient-split", stats)

    fig, axes = plt.subplots(1, 2, figsize=(8.0, 2.65), layout="constrained")
    for x, (method, color) in enumerate((("row_split_leaky", ORANGE), ("group_split", BLUE))):
        group = data[data.method == method].sort_values("repeat")
        offsets = x + np.linspace(-0.12, 0.12, len(group))
        for ax, metric in zip(axes, ("auc", "overlap_patients")):
            ax.scatter(offsets, group[metric], color=color, s=22, alpha=0.85)
            ax.hlines(group[metric].mean(), x - 0.19, x + 0.19, color=INK, linewidth=1.6)
    for ax in axes:
        ax.set_xticks([0, 1], ["Row-wise", "Patient-grouped"])
        ax.set_xlim(-0.42, 1.42)
    auc_axis(axes[0], (0.3, 1.04))
    chance(axes[0])
    axes[1].set(ylabel="Patients in both splits", ylim=(-4, 90))
    figure("Q5-patient-split", fig)


def q6_selection() -> None:
    data = read_run("E6-repeated-selection", 500)
    stats = data.groupby("candidates", as_index=False).agg(
        repeats=("repeat", "size"),
        reused_mean=("reused_holdout_auc", "mean"),
        fresh_mean=("fresh_audit_auc", "mean"),
    )
    stats["optimism_gap"] = stats.reused_mean - stats.fresh_mean
    table("Q6-repeated-selection", stats)

    fig, ax = plt.subplots(figsize=(7.6, 2.95), layout="constrained")
    ax.plot(stats.candidates, stats.reused_mean, "s--", color=ORANGE, label="Reused holdout")
    ax.plot(stats.candidates, stats.fresh_mean, "o-", color=BLUE, label="Fresh audit set")
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(course.BUDGETS))
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.set_xlabel("Number of candidate score vectors (log scale)")
    auc_axis(ax, (0.455, 0.72))
    chance(ax)
    ax.legend(loc="upper left", fontsize=8)
    figure("Q6-repeated-selection", fig)


def q7_shift() -> None:
    data = read_run("E7-domain-shift", 4)
    stats = data.pivot(index="model", columns="cohort", values="auc").reset_index()
    stats["new_minus_internal"] = stats.shifted_simulated_site - stats.internal
    table("Q7-domain-shift", stats)

    fig, ax = plt.subplots(figsize=(7.6, 2.8), layout="constrained")
    x = np.arange(len(stats))
    for position, key, color, label in (
        (x - 0.17, "internal", BLUE, "Internal validation"),
        (x + 0.17, "shifted_simulated_site", ORANGE, "Simulated new site"),
    ):
        bars = ax.bar(position, stats[key], width=0.29, color=color, label=label)
        ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=8)
    ax.set_xticks(x, ["Disease marker only", "Both markers"])
    ax.set_xlim(-0.7, 1.9)
    auc_axis(ax, (0, 1.12))
    chance(ax)
    ax.legend(loc="center left", bbox_to_anchor=(0.68, 0.68), fontsize=8)
    figure("Q7-domain-shift", fig)


def q8_flowchart() -> None:
    fig, ax = plt.subplots(figsize=(8.0, 4.0), layout="constrained")
    ax.set(xlim=(0, 10), ylim=(0, 6.5))
    ax.axis("off")

    def box(x: float, y: float, label: str, color: str) -> None:
        ax.text(x, y, label, ha="center", va="center", fontsize=9.4, color=INK,
                linespacing=1.35, bbox=dict(boxstyle="round,pad=0.48", fc=color, ec=LIGHT))

    def arrow(start: tuple[float, float], end: tuple[float, float]) -> None:
        ax.annotate("", xy=end, xytext=start,
                    arrowprops=dict(arrowstyle="-|>", color="#5A6976", lw=1.45))

    box(5, 6.05, "Raw records with patient IDs\nSplit by patient before augmentation", "#E8F1F8")
    box(2.78, 4.68, "Development patients\nPatient-grouped cross-validation", "#E8F1F8")
    box(7.8, 4.68, "Independent test patients\nKeep sealed until model lock", "#FAEDE7")
    box(2.78, 3.15,
        "Train-fold augmentation only\nFit scaler, selector and model in train fold\n"
        "Transform and score untouched validation fold", "#E8F3EF")
    box(2.78, 1.56, "Select using CV  →  lock settings\nRefit on all development patients", "#E8F3EF")
    box(7.8, 1.56, "Apply frozen pipeline and test once\nReport performance on new patients", "#FAEDE7")
    arrow((4.6, 5.64), (3.28, 5.02))
    arrow((5.4, 5.64), (7.28, 5.02))
    arrow((2.78, 4.28), (2.78, 3.71))
    arrow((2.78, 2.63), (2.78, 1.96))
    arrow((7.8, 4.29), (7.8, 1.96))
    arrow((4.48, 1.56), (6.0, 1.56))
    ax.text(5, 0.58, "All visits and augmented copies from one patient stay on the same side.",
            ha="center", fontsize=9, color=INK)
    figure("Q8-patient-workflow", fig)


def main() -> None:
    for path in (RAW, TABLES, FIGURES):
        path.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
        "axes.spines.right": False, "axes.edgecolor": "#83909C", "grid.color": LIGHT,
        "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "legend.frameon": False, "lines.linewidth": 1.65, "lines.markersize": 5,
        "axes.titleweight": "bold",
    })
    manifest = {
        "seed": course.SEED,
        "e4_feature_counts": [5, course.K_SELECT, 50],
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit-learn": sklearn.__version__,
        "matplotlib": matplotlib.__version__,
    }
    # A single BLAS thread avoids overhead on these small teaching datasets.
    with threadpool_limits(limits=1):
        run_experiments()
    for build in (q1_depth, q2_learning, q3_stability, q4_preprocessing,
                  q5_groups, q6_selection, q7_shift, q8_flowchart):
        build()
    (RAW / "run-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Results: {RESULTS}")


if __name__ == "__main__":
    main()
