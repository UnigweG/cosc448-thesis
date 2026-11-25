"""Round 3, Part B steps 6-7: DroidDetect P(AI) against structure counts, and repo (task) vs year.

Reads results/feedback3/partB/structure_counts.csv (scripts/38_structure_counts.py). No scoring.

Step 6 (structure):
  - Spearman of P(AI) with each count and each count per 100 SLOC, all files and per year.
  - Binned plots: mean P(AI) (95% CI) per count bin, pooled and per year.
  - Regressions of logit P(AI) on all counts + year fixed effects, standard errors clustered by repo. Two specs:
    raw counts (log1p, with log SLOC) and densities per 100 SLOC (with log SLOC), plus the raw spec on P(AI) itself.
    Predictors are standardised (z) so coefficients are comparable; VIFs are reported.
Step 7 (task = repo):
  - P(AI) per repo within year (table + plot).
  - Variance split between year, repo-within-year and files (nested sums of squares), and a mixed model with year
    fixed and repo random (ICC). Repeated for 2023-2025 only, since 2022 and 2026 each have one repo.

    .venv/bin/python scripts/39_structure_task_analysis.py
"""
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402
from scipy import stats as st  # noqa: E402
from statsmodels.stats.outliers_influence import variance_inflation_factor  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS  # noqa: E402

OUT = RESULTS / "feedback3" / "partB"
FIGS = OUT / "figs"
COUNTS = ["sloc", "code_lines", "classes", "functions", "methods", "defs_total", "comment_lines", "docstring_lines", "inline_comments"]
DENS = ["classes_per100sloc", "functions_per100sloc", "methods_per100sloc", "defs_total_per100sloc",
        "comment_lines_per100sloc", "docstring_lines_per100sloc"]
YEARS = [2022, 2023, 2024, 2025, 2026]
# Okabe-Ito, one colour per year, fixed order
YCOL = {2022: "#E69F00", 2023: "#56B4E9", 2024: "#009E73", 2025: "#0072B2", 2026: "#D55E00"}
COUNT_BINS = [-0.5, 0.5, 1.5, 2.5, 4.5, 9.5, 19.5, np.inf]
COUNT_LABELS = ["0", "1", "2", "3-4", "5-9", "10-19", "20+"]


def load():
    d = pd.read_csv(OUT / "structure_counts.csv")
    d["repo_key"] = d.year.astype(str) + "/" + d.repo
    p = d.droid_p_ai.clip(1e-6, 1 - 1e-6)
    d["logit_p"] = np.log(p / (1 - p))
    return d


# ---------------------------------------------------------------- step 6 ------------------------------------------------
def correlations(d):
    rows = []
    for var in COUNTS + DENS:
        for scope, g in [("all", d)] + [(str(y), d[d.year == y]) for y in YEARS]:
            x = g[list(dict.fromkeys([var, "droid_p_ai", "sloc"]))].dropna()
            rho, pv = st.spearmanr(x[var], x.droid_p_ai) if x[var].nunique() > 1 else (np.nan, np.nan)
            # partial Spearman given SLOC: Pearson of the residuals of the ranks
            r = x.rank()
            if var not in ("sloc",) and x[var].nunique() > 1:
                def res(a):
                    b = np.polyfit(r.sloc, r[a], 1)
                    return r[a] - np.polyval(b, r.sloc)
                prho = np.corrcoef(res(var), res("droid_p_ai"))[0, 1]
            else:
                prho = np.nan
            rows.append({"variable": var, "scope": scope, "files": len(x), "spearman_rho": rho, "p_value": pv,
                         "partial_spearman_given_sloc": prho})
    c = pd.DataFrame(rows)
    c.to_csv(OUT / "spearman_pai_vs_counts.csv", index=False)
    return c


