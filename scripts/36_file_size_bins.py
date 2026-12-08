"""Round-3 feedback, Part A steps 1-3: does file size (SLOC) relate to DroidDetect p(AI)? Python only, no SLOC band.

    .venv/bin/python scripts/36_file_size_bins.py   # writes results/feedback3/partA/*.csv and figs/*.png

1. Full table of every scored Python file (3,901): year, repo, path, SLOC, droid_p_ai, read from data/detect/detect.sqlite.
2. SLOC per year: boxplot (n on each box) and a table of median, IQR, min, max.
3. Per year, k = 5 equal-count bins by SLOC (rank-based, so bins differ in size by at most one file even with tied SLOC).
   (a) p(AI) boxplots per bin per year; Spearman(SLOC, p(AI)) per year and pooled.
   (b) Random baseline: 1,000 random splits of each year into 5 groups of the same sizes (seed 448). Statistics: range of
       group means (max - min) and Kruskal-Wallis H. Empirical p = (1 + #random >= observed) / (1 + 1,000).
No new scoring. Nothing outside results/feedback3/partA/ is written.
"""
import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats as st  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, RESULTS  # noqa: E402

DB = ROOT / "data" / "detect" / "detect.sqlite"
OUT = RESULTS / "feedback3" / "partA"
FIGS = OUT / "figs"
YEARS = [2022, 2023, 2024, 2025, 2026]
EXPECTED = {2022: 76, 2023: 252, 2024: 422, 2025: 2916, 2026: 235}
K, N_RAND, SEED = 5, 1000, 448
BAND_LO, BAND_HI = 30, 300  # the old analysis band (scripts/24_descriptive.py)
SMALL_BIN = 30  # bins with fewer files than this are flagged as small


def load():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    d = pd.read_sql("SELECT year, repo, path, sloc, is_test, droid_p_ai FROM files WHERE language = 'python'", con)
    con.close()
    got = d.groupby("year").size().to_dict()
    assert got == EXPECTED, f"Python file counts {got} != {EXPECTED}"
    assert d.droid_p_ai.notna().all() and d.sloc.notna().all()
    assert not d.duplicated(["year", "repo", "path"]).any()
    d["in_band_30_300"] = d.sloc.between(BAND_LO, BAND_HI)
    return d.sort_values(["year", "repo", "path"]).reset_index(drop=True)


def equal_bins(s, k=K):
    """Bin labels 1..k with equal counts (sizes differ by at most 1); ties in SLOC are broken by row order."""
    r = s.rank(method="first").astype(int) - 1
    sizes = [len(a) for a in np.array_split(np.arange(len(s)), k)]
    edges = np.cumsum(sizes)
    return pd.Series(np.searchsorted(edges, r.values, side="right") + 1, index=s.index)


