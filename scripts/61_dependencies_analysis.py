"""Round 4, task 1: compare the dependency counts of script 60 across cohorts and against the explicit AI traces.

Reads results/feedback4/repo_dependencies.csv. Writes in results/feedback4/:
  repo_dependencies_with_size.csv  the per-repo table plus lines of code (SonarQube ncloc) and per-KLOC rates
  year_summary.csv                 n, median, IQR, mean and SD per year for each metric (2022 and 2026: one-cohort notes)
  cohort_tests.csv                 2023 vs 2024 vs 2025: Kruskal-Wallis, epsilon^2, 2025 vs the earlier two (Mann-Whitney,
                                   Cliff's delta), Spearman with year, Holm over the ten metrics
  ai_trace_tests.csv               repositories with and without an explicit AI trace (within 2025, and 2023-2025 pooled)
  figs/dependencies_by_year.png

Rules (fixed before looking at the results):
  - Metrics: declared libraries (Python + JavaScript), distinct third-party libraries imported, declared and imported per
    KLOC, and the unused count and share in three tiers (see script 60).
  - Repositories with no Python/JavaScript manifest or no Python/JavaScript source (Unity/C#, Dart, PHP, Java stacks) are
    left out of every metric: their imports are not read, so "0 imported" would be a measurement gap, not a result.
  - An unused share needs at least MIN_CHECKED = 10 checked libraries (in the tier's own denominator), so that one library is not 20-50% of a share.
  - Rank-based tests, as in the cohort comparison of Deliverable 1/2; Holm correction over the six metrics.
"""
import sys
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker  # noqa: F401
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS  # noqa: E402

OUT = RESULTS / "feedback4"
MIN_CHECKED = 10
METRICS = {
    "declared_pyjs": "Libraries declared (Python + JavaScript)",
    "imported_total": "Libraries imported (third-party)",
    "declared_per_kloc": "Declared per KLOC",
    "imported_per_kloc": "Imported per KLOC",
    "unused_total": "Declared but never imported",
    "unused_share": "Share of declared never imported",
    "unused_direct": "Never imported, without transitive libraries",
    "unused_direct_share": "Share never imported, without transitive",
    "unused_unref": "Never imported or mentioned (strictest)",
    "unused_unref_share": "Share never imported or mentioned (strictest)",
}


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (len(p) - rank) * p[i])
        adj[i] = min(1.0, run)
    return adj


def cliffs_delta(a, b):
    a, b = np.asarray(a), np.asarray(b)
    gt = (a[:, None] > b[None, :]).sum()
    lt = (a[:, None] < b[None, :]).sum()
    return (gt - lt) / (len(a) * len(b))


def load():
    d = pd.read_csv(OUT / "repo_dependencies.csv")
    res = pd.read_csv(RESULTS / "results.csv")[["cohort_year", "repo", "sq_ncloc"]]
    extra = [pd.read_csv(RESULTS / f"sonar_{y}.csv")[["cohort_year", "repo", "sq_ncloc"]] for y in (2022, 2026)]
    size = pd.concat([res] + extra).drop_duplicates(["cohort_year", "repo"])
    d = d.merge(size, on=["cohort_year", "repo"], how="left")
    # declared and imported are only comparable for the two ecosystems where imports are read (Python, JavaScript/TypeScript);
    # Unity/C#, Dart, PHP and Java repositories have no such import count, so they are left out of every metric here
    d["declared_pyjs"] = d.py_declared + d.js_declared
    d["declared_per_kloc"] = d.declared_pyjs / (d.sq_ncloc / 1000)
    d["imported_per_kloc"] = d.imported_total / (d.sq_ncloc / 1000)
    d["has_manifest"] = (d.declared_pyjs > 0) & ((d.py_files + d.js_files) > 0)
    d.loc[~d.has_manifest, list(METRICS)] = np.nan
    d.loc[d.checked_total < MIN_CHECKED, "unused_share"] = np.nan
    d.loc[d.checked_direct < MIN_CHECKED, ["unused_direct_share", "unused_unref_share"]] = np.nan
    d.loc[~d.has_manifest, "unused_total"] = np.nan
    return d


def summarise(d):
    rows = []
    for y, g in d.groupby("cohort_year"):
        for m, label in METRICS.items():
            v = g[m].dropna()
            rows.append(dict(cohort_year=y, metric=m, label=label, n_repos=len(g), n_used=len(v),
                             median=v.median(), q1=v.quantile(.25), q3=v.quantile(.75), mean=v.mean(), sd=v.std(),
                             min=v.min(), max=v.max()))
    return pd.DataFrame(rows)


