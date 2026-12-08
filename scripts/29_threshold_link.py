"""Python-only threshold manipulation and the link between the two detectors.

Questions from the meeting: is there a threshold for each detector (probably different values) at which they
flag the same files or show the same year pattern? Do the curves line up when one is inverted? How do the
detectors move together by repo and by year?

Scopes: "band" = Python, 30-300 SLOC (analysis set); "python" = every scored Python file.
Orientation: Droid p(AI) high = AI-like. Binoculars score LOW = AI-like, so bino_ai = 1 - bino_score is the inverted
version (high = AI-like). Both orientations are reported so the sign of any link can be read off.

    python3 scripts/29_threshold_link.py     # writes results/feedback/link_*.csv and figs/link_*.png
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
MIN_REPO_FILES = 10  # a repo needs this many files in the scope to enter a repo-level correlation


def scopes():
    f = pd.read_csv(RESULTS / "detect" / "file_level.csv", low_memory=False)
    py = f[f.language == "python"].copy()
    py["bino_ai"] = 1 - py.bino_score
    return {"band": py[py.sloc.between(30, 300)], "python": py}


def corr(a, b, how="spearman"):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 4 or np.std(a) == 0 or np.std(b) == 0:
        return np.nan
    return st.spearmanr(a, b)[0] if how == "spearman" else st.pearsonr(a, b)[0]


def main():
    rows_match, rows_year, rows_repo, rows_file, rows_grid = [], [], [], [], []
    for scope, g in scopes().items():
        # ---- file level: raw and inverted correlation --------------------------------------------------------------
        rows_file.append({"scope": scope, "files": len(g), "spearman_droid_vs_bino_score": corr(g.droid_p_ai, g.bino_score),
                          "spearman_droid_vs_bino_inverted": corr(g.droid_p_ai, g.bino_ai),
                          "spearman_droid_logit_vs_bino_inverted": corr(g.droid_logit_ai, g.bino_ai)})

        # ---- matched-share thresholds: the cut-offs that flag the same overall share of files -------------------
        for q in (0.05, 0.10, 0.25, 0.50):
            td = g.droid_p_ai.quantile(1 - q)
            tb = g.bino_score.quantile(q)
            fd, fb = g.droid_p_ai >= td, g.bino_score <= tb
            both = (fd & fb).sum()
            rows_match.append({"scope": scope, "overall_share_flagged": q, "droid_threshold": td, "bino_threshold": tb,
                               "files_flagged_each": int(fd.sum()), "both": int(both),
                               "jaccard": both / max((fd | fb).sum(), 1),
                               "both_expected_if_independent": fd.mean() * fb.mean() * len(g)})
            for y in YEARS:
                gy = g[g.year == y]
                rows_year.append({"scope": scope, "overall_share_flagged": q, "year": y, "files": len(gy),
                                  "droid_flag_share": (gy.droid_p_ai >= td).mean() if len(gy) else np.nan,
                                  "bino_flag_share": (gy.bino_score <= tb).mean() if len(gy) else np.nan})

        # ---- repo level: do repos that look AI-like to one detector look AI-like to the other? ------------------
        r = g.groupby(["year", "repo"]).agg(files=("path", "size"), droid_mean=("droid_p_ai", "mean"),
                                           droid_logit_mean=("droid_logit_ai", "mean"), bino_mean=("bino_score", "mean"),
                                           bino_ai_mean=("bino_ai", "mean"), droid_median=("droid_p_ai", "median"),
                                           bino_median=("bino_score", "median")).reset_index()
        r = r[r.files >= MIN_REPO_FILES]
        r.assign(scope=scope).to_csv(OUT / f"link_repo_means_{scope}.csv", index=False)
        rows_repo.append({"scope": scope, "repos": len(r),
                          "spearman_droid_vs_bino_score": corr(r.droid_mean, r.bino_mean),
                          "spearman_droid_vs_bino_inverted": corr(r.droid_mean, r.bino_ai_mean),
                          "pearson_droid_vs_bino_inverted": corr(r.droid_mean, r.bino_ai_mean, "pearson"),
                          "spearman_median_droid_vs_median_bino": corr(r.droid_median, r.bino_median)})

        # ---- joint threshold grid: where do the two detectors flag the same repos / the same files? -------------
        for td in np.round(np.arange(0.50, 1.0, 0.025), 3):
            for tb in np.round(np.arange(0.60, 1.001, 0.025), 3):
                fd, fb = g.droid_p_ai >= td, g.bino_score <= tb
                u = (fd | fb).sum()
                rr = g.assign(fd=fd, fb=fb).groupby(["year", "repo"]).agg(n=("fd", "size"), fd=("fd", "mean"), fb=("fb", "mean"))
                rr = rr[rr.n >= MIN_REPO_FILES]
                rows_grid.append({"scope": scope, "droid_threshold": td, "bino_threshold": tb, "droid_share": fd.mean(),
                                  "bino_share": fb.mean(), "jaccard_files": (fd & fb).sum() / u if u else np.nan,
                                  "repo_spearman_flag_shares": corr(rr.fd, rr.fb)})
    pd.DataFrame(rows_file).to_csv(OUT / "link_file_correlation.csv", index=False)
    match = pd.DataFrame(rows_match)
    match.to_csv(OUT / "link_matched_thresholds.csv", index=False)
    yr = pd.DataFrame(rows_year)
    yr.to_csv(OUT / "link_matched_by_year.csv", index=False)
    pd.DataFrame(rows_repo).to_csv(OUT / "link_repo_correlation.csv", index=False)
    grid = pd.DataFrame(rows_grid)
    grid.to_csv(OUT / "link_threshold_grid.csv", index=False)

    # year-profile similarity at each matched threshold (5 points only; descriptive)
    prof = []
    for (scope, q), d in yr.groupby(["scope", "overall_share_flagged"]):
        d = d.dropna()
        prof.append({"scope": scope, "overall_share_flagged": q, "years": len(d),
                     "pearson_year_profiles": corr(d.droid_flag_share, d.bino_flag_share, "pearson"),
                     "spearman_year_profiles": corr(d.droid_flag_share, d.bino_flag_share)})
    pd.DataFrame(prof).to_csv(OUT / "link_year_profile_similarity.csv", index=False)

    # best threshold pair: by file overlap, and by repo-pattern agreement (grid points that flag 5-60% of files)
    best = []
    for scope, d in grid.groupby("scope"):
        ok = d[(d.droid_share.between(0.05, 0.6)) & (d.bino_share.between(0.05, 0.6))]
        for key in ("jaccard_files", "repo_spearman_flag_shares"):
            top = ok.sort_values(key, ascending=False).head(3)
            for _, t in top.iterrows():
                best.append({"scope": scope, "criterion": key, **t.to_dict()})
    pd.DataFrame(best).to_csv(OUT / "link_best_threshold_pairs.csv", index=False)

    # ---- figures ---------------------------------------------------------------------------------------------------------
    sc = scopes()
    g = sc["band"]
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
    # (1) z-scored year means, droid direct and bino inverted vs bino as is
    ym = g.groupby("year").agg(d=("droid_p_ai", "mean"), b=("bino_score", "mean"))
    z = (ym - ym.mean()) / ym.std(ddof=0)
    ax[0].plot(z.index, z.d, marker="o", color="#d95f02", label="DroidDetect p(AI)")
    ax[0].plot(z.index, z.b, marker="o", color="#1b9e77", ls="--", label="Binoculars score (as is: low = AI-like)")
    ax[0].plot(z.index, -z.b, marker="o", color="#1b9e77", label="Binoculars inverted (high = AI-like)")
    ax[0].axhline(0, color="grey", lw=0.6)
    ax[0].set(title="Year means, z-scored (Python 30-300 SLOC)", xlabel="year", ylabel="standard deviations from the 5-year mean")
    ax[0].set_xticks(YEARS)
    ax[0].legend(fontsize=7)
    # (2) repo means scatter
    r = pd.read_csv(OUT / "link_repo_means_band.csv")
    for y in YEARS:
        s = r[r.year == y]
        ax[1].scatter(s.bino_ai_mean, s.droid_mean, s=s.files / 3 + 8, alpha=0.7, label=str(y))
    rho = corr(r.droid_mean, r.bino_ai_mean)
    ax[1].set(title=f"Repo means (>= {MIN_REPO_FILES} files), Spearman {rho:.2f}", xlabel="Binoculars inverted: 1 - score", ylabel="DroidDetect p(AI)")
    ax[1].legend(fontsize=7, title="year")
    # (3) threshold grid heatmap of repo-pattern agreement
    d = grid[grid.scope == "band"].pivot(index="bino_threshold", columns="droid_threshold", values="repo_spearman_flag_shares")
    im = ax[2].imshow(d.values, origin="lower", aspect="auto", cmap="RdBu_r", vmin=-1, vmax=1,
                      extent=[d.columns.min(), d.columns.max(), d.index.min(), d.index.max()])
    ax[2].set(title="Repo-level Spearman of flag shares,\nby the two thresholds", xlabel="Droid threshold (p(AI) >=)", ylabel="Binoculars threshold (score <=)")
    fig.colorbar(im, ax=ax[2])
    for a in ax[:2]:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGS / "link_overview.png", dpi=150)
    plt.close(fig)

    # matched-share year profiles
    fig, ax = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for a, q in zip(ax, (0.10, 0.25)):
        d = yr[(yr.scope == "band") & (yr.overall_share_flagged == q)]
        a.plot(d.year, d.droid_flag_share, marker="o", color="#d95f02", label="DroidDetect")
        a.plot(d.year, d.bino_flag_share, marker="o", color="#1b9e77", label="Binoculars")
        t = match[(match.scope == "band") & (match.overall_share_flagged == q)].iloc[0]
        a.set(title=f"Cut-offs flagging {int(q * 100)}% of all files\n(Droid >= {t.droid_threshold:.3f}, Binoculars <= {t.bino_threshold:.3f})",
              xlabel="year")
        a.set_xticks(YEARS)
        a.spines[["top", "right"]].set_visible(False)
    ax[0].set_ylabel("share of that year's files flagged")
    ax[0].legend()
    fig.tight_layout()
    fig.savefig(FIGS / "link_matched_thresholds_by_year.png", dpi=150)
    plt.close(fig)
    print(pd.DataFrame(rows_file).round(3).to_string())
    print(pd.DataFrame(rows_repo).round(3).to_string())
    print(pd.DataFrame(prof).round(3).to_string())


def python_only_extras():
    """2022-anchored thresholds and history summaries restricted to the Python analysis set."""
    rng = np.random.default_rng(448)

    def ci(g, col):
        groups = [x[col].to_numpy() for _, x in g.groupby("repo")]
        if len(groups) < 2:
            return np.nan, np.nan
        m = [np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]).mean() for _ in range(400)]
        return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))

    rows = []
    for scope, g in scopes().items():
        base = g[g.year == 2022]
        for alpha in (0.0, 0.05, 0.10):
            td = base.droid_p_ai.max() if alpha == 0 else base.droid_p_ai.quantile(1 - alpha)
            tb = base.bino_score.min() if alpha == 0 else base.bino_score.quantile(alpha)
            for y in YEARS:
                gy = g[g.year == y]
                d = gy.assign(v=(gy.droid_p_ai > td).astype(float), w=(gy.bino_score < tb).astype(float))
                dl, dh = ci(d, "v")
                bl, bh = ci(d, "w")
                rows.append({"scope": scope, "alpha_2022_allowed": alpha, "year": y, "files": len(gy), "repos": gy.repo.nunique(),
                             "droid_threshold": td, "droid_flag_share": d.v.mean(), "droid_ci_lo": dl, "droid_ci_hi": dh,
                             "bino_threshold": tb, "bino_flag_share": d.w.mean(), "bino_ci_lo": bl, "bino_ci_hi": bh,
                             "both": ((gy.droid_p_ai > td) & (gy.bino_score < tb)).mean()})
    pd.DataFrame(rows).to_csv(OUT / "calibration_2022_anchored_python_scopes.csv", index=False)

    h = pd.read_csv(OUT / "history_file_level.csv")
    band = scopes()["band"][["year", "repo", "path"]]
    hb = h.merge(band, on=["year", "repo", "path"])
    rows = []
    for c in ["commits", "authors", "lines_added_life", "churn_ratio", "deleted_share_of_added", "age_days", "blame_authors",
              "blame_top_author_share", "blame_median_line_age_share_of_history", "blame_share_lines_last_14d"]:
        for y, g in hb.groupby("year"):
            x = g[c].dropna()
            rows.append({"year": y, "metric": c, "files": len(x), "repos": g.repo.nunique(), "mean": x.mean(), "median": x.median(),
                         "std": x.std(ddof=1)})
    pd.DataFrame(rows).to_csv(OUT / "history_python_band_year_summary.csv", index=False)


if __name__ == "__main__":
    main()
    python_only_extras()
