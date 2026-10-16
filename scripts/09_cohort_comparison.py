"""Compare the three cohorts (years) on every metric and flag the ones that stand out.

Inputs
  results/results.csv                code-quality metrics (SonarQube, Radon, Pylint, Bandit)
  results/process_metrics_report.csv process metrics, one row per repository (pseudonymous)
  results/ai_signals_report.csv      AI traces per repository (pseudonymous)
  config/partial_analysis.csv        repositories SonarQube could only partly analyse

Outputs
  results/cohort_summary.csv      per year: n, median, IQR, mean, and total for size metrics
  results/cohort_tests.csv        one row per metric: Kruskal-Wallis, Jonckheere-Terpstra,
                                  Dunn post-hoc, Cliff's delta (+ bootstrap CI), Holm, verdict
  results/cohort_rate_models.csv  negative-binomial rate ratios for issue counts per KLOC
  results/cohort_proportions.csv  yes/no properties by year with Cochran-Armitage trend tests

Unit of analysis: the repository (one team). Group: cohort year. See docs/statistics.md.
"""
import numpy as np
import pandas as pd

import stats as st
from common import RESULTS, ROOT

YEARS = [2023, 2024, 2025]
ALPHA = 0.05

# key, label, category, subset, is_size (report pooled totals)
# subsets: sonar = fully analysed by SonarQube (57); py500 = >= 500 lines of Python (40);
#          process = all 68 repositories (from the GitHub/git mining)
METRICS = [
    # size
    ("sq_lines", "All lines (physical, incl. blanks and comments)", "Size", "sonar", True),
    ("sq_ncloc", "Lines of code (ncloc, non-comment non-blank)", "Size", "sonar", True),
    ("sq_comment_lines", "Comment lines", "Size", "sonar", True),
    ("sq_files", "Files analysed", "Size", "sonar", True),
    ("sq_functions", "Functions", "Size", "sonar", True),
    ("py_sloc", "Python SLOC (Radon)", "Size", "py500", True),
    ("team_commits", "Team commits", "Size", "process", True),
    # complexity and maintainability
    ("sq_complexity", "Cyclomatic complexity (total)", "Complexity", "sonar", False),
    ("cx_per_kloc", "Cyclomatic complexity per KLOC", "Complexity", "sonar", False),
    ("sq_complexity_per_function", "Cyclomatic complexity per function", "Complexity", "sonar", False),
    ("cog_per_kloc", "Cognitive complexity per KLOC", "Complexity", "sonar", False),
    ("py_cc_avg", "Python CCavg (Radon)", "Complexity", "py500", False),
    ("py_cc_max", "Python CCmax (Radon)", "Complexity", "py500", False),
    ("py_mi_avg", "Python maintainability index (Radon)", "Maintainability", "py500", False),
    ("py_comment_pct", "Python comment density %", "Maintainability", "py500", False),
    ("py_pylint", "Pylint score /10", "Maintainability", "py500", False),
    ("sq_duplicated_lines_density", "Duplicated lines %", "Maintainability", "sonar", False),
    ("sq_sqale_debt_ratio", "Technical debt ratio %", "Maintainability", "sonar", False),
    # issues, split into sub-categories
    ("issues_per_kloc", "All issues per KLOC", "Issues", "sonar", False),
    ("bugs_per_kloc", "Bugs per KLOC", "Bugs / reliability", "sonar", False),
    ("rel_issues_per_kloc", "Reliability issues (MQR) per KLOC", "Bugs / reliability", "sonar", False),
    ("sq_reliability_rating", "Reliability rating (1=A ... 5=E)", "Bugs / reliability", "sonar", False),
    ("vulns_per_kloc", "Vulnerabilities per KLOC", "Security", "sonar", False),
    ("sq_security_rating", "Security rating (1=A ... 5=E)", "Security", "sonar", False),
    ("bandit_med_high_per_kloc", "Bandit medium+high findings per Python KLOC", "Security", "py500", False),
    ("smells_per_kloc", "Code smells per KLOC", "Code smells", "sonar", False),
    ("severe_share", "Blocker+critical share of issues %", "Issues", "sonar", False),
    ("high_impact_share", "High+blocker impact share of issues %", "Issues", "sonar", False),
    # repository evolution
    ("commits_per_day", "Commits per day", "Repository evolution", "process", False),
    ("weeks_active_pct", "Weeks active %", "Repository evolution", "process", False),
    ("prefixed_branches_pct", "Type-prefixed branches %", "Repository evolution", "process", False),
    ("merge_commits_pct", "Merge commits %", "Repository evolution", "process", False),
    # review process
    ("prs_per_week", "PRs per week", "Review process", "process", False),
    ("pr_size_lines", "PR size (lines changed, median)", "Review process", "process", False),
    ("reviewed_pct", "Merged PRs reviewed by another person %", "Review process", "process", False),
    ("first_review_h", "Time to first review (h, median)", "Review process", "process", False),
    ("review_rounds", "Review rounds per PR", "Review process", "process", False),
    ("comments_per_pr", "Comments per PR", "Review process", "process", False),
    ("no_comment_pct", "PRs with no comment %", "Review process", "process", False),
    # collaboration
    ("contributors", "Contributors", "Collaboration", "process", False),
    ("multi_author_prs_pct", "Multi-author PRs %", "Collaboration", "process", False),
    ("top_author_share_pct", "Top author share of commits %", "Collaboration", "process", False),
    ("gini", "Gini of commits across authors", "Collaboration", "process", False),
    ("network_density", "Review network density", "Collaboration", "process", False),
    # velocity
    ("ttm_median_h", "Time to merge (h, median)", "Velocity", "process", False),
    ("ttm_p75_h", "Time to merge (h, 75th percentile)", "Velocity", "process", False),
    ("merged_within_24h_pct", "PRs merged within 24 h %", "Velocity", "process", False),
    ("issue_close_median_d", "Issue closing time (days, median)", "Velocity", "process", False),
]

