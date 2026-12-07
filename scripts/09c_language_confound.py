"""Language confound: how many repositories of each primary language are in each year?

Year and language are tangled (2025 is almost all Python), so no test can separate them. This
script writes the evidence and the one comparison that is defensible:

  results/cohort_language_counts.csv   primary language x year (all 68 and the 57 fully analysed)
  results/cohort_language_stratum.csv  headline SonarQube measures, Python-primary repositories
                                       only, 2023 vs 2025 (Cliff's delta, Mann-Whitney)

A stratified test needs at least MIN_CELL repositories in every cell it compares. Python has
5 / 3 / 19 repositories in 2023 / 2024 / 2025 and JavaScript 9 / 8 / 1, so a three-year test
inside one language is possible for neither. Only the Python 2023 vs 2025 contrast (5 vs 19) is
run, and it is descriptive: it shows whether the 2025 values also appear in Python repositories
of an earlier year.
"""
import importlib

import numpy as np
import pandas as pd
from scipy import stats as sps

import stats as st
from common import RESULTS

MIN_CELL = 5
STRATUM_METRICS = ["bugs_per_kloc", "vulns_per_kloc", "smells_per_kloc", "dead_per_kloc",
                   "severe_share", "cx_per_kloc"]


def language_counts(table, partial_codes=()):
    """table: code, cohort_year, primary_language -> counts per language and year."""
    t = table.assign(analysed=~table.code.isin(partial_codes))
    out = []
    for label, d in (("all repositories", t), ("fully analysed by SonarQube", t[t.analysed])):
        c = d.groupby(["primary_language", "cohort_year"]).size().unstack(fill_value=0)
        c = c.reindex(columns=[2023, 2024, 2025], fill_value=0)
        c.insert(0, "subset", label)
        out.append(c.reset_index())
    return pd.concat(out, ignore_index=True)


def testable(counts_by_year, min_cell=MIN_CELL):
    """Years in which a stratum has enough repositories for a test."""
    return [y for y, n in counts_by_year.items() if n >= min_cell]


def stratum_contrast(df, metric, language, year_a=2023, year_b=2025):
    a = df.loc[(df.primary_language == language) & (df.cohort_year == year_a), metric].dropna().to_numpy(float)
    b = df.loc[(df.primary_language == language) & (df.cohort_year == year_b), metric].dropna().to_numpy(float)
    if min(len(a), len(b)) < MIN_CELL:
        return None
    return {"metric": metric, "language": language, f"n_{year_a}": len(a), f"n_{year_b}": len(b),
            f"median_{year_a}": float(np.median(a)), f"median_{year_b}": float(np.median(b)),
            "cliffs_delta": st.cliffs_delta(b, a), "mannwhitney_p": float(sps.mannwhitneyu(b, a).pvalue)}


def main():
    cc = importlib.import_module("09_cohort_comparison")
    loc = pd.read_csv(RESULTS / "loc_by_repo.csv")
    codes = pd.read_csv(cc.ROOT / "config" / "repo_codes.csv")
    code = cc.load_code()
    partial = code[code.partial][["org", "repo"]].merge(codes, on=["org", "repo"]).code
    counts = language_counts(loc, set(partial))
    counts.to_csv(RESULTS / "cohort_language_counts.csv", index=False)
    d = code.merge(codes[["org", "repo", "code"]], on=["org", "repo"]).merge(
        loc[["code", "primary_language"]], on="code")
    d = d[~d.partial]
    rows = [r for m in STRATUM_METRICS if (r := stratum_contrast(d, m, "Python"))]
    pd.DataFrame(rows).to_csv(RESULTS / "cohort_language_stratum.csv", index=False, float_format="%.4g")
    print(counts.to_string(index=False))
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
