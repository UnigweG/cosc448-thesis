"""Year-level view of the SonarQube issue sub-categories written by 04b.

Inputs  results/sonar_issue_breakdown.csv, results/sonar_issue_rules.csv,
        results/sonar_issue_tags.csv, results/results.csv (for ncloc),
        config/partial_analysis.csv (partly analysed repositories are left out)
Outputs results/cohort_issue_subcategories.csv  per sub-category: median per KLOC by year,
                                                 pooled total by year, Kruskal-Wallis,
                                                 Jonckheere-Terpstra, Cliff's delta, Holm
        results/cohort_top_rules.csv             per group and year: the 10 rules with the
                                                 most issues, their share of the group, and
                                                 how many repositories they appear in
        results/cohort_tags.csv                  per group and year: share of issues by tag
"""
import pandas as pd

import stats as st
from common import RESULTS, ROOT

YEARS = [2023, 2024, 2025]


def main():
    b = pd.read_csv(RESULTS / "sonar_issue_breakdown.csv")
    res = pd.read_csv(RESULTS / "results.csv").sort_values("snapshot_date").groupby(["org", "repo"]).tail(1)
    partial = pd.read_csv(ROOT / "config" / "partial_analysis.csv")
    drop = set(zip(partial.org, partial.repo))
    b = b[[(o, r) not in drop for o, r in zip(b.org, b.repo)]]
    b = b.merge(res[["org", "repo", "sq_ncloc"]], on=["org", "repo"])
    kloc = b.sq_ncloc / 1000

    cols = [c for c in b.columns if c not in ("cohort_year", "org", "repo", "project_key", "sq_ncloc")]
    rows = []
    for c in cols:
        rate = b[c] / kloc
        g = {y: rate[b.cohort_year == y].to_numpy(float) for y in YEARS}
        h, p = st.kruskal_wallis(g)
        _, z, jp, direction = st.jonckheere([g[y] for y in YEARS], n_perm=5000)
        rows.append({"subcategory": c,
                     **{f"median_per_kloc_{y}": pd.Series(g[y]).median() for y in YEARS},
                     **{f"total_{y}": int(b.loc[b.cohort_year == y, c].sum()) for y in YEARS},
                     **{f"repos_with_any_{y}": int((b.loc[b.cohort_year == y, c] > 0).sum()) for y in YEARS},
                     "kw_H": h, "kw_p": p, "jt_z": z, "jt_p": jp, "jt_direction": direction,
                     "delta_2025_vs_2023": st.cliffs_delta(g[2025], g[2023])})
    out = pd.DataFrame(rows)
    out["kw_p_holm"] = st.holm(out.kw_p)
    out.to_csv(RESULTS / "cohort_issue_subcategories.csv", index=False, float_format="%.4g")

    for src, label, dest in (("sonar_issue_rules.csv", "rule", "cohort_top_rules.csv"),
                             ("sonar_issue_tags.csv", "tag", "cohort_tags.csv")):
        d = pd.read_csv(RESULTS / src)
        d = d[[(o, r) not in drop for o, r in zip(d.org, d.repo)]]
        keys = [label] + (["rule_name"] if label == "rule" else [])
        agg = (d.groupby(["group", "cohort_year"] + keys)
                .agg(count=("count", "sum"), repos=("repo", "nunique")).reset_index())
        agg["share_pct"] = 100 * agg["count"] / agg.groupby(["group", "cohort_year"])["count"].transform("sum")
        top = agg.sort_values("count", ascending=False).groupby(["group", "cohort_year"]).head(10)
        top.sort_values(["group", "cohort_year", "count"], ascending=[True, True, False]) \
           .to_csv(RESULTS / dest, index=False, float_format="%.3g")
    print(out.sort_values("kw_p").head(25).to_string(index=False))


if __name__ == "__main__":
    main()