RATE_MODELS = [
    ("sq_violations", "All issues"),
    ("sq_bugs", "Bugs"),
    ("sq_software_quality_reliability_issues", "Reliability issues (MQR)"),
    ("sq_vulnerabilities", "Vulnerabilities"),
    ("sq_code_smells", "Code smells"),
    ("sq_software_quality_maintainability_issues", "Maintainability issues (MQR)"),
    ("severe_issues", "Blocker + critical issues"),
    ("high_impact_issues", "High + blocker impact issues"),
]


def load_code():
    df = pd.read_csv(RESULTS / "results.csv")
    # one snapshot per repo: the latest
    df = df.sort_values("snapshot_date").groupby(["org", "repo"]).tail(1)
    partial = pd.read_csv(ROOT / "config" / "partial_analysis.csv")
    df["partial"] = df.set_index(["org", "repo"]).index.isin(
        partial.set_index(["org", "repo"]).index)
    kloc = df.sq_ncloc / 1000
    df["kloc"] = kloc
    rate = lambda c: df[c] / kloc.where(kloc > 0)
    df["cx_per_kloc"] = rate("sq_complexity")
    df["cog_per_kloc"] = rate("sq_cognitive_complexity")
    df["issues_per_kloc"] = rate("sq_violations")
    df["bugs_per_kloc"] = rate("sq_bugs")
    df["rel_issues_per_kloc"] = rate("sq_software_quality_reliability_issues")
    df["vulns_per_kloc"] = rate("sq_vulnerabilities")
    df["sec_issues_per_kloc"] = rate("sq_software_quality_security_issues")
    df["smells_per_kloc"] = rate("sq_code_smells")
    df["severe_issues"] = df.sq_issues_sev_blocker + df.sq_issues_sev_critical
    df["high_impact_issues"] = df.sq_issues_impact_blocker + df.sq_issues_impact_high
    tot = df.sq_violations.where(df.sq_violations > 0)
    df["severe_share"] = 100 * df.severe_issues / tot
    df["high_impact_share"] = 100 * df.high_impact_issues / tot
    df["py_pylint"] = df.py_pylint_score_excl_fatal.fillna(df.py_pylint_score)
    py_kloc = (df.py_sloc / 1000).where(df.py_sloc > 0)
    df["bandit_med_high_per_kloc"] = (df.py_bandit_medium + df.py_bandit_high) / py_kloc
    return df


def subset(code, proc, name):
    if name == "sonar":
        return code[~code.partial]
    if name == "py500":
        return code[code.py_sloc >= 500]
    return proc


def summarise(df, key, label, cat, sub, is_size):
    rows = []
    for y in YEARS:
        v = df.loc[df.cohort_year == y, key].dropna()
        rows.append({"metric": key, "label": label, "category": cat, "subset": sub,
                     "year": y, "n": len(v), "median": v.median(), "q1": v.quantile(.25),
                     "q3": v.quantile(.75), "mean": v.mean(),
                     "total": v.sum() if is_size else np.nan})
    return rows


def verdict(row):
    holm_sig = row["kw_p_holm"] < ALPHA
    big = abs(row["delta_2025_vs_2023"]) >= 0.474
    pairs = {p for p in ("2023-2024", "2023-2025", "2024-2025") if row[f"dunn_{p}_p"] < ALPHA}
    if pairs == {"2023-2025", "2024-2025"}:
        shape = "2025 differs from both earlier years"
    elif pairs == {"2023-2024", "2023-2025"}:
        shape = "2023 differs from both later years"
    elif pairs >= {"2023-2024", "2024-2025"}:
        shape = "each year differs from the next"
    elif pairs == {"2023-2025"}:
        shape = "gradual shift (only 2023 vs 2025 separable)"
    elif pairs:
        shape = "only " + ", ".join(sorted(pairs)) + " separable"
    else:
        shape = "no pair separable"
    trend = row["jt_p"] < ALPHA
    if holm_sig and big:
        v = "stands out"
    elif holm_sig or (row["kw_p"] < ALPHA and trend):
        v = "moderate evidence"
    elif row["kw_p"] < ALPHA or trend:
        v = "weak evidence (not robust to correction)"
    else:
        v = "no difference detected"
    return v, shape