def binned(d):
    rows = []
    for var in COUNTS + DENS:
        x = d[[var, "droid_p_ai", "year"]].dropna()
        if var in ("sloc", "code_lines") or var in DENS:
            x["bin"] = pd.qcut(x[var].rank(method="first"), 5, labels=False)
            edges = x.groupby("bin")[var].agg(["min", "max"])
            lab = {b: f"{edges.loc[b, 'min']:.3g}-{edges.loc[b, 'max']:.3g}" for b in edges.index}
            x["bin_label"] = x.bin.map(lab)
        else:
            x["bin"] = pd.cut(x[var], COUNT_BINS, labels=False)
            x["bin_label"] = x.bin.map(dict(enumerate(COUNT_LABELS)))
        for scope, g in [("all", x)] + [(str(y), x[x.year == y]) for y in YEARS]:
            for (b, bl), h in g.groupby(["bin", "bin_label"]):
                m, s, n = h.droid_p_ai.mean(), h.droid_p_ai.std(), len(h)
                rows.append({"variable": var, "scope": scope, "bin": int(b), "bin_label": bl, "files": n, "mean_p_ai": m,
                             "median_p_ai": h.droid_p_ai.median(),
                             "ci95_low": m - 1.96 * s / np.sqrt(n) if n > 1 else np.nan,
                             "ci95_high": m + 1.96 * s / np.sqrt(n) if n > 1 else np.nan})
    b = pd.DataFrame(rows)
    b.to_csv(OUT / "binned_pai_by_counts.csv", index=False)
    return b


def plot_binned(b, vars_, fname, title):
    n = len(vars_)
    cols = 3
    fig, axes = plt.subplots(int(np.ceil(n / cols)), cols, figsize=(5 * cols, 3.8 * np.ceil(n / cols)), squeeze=False)
    for ax, var in zip(axes.flat, vars_):
        g = b[b.variable == var]
        a = g[g.scope == "all"].sort_values("bin")
        xs = a.bin.values
        for y in YEARS:
            h = g[g.scope == str(y)].sort_values("bin")
            if len(h):
                ax.plot(h.bin, h.mean_p_ai, "-o", color=YCOL[y], lw=1, ms=3, alpha=0.6, label=f"{y}")
        ax.errorbar(xs, a.mean_p_ai, yerr=[a.mean_p_ai - a.ci95_low, a.ci95_high - a.mean_p_ai], fmt="-o", color="black",
                    lw=2, ms=6, capsize=3, label="all years")
        for xx, yy, nn in zip(xs, a.mean_p_ai, a.files):
            ax.annotate(f"n={nn}", (xx, yy), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=7, color="#444")
        ax.set_xticks(xs)
        ax.set_xticklabels(a.bin_label, fontsize=7, rotation=20)
        ax.set_title(var, fontsize=10)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("mean DroidDetect P(AI)")
        ax.grid(axis="y", color="#ddd", lw=0.5)
        ax.spines[["top", "right"]].set_visible(False)
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    axes.flat[0].legend(fontsize=7, frameon=False, loc="lower left")
    fig.suptitle(title, fontsize=12)
    fig.tight_layout()
    fig.savefig(FIGS / fname, dpi=150)
    plt.close(fig)


