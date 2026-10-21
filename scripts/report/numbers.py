"""Every number in the D2 report comes through here: the CSVs are read once, formatted once, and the
same formatted strings are used by the report builder (13_build_report.py) and by the checker
(12_check_report_numbers.py), so a number in the Word file cannot drift from results/*.csv."""
import json

import numpy as np
import pandas as pd

from common import RESULTS, ROOT

YEARS = [2023, 2024, 2025]
HEADLINE = ["sq_ncloc", "sq_lines", "bugs_per_kloc", "rel_issues_per_kloc", "vulns_per_kloc", "smells_per_kloc",
            "dead_per_kloc", "severe_share", "first_review_h", "ttm_median_h", "cx_per_kloc", "prs_per_week",
            "multi_author_prs_pct"]
SHORT = {"sq_ncloc": "Lines of code (ncloc)", "sq_lines": "All lines", "bugs_per_kloc": "Bugs per KLOC",
         "rel_issues_per_kloc": "Reliability issues per KLOC", "vulns_per_kloc": "Vulnerabilities per KLOC",
         "smells_per_kloc": "Code smells per KLOC", "dead_per_kloc": "Dead-code issues per KLOC",
         "severe_share": "Blocker + critical share of issues (%)", "first_review_h": "Time to first review (h)",
         "ttm_median_h": "Time to merge (h)", "cx_per_kloc": "Cyclomatic complexity per KLOC",
         "prs_per_week": "Pull requests per week", "multi_author_prs_pct": "Multi-author pull requests (%)"}


def num(x, d=None):
    """Adaptive formatting: thousands separators for big values, more decimals for small ones."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    a = abs(x)
    if d is None:
        d = 0 if a >= 100 else 1 if a >= 10 else 2
    s = f"{x:,.{d}f}"
    return s.replace("-", "−")


def pct(x, d=0):
    return f"{100 * x:.{d}f}"


def pval(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "–"
    return "< 0.001" if p < 0.001 else f"{p:.3f}" if p < 0.1 else f"{p:.2f}"


def pe(p):
    """'p < 0.001' or 'p = 0.045', for running text."""
    v = pval(p)
    return f"p {v}" if v.startswith("<") else f"p = {v}"


def delta(x):
    return num(x, 2)


class Numbers:
    def __init__(self):
        r = RESULTS
        self.tests = pd.read_csv(r / "cohort_tests.csv").set_index("metric")
        self.summary = pd.read_csv(r / "cohort_summary.csv")
        self.rates = pd.read_csv(r / "cohort_rate_models.csv").set_index("metric")
        self.props = pd.read_csv(r / "cohort_proportions.csv").set_index("property")
        self.subcat = pd.read_csv(r / "cohort_issue_subcategories.csv").set_index("subcategory")
        self.rules = pd.read_csv(r / "cohort_top_rules.csv")
        self.lang_counts = pd.read_csv(r / "cohort_language_counts.csv")
        self.lang_stratum = pd.read_csv(r / "cohort_language_stratum.csv")
        self.ver = pd.read_csv(r / "sonar_version_comparison.csv").set_index("measure")
        self.inv = pd.read_csv(r / "repo_inventory.csv")
        self.loc = pd.read_csv(r / "loc_by_repo.csv")
        self.ai_signals = pd.read_csv(r / "ai_signals.csv")
        self.tech = pd.read_csv(r / "tech_stack.csv")
        self.langs = pd.read_csv(r / "tech_stack_languages.csv")
        self.dead = pd.read_csv(r / "dead_code.csv")
        self.n_repos = self.inv.groupby("cohort_year").size().to_dict()
        res = pd.read_csv(r / "results.csv")
        part = pd.read_csv(ROOT / "config" / "partial_analysis.csv")
        res = res[~res.set_index(["org", "repo"]).index.isin(part.set_index(["org", "repo"]).index)]
        self.bugs_total, self.rel_total = int(res.sq_bugs.sum()), int(res.sq_software_quality_reliability_issues.sum())
        self.lang_share = {}
        for y in YEARS:
            tot, markup = 0, 0
            for dist in res.loc[res.cohort_year == y, "sq_ncloc_language_distribution"].dropna():
                for kv in dist.split(";"):
                    if "=" in kv:
                        k, v = kv.split("=")
                        tot += int(v)
                        markup += int(v) if k in ("css", "web", "xml") else 0
            self.lang_share[str(y)] = 100 * markup / tot
        self.acc = pd.read_csv(r / "ai_detector_accuracy.csv")
        self.gate = pd.read_csv(r / "ai_validation_gate.csv").set_index("detector")
        self.agree = pd.read_csv(r / "ai_detector_agreement.csv")
        self.share_year = pd.read_csv(r / "ai_share_by_year.csv")
        self.share_lang = pd.read_csv(r / "ai_share_by_year_language.csv")
        self.share_tests = pd.read_csv(r / "ai_share_tests.csv").iloc[0]
        self.share_traces = pd.read_csv(r / "ai_share_vs_traces.csv").iloc[0]
        # outputs of the AI validation run; missing until `validate` and `17_bias_check.py` have run
        try:
            self.supp = pd.read_csv(r / "ai_supplementary.csv")
            self.bias = pd.read_csv(r / "ai_bias_check.csv")
            self.leak = pd.read_csv(r / "ai_leak_check.csv")
            self.design = pd.read_csv(r / "binodroid_design.csv")
            self.bd_weights = pd.read_csv(r / "binodroid_weights.csv", index_col=0).iloc[:, 0]
            self.cand = json.loads((ROOT / "data" / "ai" / "candidate.json").read_text())
        except FileNotFoundError:
            self.supp = self.bias = self.leak = self.design = self.bd_weights = self.cand = None
        try:
            self.bias_shared = pd.read_csv(r / "ai_bias_shared.csv")
            self.bias_length = pd.read_csv(r / "ai_bias_length.csv")
        except FileNotFoundError:
            self.bias_shared = self.bias_length = None
        try:
            self.leak_cal = pd.read_csv(r / "ai_leak_calipers.csv").set_index("caliper")
        except FileNotFoundError:
            self.leak_cal = None
        self.preai = pd.read_csv(r / "preai_vs_cohorts.csv")
        self.preai_lang = pd.read_csv(r / "preai_languages.csv").set_index("group")
        self.dead_sens = pd.read_csv(r / "dead_code_sensitivity.csv").set_index("concept")
        self.l3_prs = pd.read_csv(r / "layer3_traced_prs.csv").set_index("metric")
        self.l3_commits = pd.read_csv(r / "layer3_traced_commits.csv").set_index("metric")
        self.l3_year_commits = pd.read_csv(r / "layer3_commits_by_year.csv").set_index("metric")
        self.l3_year_code = pd.read_csv(r / "layer3_code_by_year.csv").set_index("metric")

    # -- cohort tables
    def med(self, m, y, d=None):
        return num(self.tests.loc[m, f"median_{y}"], d)

    def t(self, m, col):
        return self.tests.loc[m, col]

    def srow(self, m, y):
        s = self.summary
        return s[(s.metric == m) & (s.year == y)].iloc[0]

    def med_iqr(self, m, y, d=None):
        s = self.srow(m, y)
        if d is None:                                   # one precision for all three numbers, set by the median
            whole = all(float(v).is_integer() for v in (s["median"], s.q1, s.q3))
            d = 0 if whole or abs(s["median"]) >= 100 else 1 if abs(s["median"]) >= 10 else 2
        return f"{num(s['median'], d)} ({num(s.q1, d)}–{num(s.q3, d)})"

    def total(self, m, y):
        return self.srow(m, y).total

    def rr(self, m, y="2025"):
        r = self.rates.loc[m]
        return f"{r[f'rr_{y}']:.2f} [{r[f'rr_{y}_lo']:.2f}, {r[f'rr_{y}_hi']:.2f}]"

    def prop(self, name, y):
        return self.props.loc[name, f"pct_{y}"]

    # -- technology shares (manifests are read from every local clone)
    def tech_pct(self, tech, y):
        n = self.tech[(self.tech.technology == tech) & (self.tech.cohort_year == y)].repo.nunique()
        return 100 * n / self.n_repos[y]

    def lang_pct(self, lang, y, min_share=0.05):
        """% of the year's repositories in which `lang` is at least `min_share` of the code (GitHub bytes)."""
        g = self.langs[(self.langs.cohort_year == y) & (self.langs.language == lang) & (self.langs.share >= min_share)]
        return 100 * g.repo.nunique() / self.n_repos[y]

    def tier2(self, m):
        return self.tests.loc[m, "tier"] == "headline-2"

    # -- AI
    def det(self, detector, subset, col):
        a = self.acc[(self.acc.detector == detector) & (self.acc.subset == subset)]
        return a.iloc[0][col]

    def share(self, cohort, col):
        s = self.share_year
        return s[s.cohort_year.astype(str) == str(cohort)].iloc[0][col]

    def sup(self, check, detector, subset_contains="", col="auroc"):
        d = self.supp[(self.supp.check == check) & (self.supp.detector == detector)]
        if subset_contains:
            d = d[d.subset.str.contains(subset_contains, regex=False)]
        return d.iloc[0][col]

    def flagged_lang(self, year, lang):
        s = self.share_lang
        return s[(s.cohort_year == year) & (s.language == lang)].iloc[0].flagged_share