def kw(groups):
    return st.kruskal(*groups).statistic


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    d = load()
    d.to_csv(OUT / "file_table.csv", index=False)

    # ---- 2. SLOC per year -------------------------------------------------------------------------------------------
    rows = []
    for y in YEARS:
        s = d[d.year == y].sloc
        q1, q3 = s.quantile([.25, .75])
        rows.append({"year": y, "files": len(s), "repos": d[d.year == y].repo.nunique(), "median": s.median(), "q1": q1, "q3": q3,
                     "iqr": q3 - q1, "min": s.min(), "max": s.max(), "mean": s.mean(), "share_in_30_300": d[d.year == y].in_band_30_300.mean()})
    s = d.sloc
    rows.append({"year": "all", "files": len(s), "repos": d.groupby(["year", "repo"]).ngroups, "median": s.median(), "q1": s.quantile(.25),
                 "q3": s.quantile(.75), "iqr": s.quantile(.75) - s.quantile(.25), "min": s.min(), "max": s.max(), "mean": s.mean(),
                 "share_in_30_300": d.in_band_30_300.mean()})
    pd.DataFrame(rows).to_csv(OUT / "sloc_by_year.csv", index=False)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    data = [d[d.year == y].sloc for y in YEARS]
    ax.boxplot(data, tick_labels=[str(y) for y in YEARS], showfliers=True, flierprops={"markersize": 2, "alpha": .4})
    ax.set_yscale("log")
    ax.axhspan(BAND_LO, BAND_HI, color="#d95f02", alpha=.08, label="old 30-300 band")
    ax.plot(range(1, len(data) + 1), [x.mean() for x in data], "D", color="#d95f02", markersize=5, label="mean")
    for i, x in enumerate(data, 1):
        q1, q3 = x.quantile([.25, .75])
        ax.text(i, 0.75, f"n = {len(x)}\nmed = {x.median():.0f}\nIQR {q1:.0f}-{q3:.0f}", ha="center", va="top", fontsize=8)
    ax.set_ylim(0.1, d.sloc.max() * 1.5)
    ax.set(xlabel="year", ylabel="SLOC (non-blank lines, log scale)",
           title="Python file size per year (all 3,901 scored files)\nbox = IQR, line = median, whiskers = 1.5 x IQR, dots = outliers")
    ax.legend(loc="upper left", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGS / "sloc_boxplot_by_year.png", dpi=150)
    plt.close(fig)

    # histogram per year: same log-spaced bins everywhere, y = share of that year's files so 2025 (n=2,916) and 2022 (n=76) compare
    edges = np.logspace(0, np.log10(d.sloc.max() + 1), 31)
    fig, axes = plt.subplots(1, len(YEARS), figsize=(16, 3.8), sharex=True, sharey=True)
    hist_rows = []
    for ax, y in zip(axes, YEARS):
        s = d[d.year == y].sloc
        counts, _ = np.histogram(s, bins=edges)
        for lo, hi, c in zip(edges[:-1], edges[1:], counts):
            hist_rows.append({"year": y, "sloc_lo": lo, "sloc_hi": hi, "files": int(c), "share": c / len(s)})
        ax.bar(edges[:-1], counts / len(s) * 100, width=np.diff(edges), align="edge", color="#7570b3", edgecolor="white", linewidth=.4)
        ax.axvspan(BAND_LO, BAND_HI, color="#d95f02", alpha=.08, label="old 30-300 band")
        ax.axvline(s.median(), color="#d95f02", linestyle="--", linewidth=1.2, label="median")
        ax.set_xscale("log")
        ax.set_title(f"{y}  (n = {len(s)}, median {s.median():.0f})", fontsize=10)
        ax.set_xlabel("SLOC (log scale)")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("% of that year's files")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, fontsize=8, frameon=False)
    fig.suptitle("Python file size distribution per year (30 log-spaced bins, same bins in every panel; 2022 and 2026 are small, so their bars are lumpy)", fontsize=10)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(FIGS / "sloc_histogram_by_year.png", dpi=150)
    plt.close(fig)
    pd.DataFrame(hist_rows).to_csv(OUT / "sloc_histogram_counts.csv", index=False)

    # ---- 3. equal-count bins per year --------------------------------------------------------------------------------
    d["size_bin"] = 0
    for y in YEARS:
        m = d.year == y
        d.loc[m, "size_bin"] = equal_bins(d.loc[m, "sloc"])
    d[["year", "repo", "path", "sloc", "droid_p_ai", "size_bin"]].to_csv(OUT / "file_size_bins.csv", index=False)

    rows = []
    for (y, b), g in d.groupby(["year", "size_bin"]):
        rows.append({"year": y, "bin": b, "files": len(g), "sloc_min": g.sloc.min(), "sloc_max": g.sloc.max(), "sloc_median": g.sloc.median(),
                     "p_ai_mean": g.droid_p_ai.mean(), "p_ai_median": g.droid_p_ai.median(), "p_ai_sd": g.droid_p_ai.std(),
                     "share_p_ai_ge_0.5": (g.droid_p_ai >= .5).mean(), "repos": g.repo.nunique(), "small_bin": len(g) < SMALL_BIN})
    bins = pd.DataFrame(rows)
    sizes = bins.groupby("year").files.agg(["min", "max"])
    assert (sizes["max"] - sizes["min"] <= 1).all(), "bins are not equal-sized"
    bins.to_csv(OUT / "size_bins_by_year.csv", index=False)

    # (a) Spearman per year and pooled
    rows = []
    for y in YEARS + ["all"]:
        g = d if y == "all" else d[d.year == y]
        r, p = st.spearmanr(g.sloc, g.droid_p_ai)
        rows.append({"year": y, "files": len(g), "spearman_rho": r, "p_value": p})
    # pooled, but within-year: rank-transform inside each year first, so the year effect does not leak in
    rs = d.groupby("year")[["sloc", "droid_p_ai"]].rank(pct=True)
    r, p = st.pearsonr(rs.sloc, rs.droid_p_ai)
    rows.append({"year": "all, within-year ranks", "files": len(d), "spearman_rho": r, "p_value": p})
    pd.DataFrame(rows).to_csv(OUT / "spearman_sloc_p_ai.csv", index=False)

    fig, axes = plt.subplots(1, len(YEARS), figsize=(16, 4.2), sharey=True)
    sp = pd.DataFrame(rows).set_index("year")
    for ax, y in zip(axes, YEARS):
        bb = bins[bins.year == y]
        data = [d[(d.year == y) & (d.size_bin == b)].droid_p_ai for b in bb.bin]
        ax.boxplot(data, tick_labels=[f"{lo}-{hi}\nn={n}" for lo, hi, n in zip(bb.sloc_min, bb.sloc_max, bb.files)],
                   flierprops={"markersize": 2, "alpha": .4})
        ax.plot(range(1, len(bb) + 1), bb.p_ai_mean, "D", color="#d95f02", markersize=4, label="mean")
        flag = " (small bins)" if bb.small_bin.any() else ""
        ax.set_title(f"{y}{flag}\nSpearman rho = {sp.loc[y, 'spearman_rho']:.2f}", fontsize=10)
        ax.tick_params(axis="x", labelsize=7)
        ax.set_xlabel("SLOC bin (range, n)")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("DroidDetect p(AI)")
    axes[0].legend(loc="lower left", fontsize=8)
    fig.suptitle("DroidDetect p(AI) by within-year SLOC quintile (5 equal-count bins per year)", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIGS / "p_ai_by_size_bin.png", dpi=150)
    plt.close(fig)

    # (b) random baseline
    rng = np.random.default_rng(SEED)
    rows, nulls = [], []
    for y in YEARS:
        g = d[d.year == y]
        v = g.droid_p_ai.to_numpy()
        lab = g.size_bin.to_numpy()
        obs_groups = [v[lab == b] for b in range(1, K + 1)]
        obs_range = max(x.mean() for x in obs_groups) - min(x.mean() for x in obs_groups)
        obs_h = kw(obs_groups)
        rr, hh = np.empty(N_RAND), np.empty(N_RAND)
        for i in range(N_RAND):
            perm = lab[rng.permutation(len(lab))]  # same group sizes as the size bins
            gr = [v[perm == b] for b in range(1, K + 1)]
            means = [x.mean() for x in gr]
            rr[i], hh[i] = max(means) - min(means), kw(gr)
        nulls.append(pd.DataFrame({"year": y, "draw": np.arange(N_RAND), "range_of_means": rr, "kruskal_h": hh}))
        rows.append({"year": y, "files": len(g), "bin_size_min": min(map(len, obs_groups)), "bin_size_max": max(map(len, obs_groups)),
                     "obs_range_of_means": obs_range, "rand_range_median": np.median(rr), "rand_range_p95": np.percentile(rr, 95),
                     "p_emp_range": (1 + (rr >= obs_range).sum()) / (1 + N_RAND),
                     "obs_kruskal_h": obs_h, "rand_h_median": np.median(hh), "rand_h_p95": np.percentile(hh, 95),
                     "p_emp_h": (1 + (hh >= obs_h).sum()) / (1 + N_RAND), "kruskal_p_asymptotic": st.kruskal(*obs_groups).pvalue,
                     "n_random": N_RAND, "seed": SEED})
    base = pd.DataFrame(rows)
    base.to_csv(OUT / "random_baseline.csv", index=False)
    pd.concat(nulls).to_csv(OUT / "random_baseline_draws.csv", index=False)

    fig, axes = plt.subplots(1, len(YEARS), figsize=(16, 3.6))
    nd = pd.concat(nulls)
    for ax, y in zip(axes, YEARS):
        r = nd[nd.year == y].range_of_means
        o = base.set_index("year").loc[y]
        ax.hist(r, bins=40, color="#999999")
        ax.axvline(o.obs_range_of_means, color="#d95f02", lw=2, label="SLOC bins")
        ax.set_title(f"{y} (n={int(o.files)})\nempirical p = {o.p_emp_range:.3f}", fontsize=10)
        ax.set_xlabel("max - min of the 5 group means")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel(f"random splits (of {N_RAND})")
    axes[0].legend(fontsize=8)
    fig.suptitle(f"SLOC bins vs {N_RAND} random equal splits (seed {SEED}): spread of group mean p(AI)", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIGS / "random_baseline_range.png", dpi=150)
    plt.close(fig)

    print(pd.read_csv(OUT / "sloc_by_year.csv").round(2).to_string(index=False))
    print(bins.round(3).to_string(index=False))
    print(pd.read_csv(OUT / "spearman_sloc_p_ai.csv").round(4).to_string(index=False))
    print(base.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