def regressions(d):
    x = d[d.parse_ok == 1].copy()
    specs = {
        "raw_counts_logit": ("logit_p", ["log_sloc", "log1p_classes", "log1p_functions", "log1p_methods",
                                         "log1p_comment_lines", "log1p_docstring_lines"]),
        "raw_counts_p": ("droid_p_ai", ["log_sloc", "log1p_classes", "log1p_functions", "log1p_methods",
                                        "log1p_comment_lines", "log1p_docstring_lines"]),
        "per100sloc_logit": ("logit_p", ["log_sloc", "classes_per100sloc", "functions_per100sloc", "methods_per100sloc",
                                         "comment_lines_per100sloc", "docstring_lines_per100sloc"]),
    }
    x["log_sloc"] = np.log(x.sloc)
    for c in ["classes", "functions", "methods", "comment_lines", "docstring_lines"]:
        x[f"log1p_{c}"] = np.log1p(x[c])
    rows, vifs, fits = [], [], []
    for name, (yv, xs) in specs.items():
        g = x if name != "per100sloc_logit" else x[x.sloc >= 10]  # densities blow up on 1-9 line files
        z = g[xs].apply(lambda s: (s - s.mean()) / s.std())
        z[yv], z["year"], z["repo_key"] = g[yv], g.year, g.repo_key
        groups = pd.factorize(z.repo_key)[0]
        f = yv + " ~ " + " + ".join(xs) + " + C(year)"
        m = smf.ols(f, data=z).fit(cov_type="cluster", cov_kwds={"groups": groups})
        m0 = smf.ols(yv + " ~ C(year)", data=z).fit()
        ms = smf.ols(yv + " ~ log_sloc + C(year)", data=z).fit()
        for term in m.params.index:
            rows.append({"model": name, "outcome": yv, "term": term, "coef": m.params[term], "se_cluster_repo": m.bse[term],
                         "p_value": m.pvalues[term], "ci95_low": m.conf_int().loc[term, 0], "ci95_high": m.conf_int().loc[term, 1]})
        fits.append({"model": name, "outcome": yv, "files": int(m.nobs), "repos": z.repo_key.nunique(), "r2": m.rsquared,
                     "r2_year_only": m0.rsquared, "r2_year_plus_log_sloc": ms.rsquared,
                     "r2_gain_counts_over_year_sloc": m.rsquared - ms.rsquared,
                     "predictors_standardised": "yes", "note": "sloc >= 10" if name == "per100sloc_logit" else "all parsed files"})
        A = np.column_stack([np.ones(len(z)), z[xs].values])
        for i, c in enumerate(xs, start=1):
            vifs.append({"model": name, "predictor": c, "vif": variance_inflation_factor(A, i)})
    pd.DataFrame(rows).to_csv(OUT / "regression_coefficients.csv", index=False)
    pd.DataFrame(fits).to_csv(OUT / "regression_fit.csv", index=False)
    pd.DataFrame(vifs).to_csv(OUT / "regression_vif.csv", index=False)
    return pd.DataFrame(rows), pd.DataFrame(fits), pd.DataFrame(vifs)


# ---------------------------------------------------------------- step 7 ------------------------------------------------
def repo_table(d):
    r = d.groupby(["year", "repo"]).agg(files=("path", "size"), sloc_median=("sloc", "median"), mean_p_ai=("droid_p_ai", "mean"),
                                         median_p_ai=("droid_p_ai", "median"), sd_p_ai=("droid_p_ai", "std"),
                                         share_ge_0_5=("droid_p_ai", lambda s: (s >= 0.5).mean()),
                                         mean_logit_p=("logit_p", "mean")).reset_index()
    ym = d.groupby("year").droid_p_ai.mean().rename("year_mean_p_ai")
    r = r.merge(ym, on="year")
    r["diff_from_year_mean"] = r.mean_p_ai - r.year_mean_p_ai
    r = r.sort_values(["year", "mean_p_ai"])
    r.to_csv(OUT / "repo_pai_by_year.csv", index=False)
    s = r.groupby("year").agg(repos=("repo", "size"), files=("files", "sum"), min_repo_mean=("mean_p_ai", "min"),
                              max_repo_mean=("mean_p_ai", "max"), sd_of_repo_means=("mean_p_ai", "std"))
    s["range_of_repo_means"] = s.max_repo_mean - s.min_repo_mean
    s.to_csv(OUT / "repo_spread_by_year.csv")
    return r, s


def plot_repos(d, r):
    fig, ax = plt.subplots(figsize=(15, 5.5))
    pos, ticks, labels = 0, [], []
    rng = np.random.default_rng(0)
    for y in YEARS:
        rr = r[r.year == y]
        start = pos
        for t in rr.itertuples():
            v = d[(d.year == y) & (d.repo == t.repo)].droid_p_ai.values
            ax.scatter(pos + rng.uniform(-0.25, 0.25, len(v)), v, s=4, color=YCOL[y], alpha=0.35, lw=0)
            ax.plot([pos - 0.35, pos + 0.35], [t.mean_p_ai] * 2, color="black", lw=2)
            ticks.append(pos)
            labels.append(f"{t.repo.replace('year-long-project-', '').replace('capstone-project-', '')[:28]} (n={t.files})")
            pos += 1
        ax.text((start + pos - 1) / 2, 1.07, f"{y} ({len(rr)} repo{'s' if len(rr) > 1 else ''})", ha="center", fontsize=9,
                color=YCOL[y], fontweight="bold")
        pos += 1.2
    ax.set_xticks(ticks)
    ax.set_xticklabels(labels, rotation=90, fontsize=6)
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("DroidDetect P(AI) per file (bar = repo mean)")
    ax.set_title("P(AI) per repo within year, all 3,901 Python files", fontsize=11)
    ax.grid(axis="y", color="#ddd", lw=0.5)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGS / "repo_pai_by_year.png", dpi=150)
    plt.close(fig)


