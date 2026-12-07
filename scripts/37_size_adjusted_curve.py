"""Round-3 feedback, Part A step 4: does file size drive the per-year DroidDetect p(AI) curve?

    .venv/bin/python scripts/37_size_adjusted_curve.py   # needs results/feedback3/partA/file_table.csv from script 36

Per-year mean (and median) p(AI), three ways:
  all          every scored Python file (3,901)
  band_30_300  only files with 30-300 SLOC (the old view, scripts/24-25)
  size_adj     direct standardisation to a common SLOC mix: pooled SLOC quintiles over all 3,901 files define 5 size
               strata; a year's adjusted mean is the equal-weight (0.2 each = the pooled mix) average of its per-stratum means.
               The adjusted median uses the same idea via weights: each file gets weight 0.2 / (files of its year in its stratum).
95% intervals: 2,000 bootstrap resamples of files within year (seed 448), stratum cells resampled as they are, so the
interval reflects file sampling only, not repo clustering.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS  # noqa: E402

OUT = RESULTS / "feedback3" / "partA"
FIGS = OUT / "figs"
YEARS = [2022, 2023, 2024, 2025, 2026]
K, N_BOOT, SEED = 5, 2000, 448
VIEWS = {"all": "all files", "band_30_300": "30-300 SLOC only (old view)", "size_adj": "size-adjusted (pooled SLOC mix)"}
COLORS = {"all": "#222222", "band_30_300": "#d95f02", "size_adj": "#1b9e77"}


def wmedian(v, w):
    o = np.argsort(v)
    c = np.cumsum(w[o]) / w.sum()
    return v[o][np.searchsorted(c, 0.5)]


def stats(g, view):
    v = g.droid_p_ai.to_numpy()
    if view != "size_adj":
        return v.mean(), np.median(v)
    cell = g.groupby("pooled_bin").droid_p_ai
    if cell.ngroups < K:
        return np.nan, np.nan
    w = (1 / K) / g.groupby("pooled_bin").droid_p_ai.transform("size").to_numpy()
    return cell.mean().mean(), wmedian(v, w)


def main():
    d = pd.read_csv(OUT / "file_table.csv")
    assert len(d) == 3901
    # pooled quintiles by rank (ties broken by row order) so each stratum holds 780-781 files
    r = d.sloc.rank(method="first")
    d["pooled_bin"] = pd.qcut(r, K, labels=range(1, K + 1)).astype(int)
    strata = d.groupby("pooled_bin").sloc.agg(files="size", sloc_min="min", sloc_max="max").reset_index()
    strata.to_csv(OUT / "pooled_sloc_strata.csv", index=False)
    mix = d.pivot_table(index="year", columns="pooled_bin", values="sloc", aggfunc="size", fill_value=0)
    mix.columns = [f"stratum_{c}" for c in mix.columns]
    (mix.div(mix.sum(axis=1), axis=0)).round(4).assign(files=mix.sum(axis=1)).to_csv(OUT / "year_sloc_mix.csv")
    assert (mix > 0).all().all(), "a year has an empty pooled stratum"

    rng = np.random.default_rng(SEED)
    rows = []
    for view in VIEWS:
        for y in YEARS:
            g = d[d.year == y]
            if view == "band_30_300":
                g = g[g.in_band_30_300]
            mean, med = stats(g, view)
            if view == "size_adj":  # resample within each stratum cell so no cell empties
                cells = [c.droid_p_ai.to_numpy() for _, c in g.groupby("pooled_bin")]
                boots = np.mean([[c[rng.integers(0, len(c), len(c))].mean() for c in cells] for _ in range(N_BOOT)], axis=1)
            else:
                v = g.droid_p_ai.to_numpy()
                boots = v[rng.integers(0, len(v), (N_BOOT, len(v)))].mean(axis=1)
            rows.append({"view": view, "year": y, "files": len(g), "repos": g.repo.nunique(), "mean": mean, "median": med,
                         "mean_ci_lo": np.percentile(boots, 2.5), "mean_ci_hi": np.percentile(boots, 97.5)})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "curve_three_ways.csv", index=False)

    wide = t.pivot(index="year", columns="view", values="mean")[list(VIEWS)]
    wide["rank_all"] = wide["all"].rank(ascending=False).astype(int)
    wide["rank_band"] = wide["band_30_300"].rank(ascending=False).astype(int)
    wide["rank_size_adj"] = wide["size_adj"].rank(ascending=False).astype(int)
    wide["adj_minus_all"] = wide.size_adj - wide["all"]
    wide.to_csv(OUT / "curve_three_ways_wide.csv")

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.3))
    for panel, stat in zip(ax, ["mean", "median"]):
        for i, (view, label) in enumerate(VIEWS.items()):
            s = t[t.view == view]
            x = s.year + (i - 1) * 0.06
            panel.plot(x, s[stat], marker="o", color=COLORS[view], label=label)
            if stat == "mean":
                panel.errorbar(x, s["mean"], yerr=[s["mean"] - s.mean_ci_lo, s.mean_ci_hi - s["mean"]], fmt="none",
                               color=COLORS[view], capsize=2, lw=1)
        panel.set_xticks(YEARS)
        panel.set_xlabel("year")
        panel.set_ylabel(f"{stat} DroidDetect p(AI)")
        panel.spines[["top", "right"]].set_visible(False)
    ax[0].set_title("Mean p(AI) per year (bars: 95% file bootstrap)", fontsize=10)
    ax[1].set_title("Median p(AI) per year", fontsize=10)
    ax[0].legend(fontsize=8)
    fig.suptitle("Python files: per-year curve, all files vs 30-300 band vs size-adjusted", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIGS / "curve_three_ways.png", dpi=150)
    plt.close(fig)

    print(strata.to_string(index=False))
    print(pd.read_csv(OUT / "year_sloc_mix.csv").to_string(index=False))
    print(t.round(3).to_string(index=False))
    print(wide.round(3).to_string())


if __name__ == "__main__":
    main()
