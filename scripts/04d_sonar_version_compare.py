"""How much do the results depend on the SonarQube version (26.9.0 used for the report, 26.10 tried)?

Reads the two full result tables (results/results.csv from 26.9.0; results/sonar_2610/results.csv
from the 26.10 rescan with its default quality profile "Sonar way core") and writes

  results/sonar_version_comparison.csv   per measure: cohort medians under each version, the
                                         share of repositories whose value changed, Spearman
                                         correlation across repositories, and for issue counts
                                         the negative-binomial rate ratio 2025 vs 2023 with
                                         its Holm-free likelihood-ratio p under each version
Size measures (lines, ncloc, functions, complexity) and vulnerabilities do not depend on the
rule set; counts of bugs, smells and issues do.
"""
import importlib

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import stats as st
from common import RESULTS

YEARS = (2023, 2024, 2025)
RATES = {"bugs_per_kloc": "sq_bugs", "rel_issues_per_kloc": "sq_software_quality_reliability_issues",
         "vulns_per_kloc": "sq_vulnerabilities", "smells_per_kloc": "sq_code_smells",
         "issues_per_kloc": "sq_violations", "severe_share": "severe_issues"}
LEVEL = ["sq_ncloc", "sq_lines", "sq_functions", "cx_per_kloc"]


def compare(old, new, keys=LEVEL + list(RATES), counts=RATES):
    """old/new: per-repository frames (same repositories) from load_code(); one row per measure."""
    m = old.merge(new, on=["org", "repo", "cohort_year"], suffixes=("_old", "_new"))
    rows = []
    for k in keys:
        a, b = m[k + "_old"], m[k + "_new"]
        row = {"measure": k,
               **{f"median_{y}_old": old.loc[old.cohort_year == y, k].median() for y in YEARS},
               **{f"median_{y}_new": new.loc[new.cohort_year == y, k].median() for y in YEARS},
               "share_changed": float((a.fillna(-1) != b.fillna(-1)).mean()),
               "spearman": float(spearmanr(a, b, nan_policy="omit").statistic) if a.nunique() > 1 and b.nunique() > 1 else 1.0}
        c = counts.get(k)
        if c in old and c in new:
            for tag, df in (("old", old), ("new", new)):
                r = st.nb_rate_ratios(df, c)
                row[f"rr_2025_{tag}"], row[f"lr_p_{tag}"] = r["rr_2025"], r["lr_p"]
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    cc = importlib.import_module("09_cohort_comparison")
    new_path = RESULTS / "sonar_2610" / "results.csv"

    class R:
        def __truediv__(self, n):
            return new_path if n == "results.csv" else RESULTS / n

    old = cc.load_code()
    real = cc.RESULTS
    cc.RESULTS = R()
    try:
        new = cc.load_code()
    finally:
        cc.RESULTS = real
    old, new = old[~old.partial], new[~new.partial]
    out = compare(old, new)
    out.to_csv(RESULTS / "sonar_version_comparison.csv", index=False, float_format="%.4g")
    print(out.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
