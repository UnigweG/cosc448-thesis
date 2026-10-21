"""Compare the pre-2022 public repositories (results/preai_baseline.csv) with the 2023, 2024 and 2025 cohorts.

Same SonarQube server, exclusions and quality profile, same per-KLOC definitions as scripts/09_cohort_comparison.py. The
pre-AI repositories are not a course cohort (public student-style projects of 2018 to 2021, chosen by topic, size and star
count), so a difference to a cohort mixes time, course, team size and language. The comparison is therefore also done within
language groups. Descriptive: medians, Cliff's delta with a bootstrap interval, and a Mann-Whitney test per pair with Holm
over all pairs; no claim that AI caused anything.

  results/preai_vs_cohorts.csv   per metric and cohort: n, medians, Cliff's delta (cohort vs pre-AI) and CI, p, Holm p
  results/preai_languages.csv    language mix of ncloc in each group

    python scripts/14b_preai_compare.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

import stats as st
from common import RESULTS

YEARS = (2023, 2024, 2025)
METRICS = [("bugs_per_kloc", "Bugs per KLOC"), ("rel_issues_per_kloc", "Reliability issues per KLOC"),
           ("vulns_per_kloc", "Vulnerabilities per KLOC"), ("smells_per_kloc", "Code smells per KLOC"),
           ("dead_per_kloc", "Dead-code issues per KLOC"), ("severe_share", "Blocker + critical share of issues %"),
           ("cx_per_kloc", "Cyclomatic complexity per KLOC"), ("sq_comment_lines_density", "Comment density %"),
           ("sq_duplicated_lines_density", "Duplicated lines %"), ("sq_ncloc", "Lines of code (ncloc)")]


def _cohort_frame():
    spec = importlib.util.spec_from_file_location("c09", Path(__file__).parent / "09_cohort_comparison.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    code = mod.load_code()
    return code[~code.partial].copy()


def derive(df):
    """The per-KLOC columns of 09_cohort_comparison.load_code, for a frame of sq_* measures."""
    df = df.copy()
    for c in ("sq_ncloc", "sq_lines", "sq_complexity", "sq_bugs", "sq_vulnerabilities", "sq_code_smells", "sq_violations",
              "sq_software_quality_reliability_issues", "sq_comment_lines_density", "sq_duplicated_lines_density",
              "sq_issues_sev_blocker", "sq_issues_sev_critical", "dead_total"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    kloc = (df.sq_ncloc / 1000).where(df.sq_ncloc > 0)
    df["cx_per_kloc"] = df.sq_complexity / kloc
    df["bugs_per_kloc"] = df.sq_bugs / kloc
    df["rel_issues_per_kloc"] = df.sq_software_quality_reliability_issues / kloc
    df["vulns_per_kloc"] = df.sq_vulnerabilities / kloc
    df["smells_per_kloc"] = df.sq_code_smells / kloc
    df["dead_per_kloc"] = df.dead_total / kloc
    df["severe_share"] = 100 * (df.sq_issues_sev_blocker + df.sq_issues_sev_critical) / df.sq_violations.where(df.sq_violations > 0)
    return df


def language_shares(dist):
    out = {}
    for kv in str(dist).split(";"):
        if "=" in kv:
            k, v = kv.split("=")
            out[k] = out.get(k, 0) + int(v)
    tot = sum(out.values()) or 1
    return {k: v / tot for k, v in out.items()}


def add_language(df):
    sh = df.sq_ncloc_language_distribution.map(language_shares)
    df["share_js_ts"] = sh.map(lambda d: d.get("js", 0) + d.get("ts", 0))
    df["share_py"] = sh.map(lambda d: d.get("py", 0))
    df["share_markup"] = sh.map(lambda d: d.get("css", 0) + d.get("web", 0) + d.get("xml", 0))
    return df


def compare(pre, cohorts, label="all repositories"):
    rows = []
    for key, name in METRICS:
        a = pre[key].dropna().to_numpy(float)
        for y in YEARS:
            b = cohorts.loc[cohorts.cohort_year == y, key].dropna().to_numpy(float)
            if len(a) < 3 or len(b) < 3:
                continue
            d = st.cliffs_delta(b, a)
            lo, hi = st.cliffs_delta_ci(b, a)
            rows.append({"group": label, "metric": key, "label": name, "cohort": y, "n_preai": len(a), "n_cohort": len(b),
                         "median_preai": np.median(a), "median_cohort": np.median(b), "cliffs_delta_cohort_vs_preai": d,
                         "ci_lo": lo, "ci_hi": hi, "mannwhitney_p": sps.mannwhitneyu(b, a, alternative="two-sided").pvalue})
    return pd.DataFrame(rows)


def main():
    pre = pd.read_csv(RESULTS / "preai_baseline.csv")
    pre = derive(add_language(pre[pre.scan_ok]))
    coh = derive(add_language(_cohort_frame()))
    groups = {"all repositories": (pre, coh),
              "JavaScript/TypeScript-dominant (>= 50% of ncloc)": (pre[pre.share_js_ts >= .5], coh[coh.share_js_ts >= .5]),
              "Python-dominant (>= 50% of ncloc)": (pre[pre.share_py >= .5], coh[coh.share_py >= .5])}
    res = pd.concat([compare(p, c, g) for g, (p, c) in groups.items()], ignore_index=True)
    res["p_holm"] = np.nan
    for g, idx in res.groupby("group").groups.items():
        res.loc[idx, "p_holm"] = st.holm(res.loc[idx, "mannwhitney_p"])
    res.to_csv(RESULTS / "preai_vs_cohorts.csv", index=False, float_format="%.4g")
    lang = []
    for name, df in [("pre-2022 public", pre)] + [(str(y), coh[coh.cohort_year == y]) for y in YEARS]:
        lang.append({"group": name, "repositories": len(df), "median_ncloc": df.sq_ncloc.median(),
                     "median_share_js_ts": df.share_js_ts.median(), "median_share_py": df.share_py.median(),
                     "median_share_markup": df.share_markup.median(),
                     "repos_js_ts_dominant": int((df.share_js_ts >= .5).sum()), "repos_py_dominant": int((df.share_py >= .5).sum())})
    pd.DataFrame(lang).to_csv(RESULTS / "preai_languages.csv", index=False, float_format="%.4g")
    print(pd.DataFrame(lang).to_string(index=False))
    print(res[res.group == "all repositories"][["label", "cohort", "median_preai", "median_cohort", "cliffs_delta_cohort_vs_preai",
                                                  "p_holm"]].to_string(index=False))


if __name__ == "__main__":
    main()
