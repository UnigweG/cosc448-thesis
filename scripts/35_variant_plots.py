"""Graphs for the three comment variants (all_comments / inline_only / no_comments), Python files, per year.

DroidDetect only (Binoculars was dropped: it is a text detector). Reads results/feedback2/file_level_variants.csv,
written by 32_score_variants.py --export. Writes results/feedback2/figs/ and summary CSVs in results/feedback2/.
Every legend carries the number of files behind each line.

    python3 scripts/35_variant_plots.py                    # band scope (whatever 32 exported)
    python3 scripts/35_variant_plots.py --in other.csv     # any file with the same columns

Figures
  1. variant_by_year_droid_p_ai.png      mean and median per year, one line per comment variant
  2. droid_per_file_<year>_lines.png      DroidDetect, one point per file, files sorted by their all_comments score;
                                         one line per variant, so each file's movement is visible
     droid_per_file_<year>_clusters.png   the same numbers as three clusters (jittered points + box)
  3. ecdf_droid_overall_by_year.png       cumulative distribution of DroidDetect p(AI) over all files of a year,
                                         one line per year (as-committed files)
     ecdf_droid_<variant>_by_year.png     the same, once per comment variant
     ecdf_droid_<year>_by_variant.png     one figure per year, one line per comment variant
     ecdf_droid_grid.png                  all of the above on one page
  Tables: variant_by_year_summary.csv, ecdf_summary.csv (quantiles, shares above cut-offs, KS distance to 2022)
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "feedback2"
FIGS = OUT / "figs"

VARIANTS = ["all_comments", "inline_only", "no_comments"]
VLABEL = {"all_comments": "all comments (as committed)", "inline_only": "inline / small comments only",
          "no_comments": "no comments"}
# Okabe-Ito colour-blind-safe palette. Variants also differ in line style so they survive greyscale.
VCOLOR = {"all_comments": "#0072B2", "inline_only": "#D55E00", "no_comments": "#009E73"}
VSTYLE = {"all_comments": "-", "inline_only": "--", "no_comments": ":"}
YEAR_COLOR = {2022: "#E69F00", 2023: "#56B4E9", 2024: "#009E73", 2025: "#0072B2", 2026: "#CC79A7"}
YEAR_RAMP = list(YEAR_COLOR.values())
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"

plt.rcParams.update({"font.family": "sans-serif", "font.size": 9, "axes.edgecolor": "#c3c2b7",
                     "axes.labelcolor": INK2, "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlecolor": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": "#fcfcfb",
                     "axes.facecolor": "#fcfcfb", "savefig.facecolor": "#fcfcfb"})

DROID = ("droid_p_ai", "DroidDetect p(AI)", "p(AI)  (higher = more AI-like)")


def ecdf(values):
    """Empirical cumulative distribution: x = sorted scores, y = share of files with a score <= x."""
    x = np.sort(np.asarray(values, dtype=float))
    x = x[~np.isnan(x)]
    return x, np.arange(1, len(x) + 1) / len(x)


def describe(v):
    v = pd.Series(v).dropna()
    q = v.quantile([0.1, 0.25, 0.5, 0.75, 0.9])
    return {"files": len(v), "mean": v.mean(), "std": v.std(), "median": q[0.5], "p10": q[0.1], "p25": q[0.25],
            "p75": q[0.75], "p90": q[0.9], "iqr": q[0.75] - q[0.25]}


def ks(a, b):
    """Kolmogorov-Smirnov distance = the largest vertical gap between two ECDFs (and its p-value)."""
    try:
        from scipy.stats import ks_2samp
        r = ks_2samp(a, b)
        return r.statistic, r.pvalue
    except ImportError:
        grid = np.union1d(a, b)
        fa = np.searchsorted(np.sort(a), grid, side="right") / len(a)
        fb = np.searchsorted(np.sort(b), grid, side="right") / len(b)
        return np.abs(fa - fb).max(), np.nan


def style(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def end_label(ax, x, y, text, color):
    ax.annotate(text, (x, y), xytext=(4, 0), textcoords="offset points", va="center", fontsize=8, color=INK2)
    ax.plot([x], [y], "o", ms=4, color=color)


# ---------------------------------------------------------------- 1. per-year lines, one per variant
def variant_by_year(d):
    col, name, axis = DROID
    rows = []
    years = sorted(d.year.unique())
    n_year = d[d.variant == "all_comments"].groupby("year").size()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=True)
    for stat, ax in zip(["mean", "median"], axes):
        for v in VARIANTS:
            g = d[d.variant == v].groupby("year")[col]
            if g.ngroups == 0:
                continue
            s = g.mean() if stat == "mean" else g.median()
            n = int(g.size().sum())
            ax.plot(s.index, s.values, VSTYLE[v], marker="o", lw=2, ms=5, color=VCOLOR[v],
                    label=f"{VLABEL[v]} ({n} files)")
        ax.set_title(f"{stat} per year")
        ax.set_xticks(years, [f"{y}\nn = {n_year.get(y, 0)}" for y in years])
        ax.set_ylim(0, 1)
        style(ax, "year (n = files in the year, as committed)", axis if stat == "mean" else "")
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    fig.suptitle("DroidDetect: Python files (30-300 SLOC), three comment variants.\n"
                 "2022 and 2026 are one repository each", color=INK)
    fig.tight_layout()
    fig.savefig(FIGS / "variant_by_year_droid_p_ai.png", dpi=150)
    plt.close(fig)
    for (v, y), g in d.groupby(["variant", "year"]):
        rows.append({"detector": name, "variant": v, "year": y, **describe(g[col])})
    pd.DataFrame(rows).to_csv(OUT / "variant_by_year_summary.csv", index=False)


# ---------------------------------------------------------------- 2. DroidDetect per file, per year
def per_file(d):
    col = DROID[0]
    w = d.pivot_table(index=["year", "repo", "path", "content_hash"], columns="variant", values=col).reset_index()
    have = [v for v in VARIANTS if v in w.columns]
    w = w.dropna(subset=have)   # only files scored in every variant, so the lines compare the same files
    for year, g in w.groupby("year"):
        g = g.sort_values("all_comments").reset_index(drop=True)
        x = np.arange(1, len(g) + 1)
        big = len(g) > 300
        fig, ax = plt.subplots(figsize=(10, 5.2))
        lo, hi = g[have].min(axis=1), g[have].max(axis=1)
        ax.vlines(x, lo, hi, color="#c3c2b7", lw=0.25 if big else 0.7, zorder=0, label="range of the file's 3 scores")
        for v in have:
            if v == "all_comments":
                ax.plot(x, g[v], "-", lw=1.8, color=VCOLOR[v], label=f"{VLABEL[v]} (n = {len(g)})", zorder=3)
            else:
                ax.plot(x, g[v], "", marker="o" if v == "inline_only" else "s", ms=1.8 if big else 3.5, lw=0,
                        color=VCOLOR[v], alpha=0.7, label=f"{VLABEL[v]} (n = {len(g)})", zorder=2)
        ax.set_ylim(-0.02, 1.02)
        ax.set_xlim(0, len(g) + 1)
        style(ax, f"file, sorted by its all-comments score (n = {len(g)} files, {g.repo.nunique()} repo{"s" if g.repo.nunique() != 1 else ""})", DROID[2])
        ax.set_title(f"DroidDetect per file, {year}: how each file's score moves when comments are removed")
        ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
        fig.tight_layout()
        fig.savefig(FIGS / f"droid_per_file_{year}_lines.png", dpi=150)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(7, 4.6))
        rng = np.random.default_rng(int(year))
        for i, v in enumerate(have):
            jitter = rng.uniform(-0.18, 0.18, len(g))
            ax.scatter(i + jitter, g[v], s=3 if big else 9, color=VCOLOR[v], alpha=0.5, lw=0)
            ax.boxplot(g[v], positions=[i], widths=0.5, showfliers=False, medianprops={"color": INK, "lw": 2},
                       boxprops={"color": INK2}, whiskerprops={"color": INK2}, capprops={"color": INK2})
            ax.annotate(f"median {g[v].median():.2f}\nmean {g[v].mean():.2f}", (i, 1.03), ha="center", fontsize=7.5,
                        color=INK2, annotation_clip=False)
        ax.set_xticks(range(len(have)), [f"{VLABEL[v]}\n(n = {len(g)})" for v in have], fontsize=8)
        ax.set_ylim(-0.02, 1.0)
        style(ax, "", DROID[2])
        ax.set_title(f"DroidDetect, {year}: one cluster per comment variant (box = quartiles)", pad=30)
        fig.tight_layout()
        fig.savefig(FIGS / f"droid_per_file_{year}_clusters.png", dpi=150)
        plt.close(fig)


# ---------------------------------------------------------------- 3. cumulative (ECDF) graphs
def ecdf_by_year(ax, d, variant, title):
    for y in sorted(d.year.unique()):
        x, F = ecdf(d.loc[(d.variant == variant) & (d.year == y), DROID[0]])
        if len(x) == 0:
            continue
        c = YEAR_COLOR.get(y, "#666666")
        ax.step(np.r_[0, x, 1], np.r_[0, F, 1], where="post", lw=2, color=c, label=f"{y} (n = {len(x)})")
        ax.plot([np.median(x)], [0.5], "o", ms=4.5, color=c, mec="white", mew=0.6, zorder=4)
    ax.axhline(0.5, color=MUTED, lw=0.8, ls=":")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.01)
    ax.set_title(title)
    style(ax, DROID[2], "share of the year's files with score <= x")
    ax.legend(frameon=False, fontsize=8, loc="upper left", title="year (files)", title_fontsize=8)


def ecdf_by_variant(ax, d, year, title):
    for v in VARIANTS:
        x, F = ecdf(d.loc[(d.variant == v) & (d.year == year), DROID[0]])
        if len(x) == 0:
            continue
        ax.step(np.r_[0, x, 1], np.r_[0, F, 1], where="post", lw=2, ls=VSTYLE[v], color=VCOLOR[v],
                label=f"{VLABEL[v]} (n = {len(x)})")
        ax.plot([np.median(x)], [0.5], "o", ms=4.5, color=VCOLOR[v], mec="white", mew=0.6, zorder=4)
    ax.axhline(0.5, color=MUTED, lw=0.8, ls=":")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.01)
    ax.set_title(title)
    style(ax, DROID[2], "share of files with score <= x")
    ax.legend(frameon=False, fontsize=8, loc="upper left")


def cumulative(d):
    years = sorted(d.year.unique())
    have = [v for v in VARIANTS if (d.variant == v).any()]
    fig, ax = plt.subplots(figsize=(7.2, 5))
    ecdf_by_year(ax, d, "all_comments", "DroidDetect: cumulative distribution of p(AI), one line per year\n"
                 "(Python files 30-300 SLOC, as committed; dots = medians)")
    fig.tight_layout()
    fig.savefig(FIGS / "ecdf_droid_overall_by_year.png", dpi=150)
    plt.close(fig)
    for v in have:
        fig, ax = plt.subplots(figsize=(7.2, 5))
        ecdf_by_year(ax, d, v, f"DroidDetect cumulative distribution per year: {VLABEL[v]}")
        fig.tight_layout()
        fig.savefig(FIGS / f"ecdf_droid_{v}_by_year.png", dpi=150)
        plt.close(fig)
    for y in years:
        fig, ax = plt.subplots(figsize=(7.2, 5))
        ecdf_by_variant(ax, d, y, f"DroidDetect cumulative distribution, {y}: three comment variants")
        fig.tight_layout()
        fig.savefig(FIGS / f"ecdf_droid_{y}_by_variant.png", dpi=150)
        plt.close(fig)
    # one-page grid: top row = one panel per variant (lines = years); bottom row = one panel per year (lines = variants)
    ncol = max(len(have), len(years))
    fig, axes = plt.subplots(2, ncol, figsize=(3.9 * ncol, 8), squeeze=False)
    for i in range(ncol):
        if i < len(have):
            ecdf_by_year(axes[0][i], d, have[i], VLABEL[have[i]])
        else:
            axes[0][i].axis("off")
        if i < len(years):
            ecdf_by_variant(axes[1][i], d, years[i], str(years[i]))
        else:
            axes[1][i].axis("off")
    if len(have) < ncol:   # spare top-right panel: a short reading guide instead of blank space
        g = axes[0][len(have)]
        g.axis("on")
        g.set_xticks([])
        g.set_yticks([])
        for sp in g.spines.values():
            sp.set_visible(False)
        g.text(0, 1, "How to read\n\nCurve at height y and score x:\ny of the year's files score <= x.\n"
               "Further right = more AI-like.\nDot = median (height 0.5).\nn = number of files in that line.\n\n"
               "2022 and 2026 are one repo each,\nso their lines are one project's files.",
               va="top", ha="left", fontsize=9, color=INK2, transform=g.transAxes)
    for ax in axes.flat:
        ax.title.set_fontsize(9)
        if ax.get_legend():
            for t in ax.get_legend().get_texts():
                t.set_fontsize(6.5)
    fig.suptitle("DroidDetect p(AI), cumulative distributions. Top row: each comment variant, one line per year. "
                 "Bottom row: each year, one line per variant.", color=INK)
    fig.tight_layout()
    fig.savefig(FIGS / "ecdf_droid_grid.png", dpi=130)
    plt.close(fig)

    rows = []
    for v in have:
        base = d.loc[(d.variant == v) & (d.year == years[0]), DROID[0]].dropna().to_numpy()
        for y in years:
            s = d.loc[(d.variant == v) & (d.year == y), DROID[0]].dropna().to_numpy()
            if len(s) == 0:
                continue
            D, p = ks(s, base) if y != years[0] else (0.0, 1.0)
            rows.append({"variant": v, "year": y, **describe(s), "share_ge_0.5": (s >= 0.5).mean(),
                         "share_ge_0.9": (s >= 0.9).mean(), f"ks_distance_vs_{years[0]}": D,
                         f"ks_pvalue_vs_{years[0]}": p})
    pd.DataFrame(rows).to_csv(OUT / "ecdf_summary.csv", index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default=str(OUT / "file_level_variants.csv"))
    a = ap.parse_args()
    FIGS.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(a.inp)
    d = d[d[DROID[0]].notna()]
    variant_by_year(d)
    per_file(d)
    cumulative(d)
    print("wrote", FIGS)


if __name__ == "__main__":
    sys.exit(main())