def main():
    code = load_code()
    proc = pd.read_csv(RESULTS / "process_metrics_report.csv")

    summary, tests = [], []
    for key, label, cat, sub, is_size in METRICS:
        df = subset(code, proc, sub)
        summary += summarise(df, key, label, cat, sub, is_size)
        groups = {y: df.loc[df.cohort_year == y, key].to_numpy(float) for y in YEARS}
        g = st.clean_groups(groups)
        n = sum(len(v) for v in g.values())
        h, p = st.kruskal_wallis(g)
        j, z, jp, direction = st.jonckheere([g.get(y, []) for y in YEARS])
        d = st.cliffs_delta(g[2025], g[2023])
        lo, hi = st.cliffs_delta_ci(g[2025], g[2023])
        row = {"metric": key, "label": label, "category": cat, "subset": sub,
               "n_2023": len(g[2023]), "n_2024": len(g[2024]), "n_2025": len(g[2025]),
               **{f"median_{y}": np.median(g[y]) for y in YEARS},
               "kw_H": h, "kw_p": p, "epsilon_sq": st.epsilon_squared(h, n),
               "jt_z": z, "jt_p": jp, "jt_direction": direction,
               "delta_2025_vs_2023": d, "delta_ci_lo": lo, "delta_ci_hi": hi,
               "delta_magnitude": st.cliffs_magnitude(d),
               "delta_2024_vs_2023": st.cliffs_delta(g[2024], g[2023]),
               "delta_2025_vs_2024": st.cliffs_delta(g[2025], g[2024])}
        for a, b, dz, _, padj in st.dunn(g):
            row[f"dunn_{a}-{b}_p"] = padj
        tests.append(row)

    tests = pd.DataFrame(tests)
    tests["kw_p_holm"] = st.holm(tests.kw_p)
    tests["jt_p_holm"] = st.holm(tests.jt_p)
    vs = tests.apply(verdict, axis=1, result_type="expand")
    tests["verdict"], tests["pattern"] = vs[0], vs[1]
    pd.DataFrame(summary).to_csv(RESULTS / "cohort_summary.csv", index=False, float_format="%.4g")
    tests.to_csv(RESULTS / "cohort_tests.csv", index=False, float_format="%.4g")

    # size-adjusted issue rates
    sonar = code[~code.partial]
    rates = []
    for col, label in RATE_MODELS:
        r = st.nb_rate_ratios(sonar, col)
        med = sonar.groupby("cohort_year")[col].median()
        tot = sonar.groupby("cohort_year")[col].sum()
        rates.append({"metric": col, "label": label, **r,
                      **{f"median_{y}": med.get(y) for y in YEARS},
                      **{f"total_{y}": tot.get(y) for y in YEARS}})
    rates = pd.DataFrame(rates)
    rates["lr_p_holm"] = st.holm(rates.lr_p)
    rates.to_csv(RESULTS / "cohort_rate_models.csv", index=False, float_format="%.4g")

    # yes/no properties
    ai = pd.read_csv(RESULTS / "ai_signals_report.csv")
    ai_any = ai.groupby("cohort_year").repo_id.nunique()
    props = []

    def add(label, flags_by_year, totals_by_year):
        x = [flags_by_year.get(y, 0) for y in YEARS]
        n = [totals_by_year[y] for y in YEARS]
        z, p = st.cochran_armitage(x, n)
        props.append({"property": label, **{f"count_{y}": c for y, c in zip(YEARS, x)},
                      **{f"n_{y}": t for y, t in zip(YEARS, n)},
                      **{f"pct_{y}": 100 * c / t for y, c, t in zip(YEARS, x, n)},
                      "ca_z": z, "ca_p": p})

    n_sonar = sonar.groupby("cohort_year").size()
    n_all = code.groupby("cohort_year").size()
    add("Reliability rating D or E", sonar[sonar.sq_reliability_rating >= 4].groupby("cohort_year").size(), n_sonar)
    add("Security rating D or E", sonar[sonar.sq_security_rating >= 4].groupby("cohort_year").size(), n_sonar)
    add("At least one blocker issue", sonar[sonar.sq_issues_sev_blocker > 0].groupby("cohort_year").size(), n_sonar)
    add("Bandit high finding", code[code.py_bandit_high > 0].groupby("cohort_year").size(), n_all)
    add("Contains Python", code[code.python_file_count > 0].groupby("cohort_year").size(), n_all)
    add("Any AI trace", ai_any, n_all)
    props = pd.DataFrame(props)
    props["ca_p_holm"] = st.holm(props.ca_p)
    props.to_csv(RESULTS / "cohort_proportions.csv", index=False, float_format="%.4g")

    out = tests.sort_values(["verdict", "kw_p"])
    print(out[["label", "median_2023", "median_2024", "median_2025", "kw_p_holm", "jt_p",
               "delta_2025_vs_2023", "verdict", "pattern"]].to_string(index=False))


if __name__ == "__main__":
    main()