def cohort_tests(d):
    c = d[d.cohort_year.isin([2023, 2024, 2025])]
    rows = []
    for m, label in METRICS.items():
        groups = {y: c.loc[c.cohort_year == y, m].dropna().values for y in (2023, 2024, 2025)}
        allv = np.concatenate(list(groups.values()))
        yrs = np.concatenate([[y] * len(v) for y, v in groups.items()])
        H, p = stats.kruskal(*groups.values())
        k, n = 3, len(allv)
        eps = (H - k + 1) / (n - k)
        rho, rho_p = stats.spearmanr(yrs, allv)
        early = np.concatenate([groups[2023], groups[2024]])
        u, mw_p = stats.mannwhitneyu(groups[2025], early, alternative="two-sided")
        rows.append(dict(metric=m, label=label, n2023=len(groups[2023]), n2024=len(groups[2024]), n2025=len(groups[2025]),
                         median2023=np.median(groups[2023]), median2024=np.median(groups[2024]),
                         median2025=np.median(groups[2025]), H=H, p_kw=p, epsilon_sq=eps,
                         spearman_year=rho, p_spearman=rho_p,
                         delta_2025_vs_earlier=cliffs_delta(groups[2025], early), p_mw_2025_vs_earlier=mw_p))
    t = pd.DataFrame(rows)
    t["holm_kw"] = holm(t.p_kw)
    t["holm_spearman"] = holm(t.p_spearman)
    t["holm_mw_2025"] = holm(t.p_mw_2025_vs_earlier)
    return t


def ai_tests(d):
    ai = pd.read_csv(RESULTS / "ai_signals.csv")[["cohort_year", "repo", "ai_traced_commits", "ai_traced_pct", "ai_any_signal"]]
    x = d.merge(ai, on=["cohort_year", "repo"], how="inner")
    rows = []
    for scope, g in {"2025 only": x[x.cohort_year == 2025], "2023-2025 pooled": x}.items():
        for m, label in METRICS.items():
            a = g.loc[g.ai_any_signal.astype(bool), m].dropna().values
            b = g.loc[~g.ai_any_signal.astype(bool), m].dropna().values
            if len(a) < 3 or len(b) < 3:
                continue
            u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
            both = g[[m, "ai_traced_pct"]].dropna()
            rho, rp = stats.spearmanr(both.ai_traced_pct, both[m])
            rows.append(dict(scope=scope, metric=m, label=label, n_with_trace=len(a), n_without=len(b),
                             median_with=np.median(a), median_without=np.median(b), delta_with_vs_without=cliffs_delta(a, b),
                             p_mw=p, spearman_trace_pct=rho, p_spearman=rp))
    t = pd.DataFrame(rows)
    t["holm_mw"] = t.groupby("scope").p_mw.transform(lambda s: holm(s.values))
    return t


def figure(d):
    c = d[d.cohort_year.isin([2022, 2023, 2024, 2025, 2026])]
    years = [2022, 2023, 2024, 2025, 2026]
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.8))
    rng = np.random.default_rng(448)
    panels = [("declared_pyjs", "Libraries declared per repository", True),
              ("imported_total", "Third-party libraries imported", True),
              ("unused_share", f"Share of declared never imported\n(>= {MIN_CHECKED} checked)", False),
              ("unused_unref_share", "Share never imported or mentioned,\nwithout transitive libraries (strictest)", False)]
    for ax, (m, title, log) in zip(axes, panels):
        data = [c.loc[c.cohort_year == y, m].dropna().values for y in years]
        main = [i for i, y in enumerate(years) if y in (2023, 2024, 2025)]
        ax.boxplot([data[i] for i in main], positions=[i + 1 for i in main], widths=0.55, showfliers=False,
                   medianprops=dict(color="#D9701A", lw=2))
        for i, v in enumerate(data):
            ax.scatter(i + 1 + rng.uniform(-.18, .18, len(v)), v, s=14, alpha=.7,
                       color="#1F5AA6" if i in main else "#888888", zorder=3)
        ax.set_xticks(range(1, 6))
        ax.set_xticklabels([f"{y}\n(n={len(d_)})" for y, d_ in zip(years, data)], fontsize=8)
        if log:
            ax.set_yscale("log")
            ax.set_yticks([5, 10, 20, 50, 100, 200, 500, 1000])
            ax.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
            ax.set_ylim(4, 1300)
        ax.set_title(title, fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)
    fig.text(0.5, -0.02, "Blue: 2023-2025 cohorts (boxes). Grey: 2022 and 2026, one cohort each, shown for context only.",
             ha="center", fontsize=8)
    fig.tight_layout()
    (OUT / "figs").mkdir(exist_ok=True)
    fig.savefig(OUT / "figs" / "dependencies_by_year.png", dpi=200, bbox_inches="tight")


def main():
    d = load()
    d.to_csv(OUT / "repo_dependencies_with_size.csv", index=False)
    s = summarise(d)
    s.to_csv(OUT / "year_summary.csv", index=False)
    t = cohort_tests(d)
    t.to_csv(OUT / "cohort_tests.csv", index=False)
    a = ai_tests(d)
    a.to_csv(OUT / "ai_trace_tests.csv", index=False)
    figure(d)
    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(s[s.metric.isin(["declared_pyjs", "imported_total", "unused_share", "unused_direct_share", "unused_unref_share"])]
          .round(2).to_string(index=False))
    print(t.round(3).to_string(index=False))
    print(a.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