def nested_ss(g, yv):
    grand = g[yv].mean()
    ss_tot = ((g[yv] - grand) ** 2).sum()
    ym = g.groupby("year")[yv].transform("mean")
    rm = g.groupby("repo_key")[yv].transform("mean")
    ss_year = ((ym - grand) ** 2).sum()
    ss_repo = ((rm - ym) ** 2).sum()
    ss_within = ((g[yv] - rm) ** 2).sum()
    return ss_tot, ss_year, ss_repo, ss_within


def variance_split(d):
    rows = []
    for scope, g in [("all years", d), ("2023-2025 (multi-repo years)", d[d.year.between(2023, 2025)])]:
        for yv in ("droid_p_ai", "logit_p"):
            tot, sy, sr, sw = nested_ss(g, yv)
            row = {"scope": scope, "outcome": yv, "files": len(g), "repos": g.repo_key.nunique(), "years": g.year.nunique(),
                   "ss_share_year": sy / tot, "ss_share_repo_within_year": sr / tot, "ss_share_within_repo": sw / tot,
                   "check_sum": (sy + sr + sw) / tot}
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = smf.mixedlm(f"{yv} ~ C(year)", g, groups=g.repo_key).fit(reml=True)
                ve = m.scale
                vr = float(m.cov_re.iloc[0, 0])
                vy = np.var(m.fe_params.iloc[0] + np.r_[0, m.fe_params.iloc[1:]][pd.factorize(g.year, sort=True)[0]])
                row.update(mixed_var_repo=vr, mixed_var_resid=ve, mixed_icc_repo=vr / (vr + ve),
                           mixed_var_year_fixed=vy, mixed_share_year=vy / (vy + vr + ve), mixed_share_repo=vr / (vy + vr + ve),
                           mixed_share_resid=ve / (vy + vr + ve))
                # both as variance components (year random too); rough with 3-5 years
                g2 = g.assign(one=1)
                m2 = smf.mixedlm(f"{yv} ~ 1", g2, groups=g2.one, re_formula="0",
                                 vc_formula={"year": "0 + C(year)", "repo": "0 + C(repo_key)"}).fit(reml=True)
                vc = dict(zip(m2.model.exog_vc.names, m2.vcomp))
                tv = vc["year"] + vc["repo"] + m2.scale
                row.update(vc_var_year=vc["year"], vc_var_repo=vc["repo"], vc_var_resid=m2.scale,
                           vc_share_year=vc["year"] / tv, vc_share_repo=vc["repo"] / tv, vc_share_resid=m2.scale / tv)
            rows.append(row)
    v = pd.DataFrame(rows)
    v.to_csv(OUT / "variance_repo_vs_year.csv", index=False)
    return v


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    d = load()
    print("files:", len(d), d.groupby("year").size().to_dict())
    c = correlations(d)
    b = binned(d)
    plot_binned(b, ["sloc", "code_lines", "classes", "functions", "methods", "defs_total", "comment_lines", "docstring_lines",
                    "inline_comments"], "binned_pai_counts.png",
                "Mean DroidDetect P(AI) by count bin (black: all files with 95% CI; colours: years)")
    plot_binned(b, DENS, "binned_pai_per100sloc.png",
                "Mean DroidDetect P(AI) by quintile of count per 100 SLOC (black: all files with 95% CI; colours: years)")
    coef, fit, vif = regressions(d)
    r, s = repo_table(d)
    plot_repos(d, r)
    v = variance_split(d)

    pd.set_option("display.width", 250)
    w = c.pivot(index="variable", columns="scope", values="spearman_rho")[["all"] + [str(y) for y in YEARS]]
    w["partial_all_given_sloc"] = c[c.scope == "all"].set_index("variable").partial_spearman_given_sloc
    print(w.round(3).to_string())
    print(fit.round(3).to_string())
    print(coef[~coef.term.str.startswith("C(")].round(3).to_string())
    print(vif.round(2).to_string())
    print(s.round(3).to_string())
    print(v.round(3).T.to_string())


if __name__ == "__main__":
    main()
