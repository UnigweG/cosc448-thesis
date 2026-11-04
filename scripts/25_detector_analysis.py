"""Detector analysis, Python only: feature by feature, threshold curves, where the two detectors contradict, why 2022
reads as AI, and the two line plots (code + comments, and strict code).

    python3 scripts/25_detector_analysis.py   # writes results/feedback/*.csv and results/feedback/figs/*.png

Scopes: "band" = Python files with 30-300 SLOC (primary analysis set), "python" = every scored Python file.
Orientation for every plot: both detectors read "higher = more AI-like". Binoculars is inverted as 1 - bino_score
(its original score has LOWER = more AI-like). No label is treated as truth; 2022 (one Python repo) is only a
reference distribution. Matched thresholds, repo-level links and the 2022-anchored calibration are in 29_threshold_link.py.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats as st  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS  # noqa: E402

OUT = RESULTS / "feedback"
FIGS = OUT / "figs"
FIGS.mkdir(parents=True, exist_ok=True)
YEARS = [2022, 2023, 2024, 2025, 2026]
COL = {2022: "#222222", 2023: "#1b9e77", 2024: "#d95f02", 2025: "#7570b3", 2026: "#e7298a"}
FEATURES = ["bino_score", "obs_logppl", "perf_logppl", "xppl", "droid_p_ai", "droid_logit_ai", "droid_ai_chunk_share"]


def auc(a, b):
    """P(random a > random b) (Mann-Whitney). 0.5 = no separation."""
    a, b = np.asarray(a), np.asarray(b)
    if len(a) == 0 or len(b) == 0:
        return np.nan
    r = st.rankdata(np.concatenate([a, b]))
    return (r[:len(a)].sum() - len(a) * (len(a) + 1) / 2) / (len(a) * len(b))


def cohens_d(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 2 or len(b) < 2:
        return np.nan
    sp = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return (a.mean() - b.mean()) / sp if sp else np.nan


def repo_boot_ci(df, col, rng, n=400):
    """95% interval of the mean of `col`, resampling whole repos (files in a repo are not independent)."""
    groups = [g[col].to_numpy() for _, g in df.groupby("repo")]
    if len(groups) < 2:
        return np.nan, np.nan
    m = [np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]).mean() for _ in range(n)]
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


def main():
    f = pd.read_csv(RESULTS / "detect" / "file_level.csv", low_memory=False)
    py = f[f.language == "python"].copy()
    py["bino_ai"] = 1 - py.bino_score
    py["kind"] = np.where(py.is_test == 1, "test", "src")
    py["comment_density"] = py.sq_comment_lines_density
    scopes = {"band": py[py.sloc.between(30, 300)], "python": py}
    rng = np.random.default_rng(448)

    # ---------- B: feature by feature (which pieces separate 2022 from later) ---------------------------------------------
    rows = []
    for scope, g in scopes.items():
        b, l = g[g.year == 2022], g[g.year.between(2023, 2025)]
        for c in FEATURES:
            orient = -1 if c in ("bino_score", "obs_logppl", "perf_logppl") else 1  # so that higher = more AI-like
            rows.append({"scope": scope, "feature": c, "n_2022": b[c].notna().sum(), "n_2023_25": l[c].notna().sum(),
                         "mean_2022": b[c].mean(), "mean_2023_25": l[c].mean(), "median_2022": b[c].median(),
                         "median_2023_25": l[c].median(), "std_2022": b[c].std(), "std_2023_25": l[c].std(),
                         "auc_later_more_ai_than_2022": auc(orient * l[c].dropna(), orient * b[c].dropna()),
                         "cohens_d_later_minus_2022": orient * cohens_d(l[c].dropna(), b[c].dropna())})
    pd.DataFrame(rows).to_csv(OUT / "detector_features_2022_vs_later.csv", index=False)

    rows = []
    for scope, g in scopes.items():
        for y in YEARS:
            gy = g[g.year == y]
            for c in FEATURES:
                lo, hi = repo_boot_ci(gy, c, rng)
                rows.append({"scope": scope, "year": y, "feature": c, "files": gy[c].notna().sum(), "repos": gy.repo.nunique(),
                             "mean": gy[c].mean(), "median": gy[c].median(), "std": gy[c].std(), "mean_ci_lo": lo, "mean_ci_hi": hi})
    pd.DataFrame(rows).to_csv(OUT / "detector_features_by_year.csv", index=False)
    scopes["band"][["bino_score", "obs_logppl", "perf_logppl", "xppl", "droid_p_ai", "droid_logit_ai", "sloc", "qwen_tokens",
                    "comment_density", "bytes"]].corr(method="spearman").to_csv(OUT / "detector_feature_spearman.csv")

    # ---------- C: threshold curves (share flagged against threshold) -----------------------------------------------------
    rows = []
    for scope, g in scopes.items():
        for y in YEARS:
            gy = g[g.year == y]
            for t in np.linspace(0, 1, 101):
                rows.append({"scope": scope, "year": y, "detector": "droid", "threshold": t, "share_flagged": (gy.droid_p_ai >= t).mean()})
            for t in np.linspace(0.3, 1.3, 101):  # binoculars: flagged when score <= t
                rows.append({"scope": scope, "year": y, "detector": "binoculars", "threshold": t, "share_flagged": (gy.bino_score <= t).mean()})
    curves = pd.DataFrame(rows)
    curves.to_csv(OUT / "threshold_curves.csv", index=False)

    for scope, g in scopes.items():
        fig, ax = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
        for y in YEARS:
            n = int((g.year == y).sum())
            for a, det in zip(ax, ("droid", "binoculars")):
                d = curves[(curves.scope == scope) & (curves.year == y) & (curves.detector == det)]
                a.plot(d.threshold, d.share_flagged, color=COL[y], lw=2 if y == 2022 else 1.4, label=f"{y} (n={n})")
        ax[0].axvline(0.5, color="grey", ls=":")
        ax[0].set(title="DroidDetect: share of files with p(AI) >= threshold", xlabel="threshold on droid_p_ai", ylabel="share of files flagged")
        ax[1].set(title="Binoculars: share of files with score <= threshold", xlabel="threshold on bino_score (lower = more AI-like)")
        ax[0].legend(title=f"year, Python {scope}", fontsize=8)
        for a in ax:
            a.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(FIGS / f"threshold_curves_{scope}.png", dpi=150)
        plt.close(fig)

        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        for y in YEARS:
            gy = g[g.year == y]
            for a, c in zip(ax, ["bino_score", "droid_p_ai"]):
                x = np.sort(gy[c].to_numpy())
                a.plot(x, np.arange(1, len(x) + 1) / len(x), color=COL[y], lw=2 if y == 2022 else 1.4, label=str(y))
        ax[0].set(title="Binoculars score, empirical CDF (left = more AI-like)", xlabel="bino_score", ylabel="cumulative share of files")
        ax[1].set(title="DroidDetect p(AI), empirical CDF (right = more AI-like)", xlabel="droid_p_ai")
        ax[0].legend(title=f"year, Python {scope}", fontsize=8)
        for a in ax:
            a.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(FIGS / f"score_cdf_{scope}.png", dpi=150)
        plt.close(fig)

    # ---------- where the detectors contradict ---------------------------------------------------------------------------------
    rows = []
    for scope, g in scopes.items():
        hi_b, lo_b = g.bino_score >= g.bino_score.quantile(0.75), g.bino_score <= g.bino_score.quantile(0.25)
        hi_d, lo_d = g.droid_p_ai >= 0.9, g.droid_p_ai <= 0.2
        groups = {"droid_AI_bino_human": g[hi_d & hi_b], "droid_human_bino_AI": g[lo_d & lo_b], "both_AI": g[hi_d & lo_b],
                  "both_human": g[lo_d & hi_b], "all files": g}
        for name, gg in groups.items():
            rows.append({"scope": scope, "group": name, "files": len(gg), "median_sloc": gg.sloc.median(),
                         "median_qwen_tokens": gg.qwen_tokens.median(), "median_comment_density": gg.comment_density.median(),
                         "test_share": (gg.is_test == 1).mean(), "share_2022": (gg.year == 2022).mean(), "share_2025": (gg.year == 2025).mean()})
    pd.DataFrame(rows).to_csv(OUT / "detector_contradictions.csv", index=False)

    # ---------- D: why 2022 reads as AI (inside Python) -----------------------------------------------------------------------
    rows = []
    for scope, g in scopes.items():
        base = g[g.year == 2022]
        b = base.assign(sloc_bin=pd.cut(base.sloc, [0, 30, 60, 120, 300, 10 ** 6]).astype(str),
                        comment_bin=pd.cut(base.comment_density.fillna(-1), [-2, -0.5, 0, 5, 15, 101]).astype(str))
        for dim in ("kind", "sloc_bin", "comment_bin", "repo"):
            for k, gg in b.groupby(dim):
                rows.append({"scope": scope, "slice": dim, "value": k, "files": len(gg), "droid_flag_share_0.5": (gg.droid_p_ai >= .5).mean(),
                             "droid_p_ai_median": gg.droid_p_ai.median(), "bino_median": gg.bino_score.median()})
    pd.DataFrame(rows).to_csv(OUT / "calibration_2022_why_flagged.csv", index=False)

    rows = []
    for scope, g in scopes.items():
        for c in ["sloc", "qwen_tokens", "comment_density", "sq_cognitive_complexity", "sq_dead_total", "bytes"]:
            for label, d in (("2022 files", g[g.year == 2022]), ("all years", g)):
                for det in ["droid_p_ai", "bino_score"]:
                    x = d[[c, det]].dropna()
                    rows.append({"scope": scope, "files": label, "variable": c, "detector": det, "n": len(x),
                                 "spearman": st.spearmanr(x[c], x[det])[0] if len(x) > 3 else np.nan})
    pd.DataFrame(rows).to_csv(OUT / "calibration_2022_confounders.csv", index=False)

    # ---------- J: two line plots, file level per year, one detector inverted -----------------------------------------------
    plot_year_lines(scopes["band"], OUT, FIGS, rng, "python_30_300", "Python files, 30-300 SLOC (code + comments)")
    plot_year_lines(py, OUT, FIGS, rng, "python_all", "all scored Python files (code + comments)")
    nc = OUT / "file_level_nocomments.csv"
    if nc.exists():
        n = pd.read_csv(nc, low_memory=False)
        plot_year_lines(n, OUT, FIGS, rng, "python_30_300_nocomments", "the same Python files, comments and docstrings removed")
        plot_comparison(scopes["band"], n, OUT, FIGS)


def plot_year_lines(df, out, figs, rng, suffix, title, bino_col="bino_score", droid_col="droid_p_ai"):
    """Mean and median per year of both detectors on a 'higher = more AI-like' axis (Binoculars shown as 1 - score)."""
    rows = []
    for y in YEARS:
        g = df[df.year == y]
        if g.empty:
            continue
        g = g.assign(bino_ai=1 - g[bino_col], d=g[droid_col])
        for name, col in [("Binoculars (1 - score)", "bino_ai"), ("DroidDetect p(AI)", "d")]:
            lo, hi = repo_boot_ci(g, col, rng)
            rows.append({"year": y, "detector": name, "files": len(g), "repos": g.repo.nunique(), "mean": g[col].mean(),
                         "median": g[col].median(), "std": g[col].std(), "mean_ci_lo": lo, "mean_ci_hi": hi})
    t = pd.DataFrame(rows)
    t.to_csv(out / f"line_plot_{suffix}.csv", index=False)
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    spec = [("DroidDetect p(AI)", "#d95f02", "left"), ("Binoculars (1 - score)", "#1b9e77", "right")]
    repos = t.drop_duplicates("year").set_index("year").repos
    for panel, stat in zip(ax, ["mean", "median"]):
        twin = panel.twinx()
        for name, c, side in spec:
            s = t[t.detector == name]
            a = panel if side == "left" else twin
            a.plot(s.year, s[stat], marker="o", color=c, label=name)
            if stat == "mean":
                multi = s.repos > 1  # a one-repo year has no repo-resampled interval
                a.fill_between(s.year[multi], s.mean_ci_lo[multi], s.mean_ci_hi[multi], color=c, alpha=0.15)
            a.set_ylabel(name + (" (higher = more AI-like)" if side == "left" else ", inverted (higher = more AI-like)"), color=c)
            a.tick_params(axis="y", colors=c)
        panel.set_xticks(YEARS)
        panel.set_xticklabels([f"{y}\n{repos.get(y, 0)} repo{'s' if repos.get(y, 0) != 1 else ''}" for y in YEARS])
        panel.spines[["top"]].set_visible(False)
        twin.spines[["top"]].set_visible(False)
        panel.set_xlabel("year")
    ax[0].set_title(f"Mean per year, {title}\nband = 95% interval resampling repos (none for one-repo years)", fontsize=10)
    ax[1].set_title("Median per year (the two y-axes are scaled independently)", fontsize=10)
    fig.tight_layout()
    fig.savefig(figs / f"line_plot_{suffix}.png", dpi=150)
    plt.close(fig)


def plot_comparison(with_c, without_c, out, figs):
    """Same files, same detectors: scores with comments versus with comments and docstrings stripped."""
    keys = ["year", "repo", "path"]
    both = with_c[keys + ["bino_score", "droid_p_ai"]].merge(without_c[keys + ["bino_score", "droid_p_ai"]], on=keys, suffixes=("_with", "_without"))
    rows = []
    for y in YEARS:
        g = both[both.year == y]
        if g.empty:
            continue
        for det, a, b, sign in [("DroidDetect p(AI)", "droid_p_ai_with", "droid_p_ai_without", 1),
                                ("Binoculars (1 - score)", "bino_score_with", "bino_score_without", -1)]:
            va = g[a] if sign == 1 else 1 - g[a]
            vb = g[b] if sign == 1 else 1 - g[b]
            rows.append({"year": y, "detector": det, "files": len(g), "repos": g.repo.nunique(), "mean_with_comments": va.mean(),
                         "mean_without_comments": vb.mean(), "median_with_comments": va.median(), "median_without_comments": vb.median(),
                         "mean_change": (vb - va).mean(), "share_files_score_goes_up_when_stripped": (vb > va).mean()})
    t = pd.DataFrame(rows)
    t.to_csv(out / "comments_vs_no_comments.csv", index=False)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for a, det in zip(ax, ["DroidDetect p(AI)", "Binoculars (1 - score)"]):
        s = t[t.detector == det]
        a.plot(s.year, s.mean_with_comments, marker="o", color="#555555", label="code + comments")
        a.plot(s.year, s.mean_without_comments, marker="s", color="#d95f02", label="strict code, no comments")
        a.set(title=det + ": mean per year (same files)", xlabel="year", ylabel="higher = more AI-like")
        a.set_xticks(YEARS)
        a.spines[["top", "right"]].set_visible(False)
    ax[0].legend()
    fig.tight_layout()
    fig.savefig(figs / "comments_vs_no_comments.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