def headline_checks(N):
    """(what, string that must appear in the report) for the numbers the report is built around."""
    out = []
    for m in HEADLINE:
        for y in YEARS:
            out.append((f"{m} median {y}", N.med_iqr(m, y).split(" (")[0]))
        out.append((f"{m} Holm p", pval(N.t(m, "kw_p_holm"))))
        out.append((f"{m} delta", delta(N.t(m, "delta_2025_vs_2023"))))
    for g, v in (("traced commits", int(N.ai_signals.ai_traced_commits.sum())), ("repos", int(sum(N.n_repos.values())))):
        out.append((g, str(v)))
    for d in ("stylometric", "binoculars", "droid", "ensemble", "binodroid", "avg_bino_droid"):
        out.append((f"{d} benchmark AUROC", f"{N.gate.loc[d, 'auroc']:.2f}"))
        out.append((f"{d} gate AUROC lower bound", f"{N.gate.loc[d, 'auroc_lo']:.2f}"))
    passed = bool(N.cand["passed_gate"])
    out.append(("gate outcome", "passes all three criteria" if passed else "does not pass the gate"))
    out.append(("share status", "Validated" if passed else "Unvalidated"))
    for c in (2023, 2024, 2025):
        out.append((f"AI share {c}", pct(N.share(c, 'ai_share'), 1)))
        out.append((f"flagged share {c}", pct(N.share(c, 'flagged_share'), 1)))
    out.append(("leak check after matching", f"{N.leak.iloc[1].test_auroc:.2f}"))
    out.append(("leak check before matching", f"{N.leak.iloc[0].test_auroc:.2f}"))
    for m in ("size", "files"):
        out.append((f"layer 3 traced PR {m}", num(N.l3_prs.loc[m, "median_traced"])))
    out.append(("pre-2022 median ncloc", num(N.preai_lang.loc["pre-2022 public", "median_ncloc"])))
    return out
