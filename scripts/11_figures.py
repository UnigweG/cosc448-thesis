"""Draw the report's figures from the CSVs written by 01b, 09 and 10.

Outputs (figures/, PNG at 220 dpi):
  fig1_characteristics.png  repository characteristics by year (median and IQR)
  fig2_languages.png        share of repositories using each language, by year
  fig3_frameworks.png       frameworks and tooling (all repositories)
  fig4_effect_sizes.png     Cliff's delta 2025 vs 2023 for every metric, with 95% CI
  fig5_issue_breakdown.png  issue sub-categories per KLOC and severity mix, by year
  fig6_rate_ratios.png      size-adjusted issue rates relative to 2023 (negative binomial)
  fig7_review_merge.png     time to first review and time to merge, by year
  fig8_ai_validation.png    AUROC of each AI detector on the three validation checks
  fig9_ai_share.png         estimated AI share by year (unvalidated) and flagged share of Python units
  fig10_preai.png           code metrics of the pre-2022 public repositories next to the three cohorts
  fig11_ai_bias.png         share of units flagged by the candidate detector: public human code vs student cohorts
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import RESULTS, ROOT, load_process

FIG = ROOT / "figures"
YEARS = [2023, 2024, 2025]
# validated categorical slots 1-3 (dataviz reference palette, light mode)
YC = {2023: "#2a78d6", 2024: "#eb6834", 2025: "#1baf7a"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
SEQ = ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]  # one-hue ordinal ramp

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": INK2,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "legend.frameon": False, "figure.dpi": 110, "savefig.dpi": 220,
    "savefig.bbox": "tight", "savefig.facecolor": "white",
})


def year_legend(fig, years=YEARS, ns=None, y=1.02):
    handles = [plt.Rectangle((0, 0), 1, 1, color=YC[yr]) for yr in years]
    labels = [f"{yr}" + (f" (n={ns[yr]})" if ns else "") for yr in years]
    fig.legend(handles, labels, loc="upper center", ncol=len(years), bbox_to_anchor=(0.5, y))


def iqr_panel(ax, groups, title, log=False, fmt="{:,.0f}"):
    """Median bar with IQR whisker per year, dots for repositories."""
    rng = np.random.default_rng(0)
    for i, yr in enumerate(YEARS):
        v = np.asarray(groups.get(yr, []), float)
        v = v[~np.isnan(v)]
        if not len(v):
            continue
        med, q1, q3 = np.median(v), np.quantile(v, .25), np.quantile(v, .75)
        ax.bar(i, med, width=0.62, color=YC[yr], alpha=0.9, zorder=2)
        ax.errorbar(i, med, yerr=[[med - q1], [q3 - med]], color=INK, capsize=3, lw=1, zorder=3)
        ax.scatter(i + rng.uniform(-0.2, 0.2, len(v)), v, s=6, color=INK, alpha=0.35, zorder=4, lw=0)
        ax.annotate(fmt.format(med), (i, max(q3, med)), xytext=(0, 3), textcoords="offset points",
                    ha="center", fontsize=7.5, color=INK)
    ax.set_xticks(range(3), [str(y) for y in YEARS])
    ax.set_title(title, loc="left")
    ax.grid(axis="x", visible=False)
    if log:
        from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter
        ax.set_yscale("log")
        ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}" if v >= 1 else f"{v:g}"))
        ax.yaxis.set_minor_formatter(NullFormatter())


def load():
    res = pd.read_csv(RESULTS / "results.csv").sort_values("snapshot_date").groupby(["org", "repo"]).tail(1)
    partial = pd.read_csv(ROOT / "config" / "partial_analysis.csv")
    res["partial"] = [(o, r) in set(zip(partial.org, partial.repo)) for o, r in zip(res.org, res.repo)]
    proc = load_process()
    return res, proc


def by_year(df, col):
    return {y: df.loc[df.cohort_year == y, col].to_numpy(float) for y in YEARS}


def fig_characteristics(res, proc):
    full = res[~res.partial]
    py = res[res.py_sloc >= 500]
    panels = [
        (by_year(full, "sq_lines"), "All lines (physical)", True, "{:,.0f}"),
        (by_year(full, "sq_ncloc"), "Lines of code (ncloc)", True, "{:,.0f}"),
        (by_year(py, "py_sloc"), "Python SLOC (Radon)", True, "{:,.0f}"),
        (by_year(full, "sq_files"), "Files analysed", True, "{:,.0f}"),
        (by_year(proc, "contributors"), "Contributors", False, "{:.0f}"),
        (by_year(proc, "team_commits"), "Team commits", False, "{:,.0f}"),
        (by_year(proc, "prs"), "Pull requests", False, "{:,.0f}"),
        (by_year(proc, "issues"), "GitHub issues", False, "{:,.0f}"),
    ]
    fig, axes = plt.subplots(2, 4, figsize=(7.2, 4.4))
    for ax, (g, t, log, fmt) in zip(axes.flat, panels):
        iqr_panel(ax, g, t, log, fmt)
    fig.tight_layout(h_pad=1.6)
    year_legend(fig, y=1.04)
    fig.savefig(FIG / "fig1_characteristics.png")
    plt.close(fig)


def fig_languages():
    l = pd.read_csv(RESULTS / "tech_stack_languages.csv")
    n = l.groupby("cohort_year").repo.nunique()
    used = l[l.share >= 0.05].groupby(["language", "cohort_year"]).repo.nunique().unstack().reindex(columns=YEARS).fillna(0)
    pct = 100 * used / n
    keep = pct.max(axis=1).sort_values(ascending=False)
    keep = keep[keep >= 9].index
    pct = pct.loc[keep].sort_values(2025, ascending=True)
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    h = 0.26
    y = np.arange(len(pct))
    for i, yr in enumerate(YEARS):
        ax.barh(y + (i - 1) * h, pct[yr], height=h - 0.03, color=YC[yr], label=f"{yr} (n={n[yr]})")
        for yy, v in zip(y + (i - 1) * h, pct[yr]):
            if v > 0:
                ax.text(v + 1, yy, f"{v:.0f}%", va="center", fontsize=6.5, color=INK2)
    ax.set_yticks(y, pct.index)
    ax.set_xlabel("% of repositories where the language is at least 5% of the code (GitHub bytes)")
    ax.set_xlim(0, 110)
    ax.grid(axis="y", visible=False)
    h_, l_ = ax.get_legend_handles_labels()
    ax.legend(h_[::-1], l_[::-1], loc="lower right")
    fig.savefig(FIG / "fig2_languages.png")
    plt.close(fig)


def fig_frameworks():
    t = pd.read_csv(RESULTS / "tech_stack.csv")
    n = t.groupby("cohort_year").repo.nunique()
    inv = pd.read_csv(RESULTS / "repo_inventory.csv")
    n_pub = inv.groupby("cohort_year").size()          # manifests are read from the local clones, so all repositories count
    yrs = list(YEARS)
    c = t.groupby(["technology", "layer", "cohort_year"]).repo.nunique().unstack().reindex(columns=YEARS).fillna(0)
    pct = 100 * c[yrs] / n_pub[yrs]
    pct = pct[(c[yrs] >= 3).any(axis=1)]
    order = ["Frontend", "Desktop", "Styling", "Build", "Backend", "Data", "Data science", "ML",
             "AI / LLM", "Testing", "DevOps", "Language"]
    pct = pct.reset_index()
    pct["lo"] = pct.layer.map({k: i for i, k in enumerate(order)})
    pct = pct.sort_values(["lo", yrs[-1]], ascending=[False, True])
    fig, ax = plt.subplots(figsize=(7.0, 0.3 * len(pct) + 0.9))
    y = np.arange(len(pct))
    h = 0.27
    for i, yr in enumerate(yrs):
        ax.barh(y + (1 - i) * h, pct[yr], height=h - 0.03, color=YC[yr],
                label=f"{yr} (n={n_pub[yr]})")
    ax.set_yticks(y, [f"{r.technology}  ·  {r.layer}" for r in pct.itertuples()], fontsize=7.5)
    ax.set_xlabel("% of repositories with the technology in a dependency manifest")
    ax.set_xlim(0, 100)
    ax.grid(axis="y", visible=False)
    h_, l_ = ax.get_legend_handles_labels()
    ax.legend(h_[::-1], l_[::-1], loc="lower right")
    fig.savefig(FIG / "fig3_frameworks.png")
    plt.close(fig)


def fig_effects():
    t = pd.read_csv(RESULTS / "cohort_tests.csv")
    t = t.iloc[::-1].reset_index(drop=True)
    cats = list(dict.fromkeys(t.category[::-1]))
    t["c"] = t.category.map({c: i for i, c in enumerate(cats)})
    t = t.sort_values(["c", "delta_2025_vs_2023"], ascending=[False, True]).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(4.4, 0.2 * len(t) + 1.2))
    y = np.arange(len(t))
    stands = t.verdict == "stands out"
    ax.axvspan(-1, -0.474, color="#f0efec", zorder=0)
    ax.axvspan(0.474, 1, color="#f0efec", zorder=0)
    ax.axvline(0, color=INK2, lw=0.8)
    ax.hlines(y, t.delta_ci_lo, t.delta_ci_hi, color=np.where(stands, INK, "#a3a29c"), lw=1.2)
    ax.scatter(t.delta_2025_vs_2023, y, s=np.where(stands, 26, 14),
               color=np.where(stands, YC[2025], "white"), edgecolor=np.where(stands, INK, INK2),
               lw=0.8, zorder=3)
    ax.set_yticks(y, [f"{l}" for l in t.label], fontsize=8)
    prev = None
    for yy, cat in zip(y, t.category):
        if cat != prev:
            ax.axhline(yy - 0.5, color=GRID, lw=0.8)
            prev = cat
    ax.set_xlim(-1.05, 1.05)
    ax.set_xlabel("Cliff's delta, 2025 vs 2023\n(negative = lower in 2025, positive = higher; shaded = large)")
    ax.grid(axis="y", visible=False)
    from matplotlib.lines import Line2D
    ax.legend([Line2D([], [], marker="o", ls="", mfc=YC[2025], mec=INK, ms=6),
               Line2D([], [], marker="o", ls="", mfc="white", mec=INK2, ms=4.5)],
              ["stands out", "other metrics"],
              loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=8)
    # category labels on the right
    for cat in cats:
        rows = y[t.category == cat]
        ax.text(1.04, rows.mean(), cat.replace(" / ", "/\n").replace("Repository evolution", "Repository\nevolution").replace("Review process", "Review\nprocess"),
                transform=ax.get_yaxis_transform(), fontsize=8,
                color=INK2, va="center")
    fig.savefig(FIG / "fig4_effect_sizes.png")
    plt.close(fig)


def fig_issues(res):
    full = res[~res.partial].copy()
    k = full.sq_ncloc / 1000
    full["Bugs"] = full.sq_bugs / k
    full["Reliability issues (MQR)"] = full.sq_software_quality_reliability_issues / k
    full["Vulnerabilities"] = full.sq_vulnerabilities / k
    full["Code smells"] = full.sq_code_smells / k
    fig = plt.figure(figsize=(7.2, 5.4))
    gs = fig.add_gridspec(2, 4, height_ratios=[1, 1.05], hspace=0.55, wspace=0.45)
    titles = {"Bugs": "Bugs\nper KLOC", "Reliability issues (MQR)": "Reliability issues\n(MQR) per KLOC",
              "Vulnerabilities": "Vulnerabilities\nper KLOC", "Code smells": "Code smells\nper KLOC"}
    for i, col in enumerate(titles):
        ax = fig.add_subplot(gs[0, i])
        iqr_panel(ax, by_year(full, col), titles[col], fmt="{:.2f}" if col != "Code smells" else "{:.1f}")
        ax.title.set_fontsize(8)
    # severity mix (pooled) and rating distributions
    sev = ["sq_issues_sev_info", "sq_issues_sev_minor", "sq_issues_sev_major",
           "sq_issues_sev_critical", "sq_issues_sev_blocker"]
    sev_names = ["Info", "Minor", "Major", "Critical", "Blocker"]
    panels = [("Severity of all open issues\n(% of pooled issues)", sev, sev_names, None),
              ("Reliability rating\n(% of repositories)", "sq_reliability_rating", list("ABCDE"), None),
              ("Security rating\n(% of repositories)", "sq_security_rating", list("ABCDE"), None)]
    for j, (title, cols, names, _) in enumerate(panels):
        ax = fig.add_subplot(gs[1, [0, 2, 3][j]] if j else gs[1, 0:2])
        shares = []
        for yr in YEARS:
            d = full[full.cohort_year == yr]
            if isinstance(cols, list):
                v = d[cols].sum().to_numpy(float)
            else:
                v = np.array([(d[cols] == r).sum() for r in range(1, 6)], float)
            shares.append(100 * v / v.sum())
        shares = np.array(shares)
        left = np.zeros(3)
        for s_i, name in enumerate(names):
            ax.barh(range(3), shares[:, s_i], left=left, color=SEQ[s_i], edgecolor="white", lw=1.2,
                    label=name, height=0.62)
            for yy in range(3):
                if shares[yy, s_i] >= 12:
                    ax.text(left[yy] + shares[yy, s_i] / 2, yy, f"{shares[yy, s_i]:.0f}",
                            ha="center", va="center", fontsize=6.8,
                            color="white" if s_i >= 2 else INK)
            left += shares[:, s_i]
        ax.set_yticks(range(3), [str(y) for y in YEARS])
        ax.invert_yaxis()
        ax.set_xlim(0, 100)
        ax.set_title(title, loc="left", fontsize=8)
        ax.grid(False)
        ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=6.5,
                  handlelength=1, columnspacing=0.6)
    year_legend(fig, y=0.99)
    fig.savefig(FIG / "fig5_issue_breakdown.png")
    plt.close(fig)


def fig_rates():
    r = pd.read_csv(RESULTS / "cohort_rate_models.csv")
    r = r.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(6.6, 0.32 * len(r) + 0.9))
    y = np.arange(len(r))
    for off, yr in ((0.15, 2024), (-0.15, 2025)):
        ax.hlines(y + off, r[f"rr_{yr}_lo"], r[f"rr_{yr}_hi"], color=YC[yr], lw=1.6)
        ax.scatter(r[f"rr_{yr}"], y + off, color=YC[yr], s=22, zorder=3, edgecolor="white", lw=0.6,
                   label=f"{yr} vs 2023")
    ax.axvline(1, color=INK2, lw=0.8)
    ax.set_xscale("log")
    ax.set_xticks([0.05, 0.1, 0.2, 0.5, 1, 2, 3], ["0.05", "0.1", "0.2", "0.5", "1", "2", "3"])
    ax.set_yticks(y, [f"{l}  (p={p:.3f})" if p >= 0.001 else f"{l}  (p<0.001)"
                      for l, p in zip(r.label, r.lr_p_holm)], fontsize=7.5)
    ax.set_xlabel("Rate per KLOC relative to 2023 (negative binomial, 95% CI, log scale)")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    fig.savefig(FIG / "fig6_rate_ratios.png")
    plt.close(fig)


def fig_review(proc):
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6))
    for ax, (col, t) in zip(axes, [("first_review_h", "Time to first review (h)"),
                                   ("ttm_median_h", "Time to merge, median (h)"),
                                   ("ttm_p75_h", "Time to merge, 75th pct (h)")]):
        iqr_panel(ax, by_year(proc, col), t, log=True, fmt="{:.1f}")
    fig.tight_layout()
    year_legend(fig, ns={y: (proc.cohort_year == y).sum() for y in YEARS}, y=1.08)
    fig.savefig(FIG / "fig7_review_merge.png")
    plt.close(fig)


DET_NAMES = {"stylometric": "Stylometric", "loglik": "Log-likelihood", "logrank": "Log-rank", "entropy": "Entropy",
             "fast_detectgpt": "Fast-DetectGPT", "binoculars": "Binoculars", "droid": "DroidDetect",
             "avg_bino_droid": "Average of the two", "ensemble": "Stack of existing", "binodroid": "BinoDroid (ours)"}


def fig_ai_validation():
    a = pd.read_csv(RESULTS / "ai_detector_accuracy.csv")
    checks = [("all", "Benchmark test split\n(local models; gate: lower bound > 0.75)", 0.75),
              ("real AI (AIDev) vs test human", "Real AI code from AIDev\n(reported, not gated)", None),
              ("in-repo traced vs rest", "AI-traced units in student repos\n(gate: lower bound > 0.6)", 0.6)]
    dets = [d for d in DET_NAMES if d in set(a.detector)]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.6), sharey=True)
    for ax, (sub, title, gate) in zip(axes, checks):
        d = a[a.subset == sub].set_index("detector").reindex(dets)
        y = np.arange(len(dets))[::-1]
        ax.hlines(y, d.auroc_lo, d.auroc_hi, color="#9a9992", lw=1.6)
        ok = (d.auroc_lo > gate) if gate else pd.Series(False, index=d.index)
        ax.scatter(d.auroc, y, s=26, zorder=3, edgecolor=INK, linewidth=0.6,
                   color=["#1baf7a" if o else "#ffffff" for o in ok])
        ax.axvline(0.5, color=INK2, lw=0.8, ls=":")
        if gate:
            ax.axvline(gate, color="#eb6834", lw=1.0)
        ax.set_xlim(0, 1)
        ax.set_title(title, fontsize=7.5)
        ax.set_xlabel("AUROC (95% CI)")
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(np.arange(len(dets))[::-1], [DET_NAMES[x] for x in dets])
    fig.tight_layout()
    fig.savefig(FIG / "fig8_ai_validation.png")
    plt.close(fig)


def fig_preai():
    from importlib import import_module
    c14 = import_module("14b_preai_compare")
    pre = c14.derive(c14.add_language(pd.read_csv(RESULTS / "preai_baseline.csv").query("scan_ok")))
    coh = c14.derive(c14.add_language(c14._cohort_frame()))
    labels = ["pre-2022", "2023", "2024", "2025"]
    cols = ["#9a9992", YC[2023], YC[2024], YC[2025]]
    panels = [("bugs_per_kloc", "Bugs per KLOC", "{:.1f}"), ("vulns_per_kloc", "Vulnerabilities per KLOC", "{:.2f}"),
              ("smells_per_kloc", "Code smells per KLOC", "{:.0f}"), ("dead_per_kloc", "Dead-code issues per KLOC", "{:.1f}"),
              ("severe_share", "Blocker + critical share (%)", "{:.0f}"), ("cx_per_kloc", "Complexity per KLOC", "{:.0f}")]
    rng = np.random.default_rng(0)
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.2))
    for ax, (m, t, fmt) in zip(axes.flat, panels):
        groups = [pre[m].dropna()] + [coh.loc[coh.cohort_year == y, m].dropna() for y in YEARS]
        for i, (v, c) in enumerate(zip(groups, cols)):
            v = np.asarray(v, float)
            med, q1, q3 = np.median(v), np.quantile(v, .25), np.quantile(v, .75)
            ax.bar(i, med, width=0.62, color=c, alpha=0.9, zorder=2)
            ax.errorbar(i, med, yerr=[[med - q1], [q3 - med]], color=INK, capsize=3, lw=1, zorder=3)
            ax.scatter(i + rng.uniform(-0.2, 0.2, len(v)), v, s=5, color=INK, alpha=0.3, zorder=4, lw=0)
            ax.annotate(fmt.format(med), (i, max(q3, med)), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7, color=INK)
        ax.set_xticks(range(4), labels, fontsize=7)
        ax.set_title(t, loc="left")
        ax.grid(axis="x", visible=False)
        ax.set_ylim(0, np.quantile(np.concatenate([np.asarray(g, float) for g in groups]), .97) * 1.15)
    fig.tight_layout(h_pad=1.4)
    fig.savefig(FIG / "fig10_preai.png")
    plt.close(fig)


def fig_ai_bias():
    b = pd.read_csv(RESULTS / "ai_bias_check.csv")
    b = b[b.language.isin(["python", "javascript", "typescript"]) & b.flagged_share.notna()]
    order = [g for g in ["public pre-2022, benchmark repositories (train/val/test humans)",
                         "public pre-2022, control (same repositories, other functions)",
                         "public pre-2022, out-of-sample repositories", "student 2023", "student 2024", "student 2025",
                         "public AI (trace-labelled, positives)"] if g in set(b.group)]
    names = {"public pre-2022, benchmark repositories (train/val/test humans)": "Public pre-2022\n(benchmark repos)",
             "public pre-2022, control (same repositories, other functions)": "Public pre-2022\n(control)",
             "public pre-2022, out-of-sample repositories": "Public pre-2022\n(new repos)", "student 2023": "Student\n2023",
             "student 2024": "Student\n2024", "student 2025": "Student\n2025",
             "public AI (trace-labelled, positives)": "Public AI\n(trace-labelled)"}
    langs = [("python", "Python"), ("javascript", "JavaScript"), ("typescript", "TypeScript")]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.0), sharey=True)
    for ax, (lang, title) in zip(axes, langs):
        d = b[b.language == lang].set_index("group").reindex(order)
        x = np.arange(len(order))
        cols = ["#9a9992"] * 3 + [YC[2023], YC[2024], YC[2025]] + ["#7a3b9e"]
        ax.bar(x, 100 * d.flagged_share, color=cols[:len(order)])
        ax.errorbar(x, 100 * d.flagged_share, yerr=[100 * (d.flagged_share - d.lo).clip(lower=0), 100 * (d.hi - d.flagged_share).clip(lower=0)],
                    fmt="none", color=INK, capsize=2, lw=0.9)
        ax.set_xticks(x, [names[g] for g in order], fontsize=5.5, rotation=90)
        ax.set_title(title, loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("% of units flagged")
    fig.tight_layout()
    fig.savefig(FIG / "fig11_ai_bias.png")
    plt.close(fig)


def fig_ai_share():
    yr = pd.read_csv(RESULTS / "ai_share_by_year.csv")
    lang = pd.read_csv(RESULTS / "ai_share_by_year_language.csv")
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.2, 2.9), gridspec_kw={"width_ratios": [1.25, 1]})
    x = np.arange(len(yr))
    ax.bar(x - 0.18, 100 * yr.flagged_share, 0.34, color="#cfcdc7", label="share of lines flagged")
    ax.errorbar(x + 0.18, 100 * yr.ai_share, yerr=[100 * (yr.ai_share - yr.lo), 100 * (yr.hi - yr.ai_share)],
                fmt="o", color=INK, ms=4, capsize=3, label="corrected share (95% CI)")
    ax.set_xticks(x, [str(c).replace("external pre-2022", "pre-2022\n(external)") for c in yr.cohort_year])
    ax.set_ylabel("% of lines")
    ax.set_title("All sampled units (unvalidated)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=7)
    py = lang[lang.language == "python"].set_index("cohort_year").reindex([2023, 2024, 2025])
    bx.bar(np.arange(3), 100 * py.flagged_share, color=[YC[y] for y in YEARS])
    bx.set_xticks(np.arange(3), [str(y) for y in YEARS])
    bx.set_title("Python units only: share flagged")
    for i, v in enumerate(100 * py.flagged_share):
        bx.text(i, v + 0.3, f"{v:.1f}", ha="center", fontsize=7.5, color=INK2)
    fig.tight_layout()
    fig.savefig(FIG / "fig9_ai_share.png")
    plt.close(fig)


def main():
    FIG.mkdir(exist_ok=True)
    res, proc = load()
    fig_characteristics(res, proc)
    fig_languages()
    if (RESULTS / "tech_stack.csv").exists():
        fig_frameworks()
    fig_effects()
    fig_issues(res)
    fig_rates()
    fig_review(proc)
    if (RESULTS / "ai_detector_accuracy.csv").exists():
        fig_ai_validation()
    if (RESULTS / "ai_share_by_year.csv").exists():
        fig_ai_share()
    if (RESULTS / "preai_baseline.csv").exists():
        fig_preai()
    if (RESULTS / "ai_bias_check.csv").exists():
        fig_ai_bias()
    print("wrote", ", ".join(sorted(p.name for p in FIG.glob("*.png"))))


if __name__ == "__main__":
    main()
