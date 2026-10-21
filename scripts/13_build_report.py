"""Build the D2 Word report from results/*.csv, figures/*.png and the D1 revision as the base document.

    python scripts/13_build_report.py [--base BASE.docx] [--out OUT.docx]

The base document supplies page set-up, running head ("Kaur and Unigwe N"), page numbers and the
descriptive tables that did not change (tests, detector review, definitions), which are read from it
and edited here. Everything numeric is formatted by report/numbers.py from the result files; the
checker 12_check_report_numbers.py reads the finished document back and compares.
"""
import argparse
from pathlib import Path

import docx
import numpy as np
import pandas as pd

from ai_detect import benchmark as bm
from common import ROOT
from report.docx_kit import Report
from ai_detect.ensemble import Ensemble
from report.numbers import HEADLINE, SHORT, YEARS, Numbers, delta, num, pct, pe, pval

BASE = Path.home() / "Desktop" / "COSC448_D2_INPUTS" / "COSC-448-metrics-report-revised.docx"
OUT = Path.home() / "Desktop" / "COSC448_D2_OUTPUT" / "COSC-448-D2-report.docx"
FIG = ROOT / "figures"
N = Numbers()
E = Ensemble.load(ROOT / "data" / "ai" / "ensemble.pkl")
EVID = {"stands out": "Stands out", "moderate evidence": "Moderate", "no difference detected": "None",
        "weak evidence (not robust to correction)": "Weak"}


def mlabel(m):
    return SHORT[m] + (" *" if N.tier2(m) else "")


def base_tables(path):
    d = docx.Document(path)
    return [[[c.text.replace("\n", " ") for c in r.cells] for r in t.rows] for t in d.tables]


def ai_counts():
    ai = ROOT / "data" / "ai"
    b = pd.DataFrame(bm.read_jsonl(ai / "benchmark.jsonl.gz"))
    h = b[b.label == 0]
    out = {"pairs": len(h), "train": int((h.split == "train").sum()), "val": int((h.split == "val").sum()),
           "test": int((h.split == "test").sum()), "bench_repos": h.source.nunique(),
           "repos_train": h[h.split == "train"].source.nunique(), "repos_val": h[h.split == "val"].source.nunique(),
           "repos_test": h[h.split == "test"].source.nunique(),
           "test_py": int(((h.split == "test") & (h.language == "python")).sum()),
           "test_py_repos": h[(h.split == "test") & (h.language == "python")].source.nunique(),
           "test_js": int(((h.split == "test") & (h.language == "javascript")).sum()),
           "test_ts": int(((h.split == "test") & (h.language == "typescript")).sum()),
           "gens": b[b.label == 1].generator.nunique(), "wild": len(bm.read_jsonl(ai / "wild.jsonl.gz")),
           "control": len(bm.read_jsonl(ai / "control.jsonl.gz")),
           "public_ai": len(bm.read_jsonl(ai / "public_ai.jsonl.gz")), "oos": len(bm.read_jsonl(ai / "oos_human.jsonl.gz"))}
    out["public_ai_repos"] = len({r["source"] for r in bm.read_jsonl(ai / "public_ai.jsonl.gz")})
    out["oos_repos"] = len({r["source"] for r in bm.read_jsonl(ai / "oos_human.jsonl.gz")})
    s = pd.read_csv(ai / "sample.csv")
    out.update(sample=len(s), sample_repos=s.repo.nunique())
    tr = pd.read_csv(ai / "traced_units.csv")
    tr = tr[tr.traced_share >= 0.5]
    out.update(traced_units=len(tr), traced_repos=tr.repo.nunique(), traced_in_sample=int((s.traced_share >= 0.5).sum()),
               traced_random=int(((s.traced_share >= 0.5) & s.in_random).sum()),
               traced_sample_repos=s[s.traced_share >= 0.5].repo.nunique())
    cr = pd.DataFrame(bm.read_jsonl(ai / "control.jsonl.gz"))
    out.update(control_repos=cr.source.nunique())
    return out


# ------------------------------------------------------------------ sections
def front(r):
    r.title_page("Gurkirn Kaur and Gabriel Unigwe", "Dr. Bowen Hui", "COSC 448: Directed Studies", "21 October 2026",
                 "Mining COSC 499 Capstone Repositories: How Code and Team Process Changed Across the 2023, 2024, "
                 "and 2025 Cohorts")
    r.h1("Introduction")
    r.p("Each year, teams in COSC 499 at UBC Okanagan spend two terms building a capstone project in a GitHub "
        f"organisation. This report compares the 2023, 2024, and 2025 cohorts ({sum(N.n_repos.values())} repositories) to find "
        "which measures of code and team process differ between years. The cohort is the unit of comparison: every "
        "repository counts as one observation of its year, and every result is a statement about years, not about "
        "individual teams. Per-repository results are kept in the project repository (results/) rather than in this "
        "report, except for lines of code per repository (Appendix C).")
    r.p("This second deliverable (D2) changes four things since D1. First, the analysis is cut to eleven headline "
        "metrics chosen because they cover the required topics (size, reliability, bugs, security, issues, code smells, "
        "dead code, review and merge time) or because they differ clearly between years; the other " + str(len(N.tests) - len(HEADLINE)) + " tests stay in "
        "Appendix B as exploratory. Second, every statistical test is defined (Table 3) and every metric is defined "
        "(Appendix A). Third, issue counts are broken into sub-categories and dead code is measured. Fourth, an AI "
        "detection tool was built and tested on a benchmark of code from before AI assistants existed and on real "
        "AI-written code; it did not pass its validation gate, and this report says plainly what the tests showed. Code metrics follow Dr. Hui's Metrics document (Hui). Such metrics "
        "help predict which code will need to change (Chowdhury et al.) and are linked to maintenance time (Antinyan "
        "et al.), but they can disagree with developers' own judgement (Pantiuchina et al.), so we use them to compare "
        "years, not to grade teams.")


def data_methods(r):
    r.h1("Data and Methods")
    r.p("We kept repositories in the COSC-499-W2023, COSC-499-W2024, and COSC-499-W2025 organisations that matched that "
        "year's capstone naming pattern and were at least 1,000 KB, then removed starter templates, test copies, and "
        f"empty repositories. This left {N.n_repos[2023]} repositories from 2023, {N.n_repos[2024]} from 2024, and "
        f"{N.n_repos[2025]} from 2025, each measured at the head of its default branch when cloned. Mining pitfalls "
        "such as rebased pull requests and inactive repositories (Kalliamvakou et al.) are handled as in Deliverable 1: "
        "activity is limited to the window between a repository's creation and its snapshot, author aliases are merged, "
        "and bot accounts are removed. Three subsets are used, and every table names its subset:")
    t = N.tests
    r.bullets([
        f"**Code measured by SonarQube 26.9 (SonarSource):** {int(t.loc['sq_ncloc', 'n_2023'])} + {int(t.loc['sq_ncloc', 'n_2024'])} + "
        f"{int(t.loc['sq_ncloc', 'n_2025'])} = {int(t.loc['sq_ncloc', ['n_2023', 'n_2024', 'n_2025']].sum())} repositories "
        "(19 per year). Eleven are left out because SonarQube could analyse them only in part: nine with a large share of C# "
        "code, 35 to 95 percent (two from 2023, seven from 2024), one mainly Dart (2023), and one containing about 180,000 lines "
        "of vendored grammar files (2025). Deliverable 1 included them in its medians; leaving them out avoids counting "
        "unanalysed C# code as zero, which mostly affected 2024.",
        f"**Python measured by Radon (Lacchia), Pylint (Pylint Contributors), and Bandit (PyCQA):** the {int(t.loc['py_sloc', ['n_2023', 'n_2024', 'n_2025']].sum())} "
        f"repositories with at least 500 lines of Python ({int(t.loc['py_sloc', 'n_2023'])} from 2023, "
        f"{int(t.loc['py_sloc', 'n_2024'])} from 2024, {int(t.loc['py_sloc', 'n_2025'])} from 2025).",
        f"**Process measured from git history and the GitHub API:** all {sum(N.n_repos.values())} repositories."])
    v = N.ver
    r.h2("SonarQube version")
    r.p("The report uses SonarQube 26.9.0, the version of D1, and a re-scan of all repositories with SonarQube 26.10.0 as a "
        "sensitivity analysis. Size measures (lines, functions, complexity) and vulnerabilities are identical in the two "
        "versions. Measures that count rule violations are not: the default quality profile of 26.10 (\"Sonar way "
        f"core\") is leaner than that of 26.9, so the median code-smell rate falls from {num(v.loc['smells_per_kloc', 'median_2023_old'])}, "
        f"{num(v.loc['smells_per_kloc', 'median_2024_old'])}, {num(v.loc['smells_per_kloc', 'median_2025_old'])} to "
        f"{num(v.loc['smells_per_kloc', 'median_2023_new'])}, {num(v.loc['smells_per_kloc', 'median_2024_new'])}, "
        f"{num(v.loc['smells_per_kloc', 'median_2025_new'])} per thousand lines, and the finding that 2025 stands out in "
        f"the share of blocker and critical issues ({num(v.loc['severe_share', 'median_2023_old'])}, "
        f"{num(v.loc['severe_share', 'median_2024_old'])}, {num(v.loc['severe_share', 'median_2025_old'])} percent) disappears "
        f"({num(v.loc['severe_share', 'median_2023_new'])}, {num(v.loc['severe_share', 'median_2024_new'])}, "
        f"{num(v.loc['severe_share', 'median_2025_new'])} percent). Table 1 shows how far each issue measure moves. "
        "Conclusions about issue rates and severity therefore depend on the rule set and are stated for 26.9; "
        "conclusions about size and complexity do not.")
    rows = []
    for m, lab in (("bugs_per_kloc", "Bugs per KLOC"), ("rel_issues_per_kloc", "Reliability issues per KLOC"),
                   ("smells_per_kloc", "Code smells per KLOC"), ("issues_per_kloc", "All issues per KLOC"),
                   ("severe_share", "Blocker + critical share (%)"), ("vulns_per_kloc", "Vulnerabilities per KLOC")):
        x = v.loc[m]
        rows.append([lab] + [num(x[f"median_{y}_old"]) for y in YEARS] + [num(x[f"median_{y}_new"]) for y in YEARS]
                    + [f"{x.spearman:.2f}"])
    r.table("Medians under SonarQube 26.9 and 26.10", ["Measure", "26.9: 2023", "2024", "2025", "26.10: 2023", "2024", "2025",
                                                       "Rank corr."],
            rows, [2560, 940, 940, 940, 1060, 940, 940, 1040],
            note="Medians over the 57 fully analysed repositories. Rank corr. = Spearman correlation between a repository's "
                 "values under the two versions; 1.00 means the same ranking. Lines, functions, complexity, and "
                 "vulnerabilities do not change (full comparison in results/sonar_version_comparison.csv).")
    r.h2("Repository characteristics")
    r.p("Table 2 and Figure 1 describe the typical repository of each year: its size, the number of people and commits, and "
        "its main language. The 2025 repository is about three and a half times as large as the 2023 one, and the main "
        "language changes from JavaScript and TypeScript to Python.")
    rows = []
    for m, lab in (("sq_lines", "All lines"), ("sq_ncloc", "Lines of code (ncloc)"), ("sq_files", "Files"),
                   ("sq_functions", "Functions"), ("py_sloc", "Python SLOC"), ("team_commits", "Team commits"),
                   ("contributors", "Contributors")):
        rows.append([lab] + [N.med_iqr(m, y) for y in YEARS])
    for m, lab in (("sq_lines", "Total lines, all repositories"), ("sq_ncloc", "Total lines of code")):
        rows.append([lab] + [num(N.total(m, y)) for y in YEARS])
    pl = N.lang_counts[N.lang_counts.subset == "all repositories"].set_index("primary_language")
    rows.append(["Repositories (primary language: JS / TS / Python / C# / other)"] +
                [f"{N.n_repos[y]} ({int(pl.loc['JavaScript', str(y)])} / {int(pl.loc['TypeScript', str(y)])} / "
                 f"{int(pl.loc['Python', str(y)])} / {int(pl.loc['C#', str(y)])} / "
                 f"{N.n_repos[y] - sum(int(pl.loc[k, str(y)]) for k in ('JavaScript', 'TypeScript', 'Python', 'C#'))})" for y in YEARS])
    r.table("Repository Characteristics by Year: Median (Interquartile Range) and Cohort Total",
            ["Characteristic", "2023", "2024", "2025"], rows, [3360, 2000, 2000, 2000],
            note="Lines and files are SonarQube counts over all analysed languages for the 57 fully analysed repositories; "
                 "Python SLOC covers repositories with at least 500 lines of Python; commits and contributors cover all "
                 "68. Contributor counts include a course-staff account that made one commit in 13 of the 20 repositories "
                 "from 2025. Primary language is the largest language by GitHub bytes, excluding markup and shell.")
    r.figure("Repository Characteristics by Year", FIG / "fig1_characteristics.png", 6.3,
             "Bars show the median repository, whiskers the interquartile range, and dots individual repositories. "
             "The first four panels use a log scale.")
    r.h2("How the Measures Are Defined, and What They Cannot Compare")
    ls = N.lang_share
    ratio = N.rel_total / N.bugs_total
    r.p("The definitions were checked against the code and the SonarQube 26.9 server (docs/metrics_definitions.md); four points "
        "change how results should be read.")
    r.bullets([
        "**Lines.** \"All lines\" counts physical lines, including blank and comment lines. \"Lines of code\" is SonarQube's ncloc: "
        "lines with at least one character that is neither whitespace nor part of a comment. Both cover every language SonarQube "
        f"analyses, markup included: CSS, HTML, and XML are {ls['2023']:.0f} percent of the 2023 cohort's lines of code, {ls['2024']:.0f} "
        f"percent of 2024's, and {ls['2025']:.0f} percent of 2025's. Every per-KLOC rate divides by this total, so a markup-heavy "
        "repository has a lower rate for a reason unrelated to its code quality.",
        "**Issue types and quality impacts.** Bugs, vulnerabilities, and code smells partition the open issues: in every repository "
        "they add up to the total. SonarQube's quality impacts do not: one issue can affect several qualities, so reliability "
        f"issues include code smells with a reliability impact and are {ratio:.1f} times as many as bugs in the 57 analysed repositories "
        f"({N.rel_total:,} against {N.bugs_total:,}). The two are never added.",
        "**Process medians.** A repository's time to first review is the median over its pull requests that have at least one "
        "review by someone other than the author, excluding bot and AI-agent accounts; time to merge is the median, over its pull "
        "requests merged by the snapshot, of the hours from opening to merging, draft time included. A cohort's value in a table "
        "is the median over repositories of these repository medians.",
        "**Language scope.** SonarQube measures cover the 57 repositories it analysed fully; Python measures cover the 40 with "
        "at least 500 lines of Python; process measures cover all 68. The dead-code rules differ by language (see Dead Code)."])


def stats_section(r, tabs):
    r.h1("Statistical Approach")
    r.p("The question is whether years differ, so every test compares three groups of repositories, one per cohort. "
        "Repository metrics are strongly skewed (a few very large or very active teams), and each year has only 19 to 26 "
        "repositories, so all tests are rank-based or model counts directly; none assumes normal distributions. "
        "Table 3 lists the tests, what each answers, and why it is used. A correction is needed because many metrics "
        "are tested; it is applied as described below.")
    rows = [list(x) for x in tabs[1][1:]]
    rows[5] = ["Could a difference be one of many chance results?", "Holm correction (Holm)",
               "With dozens of tests, a few pass p < 0.05 by chance alone. Holm's step-down method keeps the chance of any "
               "false positive below 5 percent and is never less powerful than Bonferroni. It is applied over the 13 headline "
               f"tests; the exploratory metrics are corrected over all {len(N.tests)} tests."]
    rows += [["Are two languages' repositories different within one language?", "Mann–Whitney U with Cliff's delta",
              "Compares 2023 and 2025 repositories that share a primary language, to separate year from language."],
             ["Does a detector separate AI code from human code?", "AUROC and detection rate at a fixed false-positive rate, "
              "with group-bootstrap intervals",
              "AUROC is the chance that a random AI unit scores higher than a random human unit (0.5 is guessing). The "
              "detection rate at 5 percent false positives says how much AI code is caught when 1 human unit in 20 is "
              "wrongly flagged."]]
    r.table("Statistical Tests Used to Compare Years", ["Question", "Test", "What it does and why it is used"], rows,
            [2200, 2400, 4760], size=15, align=["left", "left", "left"])
    r.p("A metric stands out when its Holm-adjusted Kruskal–Wallis p-value is below 0.05 and its Cliff's delta between 2025 "
        "and 2023 is large (at least 0.474 in absolute value). Moderate evidence means significant after correction but with "
        "a smaller effect, or significant on both the Kruskal–Wallis and trend tests before correction; weak evidence "
        "means only one uncorrected test is significant. Each results section begins by naming the analysis it uses. "
        "The code is scripts/09_cohort_comparison.py, with the method in docs/statistics.md. Tier 2 metrics were chosen "
        "because they stood out, so the Holm correction over 13 tests is optimistic for them; their results describe the "
        "data and are not independent confirmations.")


def headline(r):
    t = N.tests
    r.h1("Headline Metrics")
    r.p("Eleven metrics are reported in full, two of them as pairs (lines of code and all lines; time to first review "
        "and time to merge), which makes 13 tests. Tier 1 metrics are required topics and are reported whether or not "
        "they stand out; tier 2 metrics were chosen because they stand out. Table 4 gives, for each year, the median "
        "with its interquartile range, the mean, the standard deviation, and the skewness, because a median alone hides "
        "spread. The interquartile range (IQR) is the span from the 25th to the 75th percentile, the standard deviation (SD) "
        "measures spread around the mean, and skewness measures lopsidedness: above 1 means a long upper tail, a few "
        "repositories far above the rest. Table 5 gives the tests that compare the years. Metrics marked * are tier 2.")
    rows = []
    for m in HEADLINE:
        cells = []
        for y in YEARS:
            s_ = N.srow(m, y)
            cells.append(f"{N.med_iqr(m, y)}\nmean {num(s_['mean'])}, SD {num(s_.sd)}, skew {num(s_['skew'], 2)}")
        rows.append([mlabel(m)] + cells)
    r.table("Headline Metrics: Median (IQR), Mean, Standard Deviation, and Skewness by Year",
            ["Metric", "2023", "2024", "2025"], rows, [2400, 2320, 2320, 2320], size=15,
            align=["left", "right", "right", "right"],
            note="Each cell: median (interquartile range), then mean, standard deviation, and skewness. Lines and rates: 57 "
                 "fully analysed repositories (19 per year). Time and process measures: 68 repositories. Rates are per "
                 "thousand lines of code (KLOC, non-comment non-blank).")
    rows = []
    for m in HEADLINE:
        x = t.loc[m]
        rows.append([mlabel(m), pval(x.kw_p_holm), pval(x.jt_p), f"{delta(x.delta_2025_vs_2023)} [{delta(x.delta_ci_lo)}, "
                     f"{delta(x.delta_ci_hi)}]", x.pattern.replace("2025 differs from both earlier years", "2025 vs earlier")
                     if isinstance(x.pattern, str) else "–", EVID[x.verdict]])
    r.table("Headline Metrics: Tests Across Years", ["Metric", "Holm p", "Trend p", "Cliff's δ 2025 vs 2023 [95% CI]",
                                                     "Years that differ (Dunn)", "Evidence"], rows,
            [2760, 800, 800, 2000, 1900, 1100], size=15,
            note="Holm p = Kruskal–Wallis p-value adjusted over the 13 headline tests; Trend p = Jonckheere–Terpstra "
                 "permutation p-value (unadjusted). Evidence follows the rule in the Statistical Approach section.")
    n_stand = int((t.verdict == "stands out").sum())
    n_mod = int((t.verdict == "moderate evidence").sum())
    n_rest = len(t) - n_stand - n_mod
    r.p(f"Across all {len(t)} metrics tested, {n_stand} stand out, {n_mod} show moderate evidence, and {n_rest} show weak or no "
        "evidence (Figure 2; every metric is in Appendix B). The dominant pattern is a break in 2025 rather than a steady "
        "trend: for most standing-out metrics, Dunn's test separates 2025 from both earlier years but cannot separate 2023 "
        "from 2024.")
    r.figure("Effect Size of the Change from 2023 to 2025 for Every Metric", FIG / "fig4_effect_sizes.png", 5.4,
             "Dots are Cliff's delta, lines its 95% bootstrap interval. Filled dots stand out. Shaded areas mark large effects.")

    # size
    r.h2("Size: All Lines and Source Lines of Code")
    r.p(f"Analysis: Kruskal–Wallis, Jonckheere–Terpstra, Dunn, and Cliff's delta on per-repository counts; cohort totals are "
        "reported alongside medians.")
    r.p(f"The median 2025 repository has {N.med('sq_lines', 2025)} lines in total and {N.med('sq_ncloc', 2025)} lines of code "
        f"(ncloc: lines that are neither blank nor only comment), about {min(t.loc['sq_ncloc', 'median_2025'] / t.loc['sq_ncloc', 'median_2023'], t.loc['sq_lines', 'median_2025'] / t.loc['sq_lines', 'median_2023']):.1f} "
        f"times the 2023 medians of {N.med('sq_lines', 2023)} and {N.med('sq_ncloc', 2023)} (Table 2). Across the cohort, 2025 "
        f"teams wrote {num(N.total('sq_ncloc', 2025))} lines of code, against {num(N.total('sq_ncloc', 2023))} in 2023 and "
        f"{num(N.total('sq_ncloc', 2024))} in 2024. The median 2025 repository has {N.med('py_sloc', 2025)} source lines of "
        f"Python (Radon SLOC), about {t.loc['py_sloc', 'median_2025'] / t.loc['py_sloc', 'median_2023']:.0f} times 2023's {N.med('py_sloc', 2023)}. Dunn's test cannot separate 2023 from 2024 on lines "
        f"of code ({pe(t.loc['sq_ncloc', 'dunn_2023-2024_p'])}); the jump is in 2025. Commits grew much less than code: "
        f"the median team made {N.med('team_commits', 2025)} commits in 2025 against {N.med('team_commits', 2023)} in 2023, "
        f"a difference that is only moderate after correction (Holm {pe(t.loc['team_commits', 'kw_p_holm'])}). "
        "Lines per repository are listed in Appendix C.")

    # issues
    r.h2("Bugs, Reliability, Security, Issues, and Code Smells")
    r.p("Analysis: Kruskal–Wallis, Jonckheere–Terpstra, and Cliff's delta on per-KLOC rates and on the share of issues at each "
        "severity; negative-binomial rate ratios (count ~ year + offset(log KLOC)) for each issue type; Cochran–Armitage "
        "trend tests for the share of repositories rated D or E. Counts come from open and confirmed SonarQube 26.9 "
        "issues in the 57 fully analysed repositories.")
    r.p("SonarQube reports each issue twice: once under the older type system (bug, vulnerability, code smell, with a "
        "severity from info to blocker) and once under the multi-quality rule model (MQR), which assigns each issue an "
        "impact on reliability, security, or maintainability, rated low to blocker. A bug is a rule that SonarQube is "
        "confident causes wrong behaviour, while a reliability issue includes every rule with some reliability impact, so "
        "there are two to six times as many. Ratings from A to E are set by the most severe open issue of that kind.")
    rows = []
    for m in ("sq_bugs", "sq_software_quality_reliability_issues", "sq_vulnerabilities", "sq_code_smells",
              "sq_violations", "severe_issues", "high_impact_issues", "dead_total"):
        x = N.rates.loc[m]
        rows.append([x.label] + [num(x[f"median_{y}"], 0) for y in YEARS] + [N.rr(m, "2024"), N.rr(m, "2025"), pval(x.lr_p_holm)])
    r.table("Issue Rates by Year: Median Count and Rate Relative to 2023",
            ["Issue type", "2023", "2024", "2025", "Rate ratio 2024 [95% CI]", "Rate ratio 2025 [95% CI]", "Holm p"], rows,
            [2300, 700, 700, 700, 1700, 1700, 700], size=15,
            note="Median count per repository. Rate ratios come from negative-binomial models of each count with an offset "
                 "for log KLOC; a ratio of 0.5 means half as many issues per thousand lines as 2023. Holm p is the "
                 "likelihood-ratio test for any year effect, adjusted across the nine models. Security issues under MQR "
                 "are the vulnerabilities and are not shown separately.")
    rf = N.rates.loc
    r.p("Per thousand lines, 2025 code has fewer issues of most kinds, but a larger share of the issues it has are severe "
        "(Table 6, Figure 3):")
    r.bullets([
        f"**Bugs.** The bug rate in 2025 is {rf['sq_bugs'].rr_2025:.2f} times the 2023 rate (95% CI {rf['sq_bugs'].rr_2025_lo:.2f} to "
        f"{rf['sq_bugs'].rr_2025_hi:.2f}; Holm {pe(rf['sq_bugs'].lr_p_holm)}), and 2024 sits between them "
        f"({rf['sq_bugs'].rr_2024:.2f}). The median repository still has "
        f"{int(min(rf['sq_bugs'][f'median_{y}'] for y in YEARS))} to {int(max(rf['sq_bugs'][f'median_{y}'] for y in YEARS))} bugs in every year.",
        f"**Reliability.** The broader reliability-issue rate falls less ({rf['sq_software_quality_reliability_issues'].rr_2025:.2f} times 2023, "
        f"Holm {pe(rf['sq_software_quality_reliability_issues'].lr_p_holm)}), and the share of repositories rated D or E for "
        f"reliability rises from {N.prop('Reliability rating D or E', 2023):.0f} to {N.prop('Reliability rating D or E', 2024):.0f} to "
        f"{N.prop('Reliability rating D or E', 2025):.0f} percent (trend z = {N.props.loc['Reliability rating D or E', 'ca_z']:.2f}, "
        f"{pe(N.props.loc['Reliability rating D or E', 'ca_p'])}). Bigger codebases are more likely to contain at least one "
        "severe issue, which is all a D or E rating needs, so this rise is consistent with the growth in size.",
        f"**Security.** The vulnerability rate collapses in 2025: {N.med('vulns_per_kloc', 2025)} per thousand lines against "
        f"{N.med('vulns_per_kloc', 2023)} in 2023 (rate ratio {rf['sq_vulnerabilities'].rr_2025:.2f}, Holm p "
        f"{pval(rf['sq_vulnerabilities'].lr_p_holm)}; Cliff's δ = {delta(t.loc['vulns_per_kloc', 'delta_2025_vs_2023'])}, standing out). "
        f"The share of repositories rated D or E for security does not change reliably "
        f"({N.prop('Security rating D or E', 2023):.0f}, {N.prop('Security rating D or E', 2024):.0f}, and "
        f"{N.prop('Security rating D or E', 2025):.0f} percent). Bandit's medium- and high-severity findings per thousand lines of "
        "Python show no difference between years.",
        f"**Issues by severity.** In the median repository the blocker-plus-critical share rises from "
        f"{N.med('severe_share', 2023)} to {N.med('severe_share', 2025)} percent (standing out). Under MQR, high- and "
        f"blocker-impact issues are {rf['high_impact_issues'].rr_2025:.2f} times as frequent per thousand lines as in 2023 "
        f"(95% CI {rf['high_impact_issues'].rr_2025_lo:.2f} to {rf['high_impact_issues'].rr_2025_hi:.2f}; Holm p = "
        f"{pval(rf['high_impact_issues'].lr_p_holm)}). The rule-level breakdown (below) shows why.",
        f"**Code smells.** The code-smell rate falls from {N.med('smells_per_kloc', 2023)} to {N.med('smells_per_kloc', 2025)} per "
        f"thousand lines, but the evidence is weak (rate ratio {rf['sq_code_smells'].rr_2025:.2f}, CI "
        f"{rf['sq_code_smells'].rr_2025_lo:.2f} to {rf['sq_code_smells'].rr_2025_hi:.2f}); the MQR maintainability rate behaves the same way."])
    sev = N.rules[(N.rules.group == "severe") & (N.rules.cohort_year == 2025)].sort_values("count", ascending=False)
    two = sev.head(2)
    r.p(f"Sub-categories (Table 7) show where the change is. Major-severity bugs and major, critical, and minor vulnerabilities fall; "
        f"critical-severity code smells rise from {N.subcat.loc['code_smell_critical', 'median_per_kloc_2023']:.2f} to "
        f"{N.subcat.loc['code_smell_critical', 'median_per_kloc_2025']:.2f} per thousand lines, and high-impact maintainability issues from "
        f"{N.subcat.loc['maintainability_high', 'median_per_kloc_2023']:.2f} to {N.subcat.loc['maintainability_high', 'median_per_kloc_2025']:.2f}. "
        f"Two Python rules account for {two['share_pct'].sum():.1f} percent of 2025's blocker and critical issues: "
        f"{two.iloc[0].rule} ({two.iloc[0].rule_name.lower()}; {two.iloc[0].share_pct:.1f} percent) and {two.iloc[1].rule} "
        f"({two.iloc[1].rule_name.lower()}; {two.iloc[1].share_pct:.1f} percent). Both are maintainability rules about code structure, and "
        f"{N.prop('Contains Python', 2025):.0f} percent of 2025 repositories contain Python (against {N.prop('Contains Python', 2023):.0f} percent in 2023), so "
        "part of the rise in severe share may be a language effect. Within Python alone the share still rises (Table 9), but "
        "with only five 2023 repositories that comparison is weak.")
    rows = []
    sc = N.subcat
    for key, lab in (("bug_major", "Bugs, major"), ("bug_minor", "Bugs, minor"), ("bug_critical", "Bugs, critical"),
                     ("vulnerability_major", "Vulnerabilities, major"), ("vulnerability_critical", "Vulnerabilities, critical"),
                     ("vulnerability_minor", "Vulnerabilities, minor"), ("code_smell_major", "Code smells, major"),
                     ("code_smell_minor", "Code smells, minor"), ("code_smell_critical", "Code smells, critical"),
                     ("reliability_high", "Reliability impact, high"), ("reliability_medium", "Reliability impact, medium"),
                     ("reliability_low", "Reliability impact, low"), ("maintainability_high", "Maintainability impact, high"),
                     ("maintainability_medium", "Maintainability impact, medium"), ("maintainability_low", "Maintainability impact, low")):
        x = sc.loc[key]
        rows.append([lab] + [f"{x[f'median_per_kloc_{y}']:.2f}" for y in YEARS] + [pval(x.kw_p_holm), delta(x.delta_2025_vs_2023)])
    r.table("Issue Sub-Categories: Median per KLOC by Year", ["Sub-category", "2023", "2024", "2025", "Holm p", "Cliff's δ"], rows,
            [3560, 1000, 1000, 1000, 1400, 1400], size=15,
            note="Severity is SonarQube's classic severity (blocker > critical > major > minor > info); impact is its MQR "
                 "rating (blocker > high > medium > low). Holm p is over the 50 sub-categories in results/cohort_issue_subcategories.csv. "
                 "Blocker and info rows are zero in the median repository and are in that file.")
    r.figure("Issue Sub-Categories by Year", FIG / "fig5_issue_breakdown.png", 5.2,
             "Top: median per thousand lines of code, with interquartile range and individual repositories. Bottom: severity "
             "mix of all open issues pooled over each cohort, and the distribution of reliability and security ratings. "
             "57 fully analysed repositories.")

    # dead code
    r.h2("Dead Code")
    r.p("Analysis: Kruskal–Wallis, Jonckheere–Terpstra, Dunn, and Cliff's delta on dead-code issues per thousand lines, "
        "with a negative-binomial rate ratio; the Python-only vulture measure is reported alongside.")
    dd = N.dead
    ds = N.dead_sens
    r.p("We count dead code as SonarQube issues on the rules for unused local variables, unused assignments (dead stores), "
        "unnecessary imports, unreachable code, and unused private members and other unused declarations (the list is in "
        "config/dead_code_rules.csv, each key checked against the server), divided by thousand lines of code. Commented-out code "
        "and unused function parameters are reported separately because the JavaScript and TypeScript profiles leave them off. "
        "The rules do not cover the languages equally, which we found in the definitions audit: no rule for unused imports is "
        "active for Python (python:S1128 exists on the server but is in no quality profile), and there is no TypeScript rule for "
        "unused local variables. Python is therefore also measured with vulture (confidence of at least 60 percent; unused "
        "imports, variables, functions, classes, and attributes across the whole project; Seipp).")
    r.p(f"Dead-code issues per thousand lines fall from {N.med('dead_per_kloc', 2023)} to {N.med('dead_per_kloc', 2024)} to "
        f"{N.med('dead_per_kloc', 2025)} (Holm {pe(t.loc['dead_per_kloc', 'kw_p_holm'])}; Cliff's δ = "
        f"{delta(t.loc['dead_per_kloc', 'delta_2025_vs_2023'])}; rate ratio {N.rr('dead_total')}), so it stands out. Because 2025 is "
        f"mostly Python, part of this fall could be missing detection. Unnecessary imports are the largest concept in 2023 and 2024 "
        f"({int(ds.loc['unused imports', 'total_2023'])} and {int(ds.loc['unused imports', 'total_2024'])} issues) and nearly absent in "
        f"2025 ({int(ds.loc['unused imports', 'total_2025'])}). Without them the fall remains: "
        f"{num(ds.loc['without unused imports', 'median_per_kloc_2023'])}, {num(ds.loc['without unused imports', 'median_per_kloc_2024'])}, "
        f"and {num(ds.loc['without unused imports', 'median_per_kloc_2025'])} per thousand lines (uncorrected "
        f"{pe(ds.loc['without unused imports', 'kruskal_p_uncorrected'])}), driven by dead stores "
        f"({int(ds.loc['unused assignments stores', 'total_2023'])}, {int(ds.loc['unused assignments stores', 'total_2024'])}, "
        f"{int(ds.loc['unused assignments stores', 'total_2025'])} issues), which Python's profile does report. "
        f"Vulture, on the {int(t.loc['vulture_per_kloc', 'n_2023'] + t.loc['vulture_per_kloc', 'n_2024'] + t.loc['vulture_per_kloc', 'n_2025'])} "
        f"Python repositories, shows the same fall ({N.med('vulture_per_kloc', 2023)}, {N.med('vulture_per_kloc', 2024)}, "
        f"{N.med('vulture_per_kloc', 2025)} items per Python KLOC). Commented-out code does not differ between years "
        f"(Holm {pe(t.loc['commented_out_per_kloc', 'kw_p_holm'])}). The measure counts what the rules can see: code "
        "that is exported but never imported is invisible to SonarQube, and vulture can flag names used only through "
        "decorators or reflection. Dead code per line is lowest in the cohort that wrote the most code.")

    # complexity
    r.h2("Complexity")
    r.p("Analysis: the same four tests on SonarQube cyclomatic complexity per thousand lines, with cognitive complexity and the "
        "Radon measures as support. Size-adjusted versions are used because total complexity grows with code size.")
    r.p(f"Complexity grows faster than size. Cyclomatic complexity per thousand lines rises every year ({N.med('cx_per_kloc', 2023)}, "
        f"{N.med('cx_per_kloc', 2024)}, {N.med('cx_per_kloc', 2025)}; Holm {pe(t.loc['cx_per_kloc', 'kw_p_holm'])}) and cognitive "
        f"complexity per thousand lines nearly triples ({N.med('cog_per_kloc', 2023)}, {N.med('cog_per_kloc', 2024)}, "
        f"{N.med('cog_per_kloc', 2025)}). Complexity per function is flat from 2023 to 2024 "
        f"({N.med('sq_complexity_per_function', 2023)}, {N.med('sq_complexity_per_function', 2024)}) and then rises "
        f"({N.med('sq_complexity_per_function', 2025)}). In Python, the median function or class has a cyclomatic complexity of "
        f"{N.med('py_cc_avg', 2025)} in 2025 against {N.med('py_cc_avg', 2023)} in 2023 (McCabe), and the Radon maintainability "
        f"index falls ({N.med('py_mi_avg', 2023)}, {N.med('py_mi_avg', 2024)}, {N.med('py_mi_avg', 2025)}) while the Pylint score "
        f"rises ({N.med('py_pylint', 2023)} to {N.med('py_pylint', 2025)}). Duplication and the technical debt ratio show no "
        "reliable difference.")

    # review
    r.h2("Time to Review and Time to Merge")
    r.p("Analysis: Kruskal–Wallis, Jonckheere–Terpstra, Dunn, and Cliff's delta on each repository's median time, so that one "
        "team with many pull requests does not dominate its year.")
    r.p(f"Review stayed fast in every year: the median repository's median time to first review is {N.med('first_review_h', 2023)}, "
        f"{N.med('first_review_h', 2024)}, and {N.med('first_review_h', 2025)} hours, and the year differences are not significant "
        f"(Holm {pe(t.loc['first_review_h', 'kw_p_holm'])}). Merging became slower after 2023 ({N.med('ttm_median_h', 2023)}, "
        f"{N.med('ttm_median_h', 2024)}, {N.med('ttm_median_h', 2025)} hours): Dunn's test separates 2023 from both later years, "
        f"and the Kruskal–Wallis p-value is {pval(t.loc['ttm_median_h', 'kw_p_holm'])} after Holm correction over the 13 headline "
        f"tests but {pval(t.loc['ttm_median_h', 'kw_p_holm_all'])} over all {len(t)} tests, so the evidence is moderate. The share of "
        f"merged pull requests reviewed by another person rises from {N.med('reviewed_pct', 2023)} to {N.med('reviewed_pct', 2025)} "
        "percent (moderate evidence). Figure 4 shows the spread between repositories.")
    r.figure("Time to First Review and Time to Merge by Year", FIG / "fig7_review_merge.png", 5.0,
             "Each dot is one repository's median (or 75th percentile); log scale.")

    # process
    r.h2("Team Process and Collaboration")
    r.p("Analysis: the same four tests on process metrics from all 68 repositories, measured from GitHub logs as in earlier "
        "work on student teams (Gitinabard et al.).")
    r.p(f"Teams opened more pull requests per week ({N.med('prs_per_week', 2023)}, {N.med('prs_per_week', 2024)}, "
        f"{N.med('prs_per_week', 2025)}; Holm {pe(t.loc['prs_per_week', 'kw_p_holm'])}), and pull requests were less often joint work: "
        f"the share with commits from more than one person fell from {N.med('multi_author_prs_pct', 2023)} to "
        f"{N.med('multi_author_prs_pct', 2024)} to {N.med('multi_author_prs_pct', 2025)} percent, a change that had already "
        "happened by 2024. Among exploratory process measures, type-prefixed branch names (feature/, fix-) became common "
        f"({N.med('prefixed_branches_pct', 2023)}, {N.med('prefixed_branches_pct', 2024)}, {N.med('prefixed_branches_pct', 2025)} "
        f"percent) and contributors rose (median {N.med('contributors', 2023, 0)}, {N.med('contributors', 2024, 0)}, "
        f"{N.med('contributors', 2025, 0)}), partly because of a course-staff account that made one commit in 13 of the 20 "
        "repositories from 2025. Pull request size, review rounds, comments per pull request, merge commits, and review "
        "network density do not differ between years: review is nearly universal and shared across the team in every cohort.")


def pa(metric, cohort, col, group="all repositories"):
    d = N.preai
    return d[(d.group == group) & (d.metric == metric) & (d.cohort == cohort)].iloc[0][col]


def preai_section(r):
    L = N.preai_lang
    r.h1("Comparison with Pre-2022 Public Repositories")
    r.p("Analysis: Mann–Whitney U with Cliff's delta between each cohort and the pre-2022 repositories, Holm-adjusted over the "
        "ten measures and three cohorts, for all repositories and within language groups. Descriptive: the pre-2022 repositories "
        "are not a cohort, so a difference mixes time, course, team size, size of project, and language.")
    r.p(f"Dr. Hui's grader asked for the analysis to be extended to code from before AI assistants. We scanned the "
        f"{int(L.loc['pre-2022 public', 'repositories'])} public student-style repositories used as human code in the AI-detection benchmark "
        "(created 2018 to 2021, last pushed before June 2022, so no coding assistant could have written them) with the same SonarQube "
        "26.9 server, exclusions, and quality profile as the cohorts, and computed the same per-KLOC measures. Their median size is "
        f"{num(L.loc['pre-2022 public', 'median_ncloc'])} lines of code, against {num(L.loc['2023', 'median_ncloc'])}, "
        f"{num(L.loc['2024', 'median_ncloc'])}, and {num(L.loc['2025', 'median_ncloc'])} for the three cohorts (Cliff's δ "
        f"{delta(pa('sq_ncloc', 2023, 'cliffs_delta_cohort_vs_preai'))} to {delta(pa('sq_ncloc', 2025, 'cliffs_delta_cohort_vs_preai'))}), "
        "so size is the largest difference and every per-KLOC comparison below is also a comparison of small and large projects.")
    rows = []
    for m, lab in (("sq_ncloc", "Lines of code (ncloc)"), ("bugs_per_kloc", "Bugs per KLOC"),
                   ("rel_issues_per_kloc", "Reliability issues per KLOC"), ("vulns_per_kloc", "Vulnerabilities per KLOC"),
                   ("smells_per_kloc", "Code smells per KLOC"), ("dead_per_kloc", "Dead-code issues per KLOC"),
                   ("severe_share", "Blocker + critical share of issues (%)"), ("cx_per_kloc", "Cyclomatic complexity per KLOC"),
                   ("sq_comment_lines_density", "Comment density (%)"), ("sq_duplicated_lines_density", "Duplicated lines (%)")):
        rows.append([lab, num(pa(m, 2025, "median_preai"))] + [num(pa(m, y, "median_cohort")) for y in YEARS] +
                    [f"{delta(pa(m, y, 'cliffs_delta_cohort_vs_preai'))} ({pval(pa(m, y, 'p_holm'))})" for y in YEARS])
    r.table("Pre-2022 Public Repositories and the Three Cohorts: Median per Repository",
            ["Measure", "Pre-2022", "2023", "2024", "2025", "δ 2023 (Holm p)", "δ 2024 (Holm p)", "δ 2025 (Holm p)"], rows,
            [2300, 800, 800, 800, 800, 1300, 1300, 1260], size=14, align=["left"] + ["right"] * 7,
            note="Pre-2022: 47 public repositories. Cohorts: the 57 fully analysed repositories (19 per year). δ = Cliff's delta, "
                 "cohort against pre-2022 (positive: the cohort is higher); Holm p over 30 comparisons. Medians are per repository.")
    r.figure("Code Measures of the Pre-2022 Repositories Next to the Three Cohorts", FIG / "fig10_preai.png", 6.2,
             "Bars show medians, whiskers the interquartile range, dots individual repositories (the vertical axis is cut at "
             "the 97th percentile).")
    r.p(f"The pre-2022 repositories look like the 2023 and 2024 cohorts, not like 2025. Their medians for bugs "
        f"({num(pa('bugs_per_kloc', 2025, 'median_preai'))}), code smells ({num(pa('smells_per_kloc', 2025, 'median_preai'))}), "
        f"vulnerabilities ({num(pa('vulns_per_kloc', 2025, 'median_preai'))}), and complexity "
        f"({num(pa('cx_per_kloc', 2025, 'median_preai'))} per KLOC) lie within or next to the range of 2023 and 2024, and no "
        "measure differs between them and 2023 or 2024 after correction except size and duplication (the 2023 cohort duplicates more code, "
        f"Holm {pval(pa('sq_duplicated_lines_density', 2023, 'p_holm'))}). 2025 departs from them in two measures: its share of severe issues "
        f"is higher ({num(pa('severe_share', 2025, 'median_cohort'))} against {num(pa('severe_share', 2025, 'median_preai'))} percent; "
        f"δ = {delta(pa('severe_share', 2025, 'cliffs_delta_cohort_vs_preai'))}, Holm {pval(pa('severe_share', 2025, 'p_holm'))}) and so is "
        f"its complexity per line (δ = {delta(pa('cx_per_kloc', 2025, 'cliffs_delta_cohort_vs_preai'))}, Holm "
        f"{pval(pa('cx_per_kloc', 2025, 'p_holm'))}). The fall in bugs, vulnerabilities, and smells in 2025 is not a return to a "
        "pre-AI level but a move below it, although none of those three differs from the pre-2022 repositories after correction.")
    g = "Python-dominant (>= 50% of ncloc)"
    j = "JavaScript/TypeScript-dominant (>= 50% of ncloc)"
    r.p(f"Language and size confound this. Within language groups, the {int(L.loc['pre-2022 public', 'repos_js_ts_dominant'])} pre-2022 "
        f"repositories that are mostly JavaScript or TypeScript against the {int(pa('bugs_per_kloc', 2023, 'n_cohort', j)) + int(pa('bugs_per_kloc', 2024, 'n_cohort', j))} "
        "such repositories of 2023 and 2024 differ in size (ncloc δ above 0.8) and, before correction only, in dead code (higher in the cohorts), duplication, and complexity in 2024. "
        f"Against the {int(pa('bugs_per_kloc', 2025, 'n_preai', g))} pre-2022 repositories that are mostly Python, 2025 has lower code-smell, "
        f"dead-code, and comment-density rates (Holm {pval(pa('smells_per_kloc', 2025, 'p_holm', g))}, "
        f"{pval(pa('dead_per_kloc', 2025, 'p_holm', g))}, {pval(pa('sq_comment_lines_density', 2025, 'p_holm', g))}); but those Python "
        f"repositories have a median of {num(pa('sq_ncloc', 2025, 'median_preai', g))} lines of code against "
        f"{num(pa('sq_ncloc', 2025, 'median_cohort', g))}, and the pre-2022 Python projects are very small, so we do "
        "not read this as an effect of AI. What the comparison supports is narrower: before AI assistants, student-style projects of this kind "
        "had issue rates like those of 2023 and 2024, so the 2025 differences are a change from both, and not a recovery of an earlier "
        "state. It does not show what caused the change.")


def tech_stack(r):
    r.h1("Tech Stack and Language Confound")
    r.p("Analysis: languages come from GitHub's byte counts for all 68 repositories; frameworks, databases, and tooling come "
        "from dependency manifests (package.json, requirements files, pyproject.toml, .csproj, pubspec.yaml, Dockerfiles, "
        "and workflow files) read at each snapshot commit from the local clones by scripts/01b_tech_stack.py. The share of "
        "repositories containing Python is tested with the Cochran–Armitage trend test.")
    tp = N.tech_pct
    cp = N.props.loc["Contains Python"]
    r.p(f"Every 2025 repository contains Python, against {cp.pct_2023:.0f} percent in 2023 and {cp.pct_2024:.0f} percent in 2024 "
        f"(trend z = {cp.ca_z:.2f}, {pe(cp.ca_p)}, not significant after Holm correction across the six yes/no properties "
        f"tested, {pe(cp.ca_p_holm)}). The 2025 cohort converged on one stack: React ({tp('React', 2025):.0f} percent of "
        f"repositories), FastAPI ({tp('FastAPI', 2025):.0f} percent, against {tp('FastAPI', 2023):.0f} percent in 2023), "
        f"pytest ({tp('pytest', 2025):.0f} percent, against {tp('pytest', 2023):.0f}), Docker ({tp('Docker', 2025):.0f}), Vite "
        f"({tp('Vite', 2025):.0f}), SQLAlchemy ({tp('SQLAlchemy', 2025):.0f}), and an Electron desktop app in "
        f"{tp('Electron', 2025):.0f} percent. The 2023 projects were more varied: Django ({tp('Django', 2023):.0f} percent), MySQL "
        f"({tp('MySQL', 2023):.0f}), Bootstrap ({tp('Bootstrap', 2023):.0f}), Cypress ({tp('Cypress', 2023):.0f}), Prisma "
        f"({tp('Prisma', 2023):.0f}), and Webpack ({tp('Webpack', 2023):.0f}) rarely or never appear in 2025. Language-model SDKs "
        f"appear in every year (OpenAI in {tp('OpenAI SDK', 2023):.0f}, {tp('OpenAI SDK', 2024):.0f}, and {tp('OpenAI SDK', 2025):.0f} "
        f"percent of repositories; Google Gen AI in {tp('Google Gen AI', 2025):.0f} percent in 2025). Percentages use all "
        "repositories of the year as the denominator (22, 26, and 20). Figure 5 shows languages by their share of a repository's "
        f"code (at least 5 percent counts as used), so its Python bars ({N.lang_pct('Python', 2023):.0f}, {N.lang_pct('Python', 2024):.0f}, and {N.lang_pct('Python', 2025):.0f} percent) differ from the share of "
        "repositories with at least 500 lines of Python given above; Figure 6 shows the frameworks.")
    r.figure("Share of Repositories Using Each Language, by Year", FIG / "fig2_languages.png", 4.8,
             "Languages shown are those used by at least 9 percent of repositories in some year.")
    r.h2("Language Confound")
    r.p("The shift in stack matters for every code metric: a cohort that writes most of its code in Python with one framework "
        "will differ from earlier cohorts for reasons unrelated to skill or tools. Primary languages are almost disjoint by "
        "year (Table 8), so year and language cannot be separated statistically. Table 9 compares 2023 and 2025 inside "
        "Python alone (5 and 19 repositories), the only language with enough repositories in both years.")
    lc = N.lang_counts
    sub = lc[lc.subset == "fully analysed by SonarQube"]
    rows = [[x.primary_language, str(x["2023"]), str(x["2024"]), str(x["2025"])] for _, x in sub.iterrows()]
    r.table("Primary Language of the Fully Analysed Repositories", ["Primary language", "2023", "2024", "2025"], rows,
            [3360, 2000, 2000, 2000], note="Primary language is the largest language by GitHub bytes, excluding markup, notebooks "
                                          "and shell. 19 repositories per year.")
    rows = []
    for _, x in N.lang_stratum.iterrows():
        rows.append([SHORT.get(x.metric, x.metric), num(x.median_2023), num(x.median_2025), delta(x.cliffs_delta), pval(x.mannwhitney_p)])
    r.table("Python Repositories Only: 2023 (n = 5) Against 2025 (n = 19)", ["Metric", "Median 2023", "Median 2025",
                                                                           "Cliff's δ", "Mann–Whitney p"], rows,
            [3560, 1400, 1400, 1400, 1600], note="Uncorrected p-values; five 2023 repositories can only detect large "
                                                 "differences. Bugs, vulnerabilities, and complexity differ between the years "
                                                 "even within Python; code smells and dead code do not.")
    r.p("Inside Python, bugs, vulnerabilities, and complexity per line still differ between 2023 and 2025, so those changes "
        "are not only a language effect. Code smells and dead code differ less within Python than across all repositories, "
        "so part of their fall reflects the move to Python. Every result in this report should be read as a statement about "
        "cohorts that differ in language, stack, and course guidance together.")
    r.figure("Frameworks and Tooling by Year", FIG / "fig3_frameworks.png", 4.4,
             "Technologies found in at least three repositories in some year. A technology counts when it appears in a "
             "dependency manifest at the snapshot commit.")


# ------------------------------------------------------------------ AI
DEC = {"GPTSniffer": "Not run (time); recipe not used", "DetectCodeGPT": "Not run: needs many perturbed copies per unit",
       "Fast-DetectGPT": "Run (analytic form, no perturbation)", "Binoculars": "Run and tested here",
       "Stylometry": "Run (trained on our benchmark)", "DroidDetect": "Run (Large, binary) and tested here"}


def ai_section(r, tabs, C):
    A = N.acc
    d = N.det
    r.h1("AI-Assisted Development")
    r.h2("Definition and Traces")
    r.p("Analysis: counts of repositories with each trace, and a Cochran–Armitage test for a trend in the share of repositories "
        "with any trace.")
    pr = N.props.loc["Any AI trace"]
    traced = int(N.ai_signals.ai_traced_commits.sum())
    mx = N.ai_signals.ai_traced_pct.max()
    r.p("We define AI-assisted development as code, commits, branches, or reviews produced with an AI coding tool, such as GitHub "
        "Copilot, Claude, Codex, or Cursor. Building AI features into a product does not count. Deliverable 1 counted the "
        "traces such tools leave: co-author trailers, commits by agent accounts, branches named by agents, explicit attribution "
        f"in commit messages, agent configuration files, and reviews by AI reviewer accounts. {int(pr.count_2023)} of "
        f"{int(pr.n_2023)} repositories from 2023 have a trace, {int(pr.count_2024)} of {int(pr.n_2024)} from 2024, and "
        f"{int(pr.count_2025)} of {int(pr.n_2025)} from 2025 (Cochran–Armitage z = {pr.ca_z:.1f}, Holm {pe(pr.ca_p_holm)}). The "
        f"{traced} traced commits (all in 2025) are never more than {mx:.1f} percent of a repository's commits. Traces are a lower "
        "bound: autocomplete, chat, and pasted code leave none. To measure how much of the code itself is AI-generated, a "
        "content-based detector is needed.")
    r.h2("Existing Detectors and Their Accuracy")
    r.p("Analysis: a review of AI-code detectors with published accuracy, cross-referenced against independent evaluations, to "
        "decide which can be adopted.")
    rows = []
    for row in tabs[5][1:]:
        row = list(row)
        row[3] = (row[3].replace("57 weighted F1", "weighted F1 0.57").replace("68–77 weighted F1", "weighted F1 0.68–0.77")
                  .replace("91.6 F1", "F1 0.916").replace("0.48 recall", "recall 0.48").replace("0.10 recall", "recall 0.10"))
        for k, v in DEC.items():
            if row[0].startswith(k):
                row[4] = v
        rows.append(row)
    r.table("AI-Code Detectors: Published Accuracy, Independent Checks, and What We Ran",
            ["Detector", "How it works", "Published accuracy on code", "Independent evaluation", "What we did"], rows,
            [1500, 1900, 1900, 2200, 1860], size=14, align=["left"] * 5,
            note="AUROC = area under the ROC curve; F1 = harmonic mean of precision and recall. \"Disguised\" code was "
                 "rewritten to evade detection.")
    r.p("Table 10 cross-references these studies. They give two findings that shape our tool. First, no detector is accurate on code unlike "
        "its training data: Suh et al. found every detector, including fine-tuned ones, fell to about 50 percent accuracy across "
        "datasets. Published numbers are therefore only a reason to try a detector, and accuracy has to be measured on code like "
        "ours. Second, the detectors fail in different ways: zero-shot methods weaken on high-temperature or rewritten code, "
        "while trained classifiers weaken on unseen generators. We therefore combine detectors and test the combination.")
    r.h2("Our Detection Tool and Benchmark")
    r.p("Analysis: detectors scored on a benchmark with known labels, combined by logistic regression, and checked against two "
        "kinds of real AI code before any estimate is made.")
    r.p("scripts/10_ai_detect.py and the ai_detect package implement the tool in five stages (Table 11) and run on one laptop. "
        "Three choices were fixed before any result was seen and were not changed afterwards: DroidDetect's Large binary "
        "model (Orel et al.); Binoculars with Qwen2.5-Coder 1.5B as observer and its instruct version as performer (Binyuan "
        "Hui et al.), whose single pass also yields log-likelihood, log-rank, entropy, and Fast-DetectGPT scores; and a "
        "stylometric gradient-boosting model. DetectCodeGPT and a fine-tuned code classifier were designed but not run, for "
        "time. A detector may be used for the year comparison only if it passes the validation gate: the lower end of its "
        "AUROC interval on the benchmark test split above 0.75, at least half of AI units detected at a 5 percent false-positive "
        "rate, and, on real AI-traced student code, an AUROC interval lower end above 0.6.")
    stages = [["1. Units", "Splits each snapshot into Python functions (ast) and 40-line windows for other languages, read with "
                            "git show at the snapshot commit, excluding vendored, generated, and lock files. Text is "
                            "de-indented before scoring so that indentation cannot separate human from model output."],
              ["2. Benchmark", f"Human units from {C['bench_repos']} public repositories that are not from the course, keeping only "
                               "units whose every line was authored before 21 June 2022, when GitHub Copilot became generally "
                               f"available (git blame). For each human unit, one of {C['gens']} local language models (Qwen2.5-Coder 7B "
                               "and Llama 3.2 3B, both quantised) writes a counterpart by reimplementing it from its signature, "
                               "completing it from its first quarter, or refining it. Splits keep a unit and its counterpart together."],
              ["3. Score", "Stylometric model; Binoculars pair (log-likelihood, log-rank, entropy, Fast-DetectGPT, Binoculars); "
                           "DroidDetect. About 3 units per second for the zero-shot pair on the laptop's GPU."],
              ["4. Validate", "Combines detectors with logistic regression fitted on the validation split, sets the threshold "
                              "that flags 5 percent of human units, and reports AUROC and detection rate with bootstrap "
                              "intervals on the test split, on real AI code, on AI-traced student code, and the false-positive "
                              "rate on held-out pre-2022 human code. Applies the gate."],
              ["5. Estimate", "Flags units, weights by lines, and corrects the flagged share for false positives and misses "
                              "with the Rogan–Gladen estimator (Rogan and Gladen), with intervals that include the uncertainty "
                              "in the detection rates. Compares years with the tests of Table 3."]]
    r.table("Stages of the AI-Detection Tool", ["Stage", "What it does"], stages, [1600, 7760], size=15, align=["left", "left"])
    r.p(f"The benchmark has {C['bench']:,} units: {C['bench'] - C['bench_ai']:,} human and {C['bench_ai']:,} AI, split 60/20/20 "
        f"into training, validation, and test ({C['bench_test']} test units). Three further sets are used only for checking. "
        f"Real AI code: {C['wild']} units from the AIDev dataset (Li et al.; see also Watanabe et al.), taken from commits written by the coding agents' "
        "own accounts (Copilot, Cursor, Devin, and Jules) in permissively licensed Python, JavaScript, and TypeScript "
        f"repositories. False-positive control: {C['control']} further human units from {C['control_repos']} of the same pre-2022 repositories, not in "
        f"the benchmark (none of its units or texts appear there). Student code: {C['sample']:,} units sampled from {C['sample_repos']} of the 68 repositories "
        f"(at most 120 random units per repository, test files excluded) plus extra units whose lines come mostly from AI-traced "
        f"commits. Only {C['traced_units']} such units exist and {C['traced_in_sample']} of them are non-test units in the scored "
        f"sample ({C['traced_random']} drawn at random, the rest added), so the in-repository check has {C['traced_in_sample']} positives and little power. Labels come only from authorship dates and generation: an early test that labelled 2023 code "
        "as human and 2025 code as AI let a stylometric model reach an AUROC of 0.97 from differences in team style alone, "
        "which is why cohort labels are never used for training.")

    r.h2("Validation Results")
    names = {"stylometric": "Stylometric", "loglik": "Log-likelihood", "logrank": "Log-rank", "entropy": "Entropy",
             "fast_detectgpt": "Fast-DetectGPT", "binoculars": "Binoculars", "droid": "DroidDetect", "ensemble": "Ensemble"}
    rows = []
    for k, lab in names.items():
        g = N.gate.loc[k]
        rows.append([lab, f"{g.auroc:.2f} [{d(k, 'all', 'auroc_lo'):.2f}, {d(k, 'all', 'auroc_hi'):.2f}]",
                     pct(g.tpr_at_5pct_fpr), f"{d(k, 'real AI (AIDev) vs test human', 'auroc'):.2f}",
                     f"{g.traced_auroc:.2f} [{g.traced_auroc_lo:.2f}, {d(k, 'in-repo traced vs rest', 'auroc_hi'):.2f}]",
                     pct(d(k, 'external human control (false-positive rate)', 'fpr'), 1), "Pass" if g.passed else "Fail"])
    r.table("Validation of Each Detector Against the Pre-Specified Gate",
            ["Detector", "Benchmark AUROC [95% CI]", "Detected at 5% FP (%)", "Real AI AUROC", "AI-traced AUROC [95% CI]",
             "False positives on control (%)", "Gate"], rows, [1500, 1700, 1100, 1000, 1700, 1360, 1000], size=15,
            note=f"Benchmark: {C['bench_test']} test units. Real AI: {C['wild']} AIDev units against the test human units. "
                 f"AI-traced: {C['traced_in_sample']} traced student units against the other sampled units of the same repositories. "
                 f"Control: {C['control']} held-out pre-2022 human units at each detector's own threshold.")
    r.figure("AUROC of Each Detector on the Three Validation Checks", FIG / "fig8_ai_validation.png", 6.3,
             "Dots are AUROC, lines the 95% bootstrap interval; the dotted line is chance (0.5) and the orange line the gate. "
             "Filled dots pass the gate for that check.")
    ens = "ensemble"
    r.p(f"Table 12 and Figure 7 give the results. No detector passed the gate, and the ensemble did not pass either. On the benchmark test split the ensemble reaches an AUROC of "
        f"{d(ens, 'all', 'auroc'):.2f} (95% CI {d(ens, 'all', 'auroc_lo'):.2f} to {d(ens, 'all', 'auroc_hi'):.2f}), which clears the "
        f"0.75 bar, but it detects {pct(N.gate.loc[ens, 'tpr_at_5pct_fpr'], 1)} percent of AI units at 5 percent false positives, just "
        f"under the required 50 percent, and the stylometric model alone does as well ({N.gate.loc['stylometric', 'auroc']:.2f}), so "
        f"combining adds little. (Three detection rates appear in this report: {pct(N.gate.loc[ens, 'tpr_at_5pct_fpr'], 1)} percent is the share of AI "
        f"units caught when the threshold flags exactly 5 percent of the test human units, which is what the gate uses; "
        f"{pct(d(ens, 'all', 'thr_tpr'), 0)} percent is the share caught at the ensemble's own operating threshold, which was set on the "
        f"validation split; and the Rogan–Gladen correction below uses the validation-split rates, {pct(E.tpr)} and {pct(E.fpr)} percent.) "
        f"The pre-trained detectors do much worse than their published scores: Binoculars and "
        f"Fast-DetectGPT reach {N.gate.loc['binoculars', 'auroc']:.2f} and {N.gate.loc['fast_detectgpt', 'auroc']:.2f}, DroidDetect "
        f"{N.gate.loc['droid', 'auroc']:.2f} (published weighted F1 of 0.95 to 0.97 on its own data). This is the pattern Suh et al. "
        "predicted for detectors applied to unfamiliar data.")
    r.p(f"The benchmark also favours the detectors in a way we found only in review. Human units outside Python are 40-line "
        f"windows cut from the middle of files, while the model counterparts are complete code: {pct(C['unb_h'])} percent of the human "
        f"units have unbalanced braces against {pct(C['unb_a'])} percent of the AI units, and {pct(C['w40_h'])} percent of the human units "
        f"are exactly 40 lines against {pct(C['w40_a'])} percent. Brace balance alone separates the classes with an AUROC of "
        f"{C['unb_auroc']:.2f} on the JavaScript and TypeScript test units, with no language model involved. Python units are whole "
        f"functions on both sides and are the cleaner comparison: the ensemble's AUROC there is {d(ens, 'lang=python', 'auroc'):.2f} "
        f"({d(ens, 'lang=python', 'auroc_lo'):.2f} to {d(ens, 'lang=python', 'auroc_hi'):.2f}) and the stylometric model's is "
        f"{d('stylometric', 'lang=python', 'auroc'):.2f}. The benchmark AUROC is therefore partly an artefact of how the units were cut, "
        "and it overstates what the detectors can do.")
    r.p(f"The two checks on real code are worse. On real agent-written code from AIDev the ensemble's AUROC is "
        f"{d(ens, 'real AI (AIDev) vs test human', 'auroc'):.2f} (95% CI {d(ens, 'real AI (AIDev) vs test human', 'auroc_lo'):.2f} to "
        f"{d(ens, 'real AI (AIDev) vs test human', 'auroc_hi'):.2f}), and at its threshold it detects "
        f"{pct(d(ens, 'real AI (AIDev) vs test human', 'thr_tpr'), 1)} percent of real AI units, against "
        f"{pct(d(ens, 'all', 'thr_tpr'), 0)} percent of benchmark units. Log-likelihood, log-rank, and entropy score real agent code as "
        f"more human than human code (AUROC {min(d(k, 'real AI (AIDev) vs test human', 'auroc') for k in ('loglik', 'logrank', 'entropy')):.2f} to "
        f"{max(d(k, 'real AI (AIDev) vs test human', 'auroc') for k in ('loglik', 'logrank', 'entropy')):.2f}). On the {C['traced_in_sample']} AI-traced student units the ensemble's AUROC is "
        f"{N.gate.loc[ens, 'traced_auroc']:.2f}, below chance, with an interval from {N.gate.loc[ens, 'traced_auroc_lo']:.2f} to "
        f"{d(ens, 'in-repo traced vs rest', 'auroc_hi'):.2f}; only the three simplest zero-shot scores pass that check "
        f"(AUROC {N.gate.loc['loglik', 'traced_auroc']:.2f} to {N.gate.loc['entropy', 'traced_auroc']:.2f}) and they fail the benchmark check. "
        "Two explanations are plausible and neither is tested beyond the artefact above: the benchmark's AI units come from two "
        "small local models whose style the stylometric model learns, whereas students' tools are larger and differ; and the AIDev "
        "units are added-line windows from other repositories, compared with pre-2022 human code, so domain, era, and language mix "
        "differ together with authorship. What the result establishes is that the detectors are not shown to work on agent code; it "
        "does not establish that they are at chance on all of it.")
    ag = N.agree
    zz = ag[(ag.a == "loglik") & (ag.b == "logrank")].iloc[0]
    sd = ag[(ag.a == "stylometric") & (ag.b == "droid")].iloc[0]
    r.p(f"The detectors also disagree. The scores of the zero-shot methods move together (Spearman correlation {zz.spearman:.2f} "
        f"between log-likelihood and log-rank), but the stylometric model and DroidDetect are almost unrelated to each other "
        f"({sd.spearman:.2f}) and to the zero-shot scores, and Cohen's kappa for their flags is {sd.kappa:.2f}. Where the "
        "detectors agree is where the evidence is strongest, and they rarely agree.")
    fp = d(ens, "external human control (false-positive rate)", "fpr")
    r.p(f"One check gives a usable number. On {C['control']} held-out human units written before 2022 (from {C['control_repos']} repositories, "
        f"none of them in the benchmark; Table 12 and Table 13 report it), the ensemble flags "
        f"{pct(fp, 1)} percent (95% CI {pct(d(ens, 'external human control (false-positive rate)', 'fpr_lo'), 1)} to "
        f"{pct(d(ens, 'external human control (false-positive rate)', 'fpr_hi'), 1)}), and every single detector flags between "
        f"{pct(min(d(k, 'external human control (false-positive rate)', 'fpr') for k in names), 1)} and "
        f"{pct(max(d(k, 'external human control (false-positive rate)', 'fpr') for k in names), 1)} percent. Code written before AI "
        "assistants existed is therefore rarely flagged. This is a false-positive control and no more: the threshold was set "
        "to flag 5 percent of the validation human units, so a lower rate on unseen human code is expected, and it shows that "
        "the threshold transfers to such code, not that the detector finds AI code. It is also not a pre-AI comparison of code "
        "metrics (size, issues, complexity), which this report does not make. The 2023 cohort is not a pre-AI baseline, "
        "because it began in September 2023, after ChatGPT.")

    r.h2("Year Estimates (Exploratory and Unvalidated)")
    r.p("Analysis: flagged share of lines per cohort, corrected with the Rogan–Gladen estimator using the ensemble's detection "
        "rate on the validation split; Kruskal–Wallis, Jonckheere–Terpstra, and Dunn on repository-level shares; Spearman correlation "
        "with the traced commits. Because the gate failed, every number in this section is exploratory.")
    sy = N.share_year
    rows = []
    for _, x in sy.iterrows():
        lab = str(x.cohort_year).replace("external pre-2022", "Pre-2022 control (external)")
        rows.append([lab, f"{int(x.units):,}", num(x.sloc), pct(x.flagged_share, 1), f"{pct(x.ai_share, 1)} [{pct(x.lo, 1)}, {pct(x.hi, 1)}]",
                     "Unvalidated (gate failed)"])
    r.table("Estimated AI Share of Lines by Cohort", ["Cohort", "Units", "Lines", "Flagged (%)", "Corrected share (%) [95% CI]",
                                                      "Status"], rows, [2160, 900, 1100, 1100, 2200, 1900], size=15,
            note=f"Corrected with the ensemble's detection rate of {pct(E.tpr)} percent and false-positive rate of {pct(E.fpr)} percent "
                 "from the validation split, truncated at 0. The assumed false-positive rate is higher than the ensemble's measured rates "
                 f"({pct(d(ens, 'all', 'thr_fpr'), 1)} percent on the test split, {pct(fp, 1)} percent on the held-out control), so the correction "
                 "subtracts too much, and the corrected shares of 0 for 2023 and the control are partly produced by it; the flagged "
                 "shares are the safer numbers. Student cohorts: random units from non-test files. Control: held-out external human "
                 "units. Not a validated estimate.")
    r.figure("Estimated AI Share by Cohort and Flagged Share of Python Units", FIG / "fig9_ai_share.png", 6.2,
             "Left: share of lines flagged by the ensemble (bars) and the corrected share with its 95% interval (dots). Right: share "
             "of lines flagged in Python units only. Both panels are unvalidated.")
    st = N.share_tests
    tr = N.share_traces
    r.p(f"Table 13 and Figure 8 give the estimates. The flagged share is {pct(N.share(2023, 'flagged_share'), 1)} percent in 2023, {pct(N.share(2024, 'flagged_share'), 1)} in 2024, "
        f"{pct(N.share(2025, 'flagged_share'), 1)} in 2025, and {pct(N.share('external pre-2022', 'flagged_share'), 1)} in the pre-2022 "
        f"control. After correction the 2023 and control shares are 0, and the 2024 and 2025 shares are "
        f"{pct(N.share(2024, 'ai_share'), 1)} and {pct(N.share(2025, 'ai_share'), 1)} percent, with intervals that all reach 0. "
        f"Repository-level shares show a weak upward trend (Jonckheere–Terpstra {pe(st.jt_p)}; Kruskal–Wallis p = "
        f"{pval(st.kw_p)}; Cliff's δ for 2025 against 2023 = {delta(st.delta_2025_vs_2023)}), and no pair of years differs after "
        f"correction (smallest Dunn {pe(min(st['dunn_2023-2024_p'], st['dunn_2023-2025_p'], st['dunn_2024-2025_p']))}). "
        f"Three things argue against reading this as a rise in AI use. The estimates do not follow the traces: across "
        f"{int(tr.n_repos)} repositories the Spearman correlation between estimated share and traced commits is "
        f"{tr.spearman_share_vs_traced_commits:.2f} ({pe(tr.p)}). The flagged share of Python units is "
        f"{pct(N.flagged_lang(2023, 'python'), 1)}, {pct(N.flagged_lang(2024, 'python'), 1)}, and {pct(N.flagged_lang(2025, 'python'), 1)} "
        "percent in the three years, with no rise in 2025 (Figure 8, right), so some of the difference in the overall share may "
        "come from which languages each cohort wrote (not tested). And the correction assumes the detection rate measured on the benchmark applies "
        f"to student code, while on real agent code the ensemble detects about {pct(d(ens, 'real AI (AIDev) vs test human', 'thr_tpr'), 0)} "
        "percent. If the same is true of student code, the true share is not identified by this tool at all.")
    r.p(f"What the tool can and cannot claim, then: it can say that code written before AI assistants existed is flagged about "
        f"{pct(fp, 1)} percent of the time (ensemble, held-out control); it cannot say how much of any cohort's code is AI-generated. The only validated evidence of "
        "AI use in these repositories is the trace count in the previous subsection, which is a lower bound.")


def closing(r, refs):
    t = N.tests
    r.h1("Discussion")
    r.p(f"The 2025 cohort differs from the two before it on a coherent set of measures: about "
        f"{min(t.loc['sq_ncloc', 'median_2025'] / t.loc['sq_ncloc', 'median_2023'], t.loc['sq_lines', 'median_2025'] / t.loc['sq_lines', 'median_2023']):.1f} times as much code (median), mostly Python on one shared stack; more complex code "
        f"per line (cyclomatic complexity per thousand lines {N.med('cx_per_kloc', 2023)}, {N.med('cx_per_kloc', 2024)}, "
        f"{N.med('cx_per_kloc', 2025)}); fewer bugs, vulnerabilities, and dead-code issues per line; more pull requests per week, "
        "fewer of them combining the work of more than one author; and the first widespread AI traces. 2024 usually cannot be separated from 2023: "
        "the change is a break in 2025, not a steady trend. The exceptions, complexity per line and multi-author pull requests, "
        "began changing in 2024. The one issue measure that depends on the SonarQube version, the share of severe issues, "
        "stands out under 26.9 and not under 26.10.")
    r.p("These differences cannot be attributed to AI tools. The traces are far too sparse to explain a threefold increase in "
        "code, and the change of tech stack, project scope, or course guidance could produce the same pattern; inside Python "
        "alone, some differences remain and others shrink. The content-based detectors, once tested on real AI code, did "
        "not work well enough to say how much of the code is AI-generated. That negative result is itself useful: "
        f"DroidDetect, whose authors report weighted F1 of 0.95 to 0.97 on its own data, reached an AUROC of {N.gate.loc['droid', 'auroc']:.2f} on our "
        f"benchmark and {N.det('droid', 'real AI (AIDev) vs test human', 'auroc'):.2f} on agent-written code, so the tools are not shown to work on code like "
        "this, and any later claim about AI share in this course needs either a detector validated on such code or the "
        "within-repository comparison over time planned for Deliverable 3.")
    r.h1("Limitations")
    r.p("Each repository is measured at one snapshot. Three snapshots fall after the end of their course, one of which (in 2024) "
        "spans 354 days, so its rate-based process metrics are less comparable. With 19 to 26 repositories per year, only large "
        "differences can be detected, and cohort differences may reflect changes in the course as well as in student practice; "
        "year and language are confounded. Review metrics see only GitHub activity, and alias merging is heuristic; a "
        "course-staff account and one unrecognised agent account are counted as contributors. The Python metrics cover only Python, "
        "and eleven repositories are left out of the SonarQube comparisons. Issue counts depend on the SonarQube version and "
        "rule profile. Dead code covers only what SonarQube's rules and vulture can see. For AI detection: the benchmark's AI "
        "units come from two small local models and the benchmark's human units are cut differently from its AI units; "
        "intervals for the AI shares resample units, not repositories, and are too narrow; the external pre-2022 repositories "
        "serve only as a detector baseline, so the report does not compare the cohorts with pre-AI code on size or quality "
        "metrics; the real-AI sets are small (540 agent units, 29 traced student units) and the "
        "agent set covers only four tools; two designed detectors were not run; and we cannot see autocomplete or chat use. "
        "As the Metrics document notes, these measures support comparison, not judgements of quality (Hui; Pantiuchina et al.).")
    r.h1("Next Steps")
    r.p("For the next deliverable we will add timestamped metrics at several commits per repository, each capped at the end of its "
        "course (Deliverable 3), which allows within-repository comparison and a test of whether AI traces precede changes in "
        "the metrics, and a SonarQube scan of the pre-2022 repositories will give the pre-AI comparison on the code metrics "
        "that this report lacks. For AI detection we will ask for external baselines on student code, add real student AI code labelled by "
        "the students themselves if they agree, and run the perturbation-based detector. The process-mining deliverable "
        "(Deliverable 4) will use the same repositories.")
    r.h1("Works Cited", new_page=True)
    for x in refs:
        r.reference(x, compact=True)


def appendices(r, tabs, defs_extra):
    r.h1("Appendix A: Metric Definitions", new_page=True)
    rows = [list(x) for x in tabs[7][1:]] + defs_extra
    r.table("Definitions of the Metrics", ["Category", "Metric", "Definition", "Source"], rows, [1400, 2100, 4560, 1300], size=14,
            align=["left"] * 4,
            note="Team commits are non-merge commits by people, excluding bots, AI agents, and starter-template history. "
                 "Full definitions are in docs/metrics_definitions.md and docs/process_metrics.md.")
    r.h1("Appendix B: Year Comparison for Every Metric", new_page=True)
    t = N.tests
    rows = []
    for m, x in t.iterrows():
        rows.append([x.label + (" †" if m in HEADLINE else ""), x.category, num(x.median_2023), num(x.median_2024), num(x.median_2025),
                     num(x.kw_H, 1), pval(x.kw_p_holm) if m in HEADLINE else "–", pval(x.kw_p_holm_all), pval(x.jt_p),
                     delta(x.delta_2025_vs_2023), EVID[x.verdict]])
    r.table("Kruskal–Wallis, Trend, and Effect Size for All Metrics (Medians by Year)",
            ["Metric", "Category", "2023", "2024", "2025", "H", "Holm p (13)", "Holm p (all)", "Trend p", "δ", "Evidence"], rows,
            [2150, 900, 640, 640, 640, 480, 640, 640, 640, 500, 1000], size=13,
            align=["left", "left"] + ["right"] * 8 + ["left"],
            note=f"† = headline metric. H = Kruskal–Wallis statistic. Holm p (13) = adjusted over the 13 headline tests (headline "
                 f"metrics only); Holm p (all) = adjusted over all {len(t)} tests. The evidence label of a headline metric uses "
                 "Holm p (13), as in Table 5, so a headline metric can stand out there and not in the other column (bugs per KLOC); "
                 "other metrics use Holm p (all). Trend p = Jonckheere–Terpstra permutation p-value (unadjusted); δ = Cliff's "
                 "delta, 2025 vs 2023. All values, with Dunn's pairwise p-values and bootstrap intervals, are in "
                 "results/cohort_tests.csv.")
    r.h1("Appendix C: Lines of Code per Repository", new_page=True)
    codes = pd.read_csv(ROOT / "config" / "repo_codes.csv")
    part = pd.read_csv(ROOT / "config" / "partial_analysis.csv")
    partial = set(codes.merge(part, on=["org", "repo"]).code)
    loc = N.loc.copy()
    abbr = {"JavaScript": "JS", "TypeScript": "TS", "Python": "Py", "C#": "C#", "Dart": "Dart"}
    recs = []
    for _, x in loc.iterrows():
        star = " ‡" if x.code in partial else ""
        recs.append([x.code + star, num(x.all_lines), num(x.ncloc), num(x.py_sloc, 0) if pd.notna(x.py_sloc) else "–",
                     abbr.get(x.primary_language, x.primary_language)])
    half = (len(recs) + 1) // 2
    left, right = recs[:half], recs[half:]
    right += [[""] * 5] * (len(left) - len(right))
    rows = [a + b for a, b in zip(left, right)]
    r.table("All Lines, Lines of Code, and Python SLOC per Repository",
            ["Code", "All lines", "ncloc", "Py SLOC", "Lang."] * 2, rows,
            [880, 900, 900, 900, 1100] + [880, 900, 900, 900, 1000], size=13,
            align=["left", "right", "right", "right", "left"] * 2, keep=False,
            note="Codes are the pseudonymous codes of D1 (R23, R24, R25 = cohort year). ‡ = SonarQube could analyse the "
                 "repository only in part, so its lines are not comparable and it is left out of the SonarQube comparisons. "
                 "All lines and ncloc are SonarQube counts at the snapshot; Py SLOC is Radon's count over tracked Python "
                 "files (– = no Python). Lang. = primary language (JS JavaScript, TS TypeScript, Py Python).")


DEFS = [["Statistics", "Mean; SD; IQR; skewness", "Mean: the sum divided by the count. SD: the typical distance from the mean. IQR: the span "
                                                  "from the 25th to the 75th percentile. Skewness: lopsidedness; above 1 means a long upper tail.", "This report"],
        ["Statistics", "Spearman correlation", "Correlation of ranks, from −1 to 1; 1 means the two measures order the repositories the same way.", "This report"],
        ["Statistics", "Bootstrap interval; permutation test; likelihood-ratio test", "Bootstrap: resample the data many times and take the middle 95 percent of the "
                                                                                   "statistic. Permutation: shuffle the year labels 20,000 times to see how often chance matches the result. "
                                                                                   "Likelihood-ratio: compares a model with a year effect to one without.", "This report"],
        ["Statistics", "Mann–Whitney U", "Rank test of whether one of two groups tends to have larger values.", "This report"],
        ["Tools", "Radon; Pylint; Bandit; vulture", "Radon measures Python complexity and size; Pylint scores Python style and errors; Bandit finds Python "
                                                    "security issues; vulture finds unused Python code.", "Open source"],
        ["AI", "ROC; AUROC", "The ROC curve plots the share of AI units caught against the share of human units wrongly flagged as the threshold "
                             "moves; AUROC is the area under it (0.5 is guessing, 1 is perfect).", "ai_detect"],
        ["AI", "Log-likelihood; log-rank; entropy", "How surprising code is to a language model: the average log-probability of its tokens; the average log rank of each "
                                                   "token among the model's guesses; the average uncertainty of the model's predictions. AI code is usually less surprising.", "ai_detect"],
        ["AI", "Binoculars; Fast-DetectGPT", "Zero-shot scores: Binoculars divides how surprising the code is to one model by how far two models disagree; "
                                             "Fast-DetectGPT compares the code's probability with that of the model's own alternatives.", "Hans et al.; Bao et al."],
        ["AI", "Cohen's kappa", "Agreement between two detectors' flags beyond chance; 0 is chance, 1 is perfect agreement.", "ai_detect"],
        ["Size", "KLOC", "Thousand lines of code (ncloc). Every \"per KLOC\" rate divides a repository's count by its own KLOC, "
                         "so repositories of different size compare.", "SonarQube"],
        ["Quality", "Bug; vulnerability; code smell", "SonarQube issue types: code that is likely to behave wrongly; code open to "
                                                       "attack; code that is hard to maintain. Each has a severity from info to blocker.", "SonarQube"],
        ["Quality", "Quality impact (MQR)", "SonarQube's second model: each issue has an impact (low, medium, high, blocker) on "
                                            "reliability, security, or maintainability.", "SonarQube"],
        ["Quality", "Severe share", "Blocker plus critical issues as a percentage of all open issues in a repository.", "SonarQube"],
        ["Quality", "Rating (A–E)", "Reliability or security rating set by the most severe open issue of that kind; D or E means at "
                                    "least one high-severity issue.", "SonarQube"],
        ["Dead code", "Dead-code issues; vulture items", "Issues on rules for unused variables, dead stores, unused imports, unreachable "
                                                          "code, and unused private members, per KLOC; for Python, items reported "
                                                          "by vulture per Python KLOC.", "SonarQube, vulture"],
        ["Statistics", "Evidence labels", "Stands out: Holm p < 0.05 and |δ| ≥ 0.474; moderate: significant after correction with a "
                                          "smaller effect, or significant on both tests before correction; weak: one uncorrected "
                                          "test significant.", "This report"],
        ["AI", "Trace; traced commit", "A commit with a co-author trailer, an agent author, an explicit attribution, or an agent "
                                       "branch; traced commits are counted per repository.", "Git, GitHub API"],
        ["AI", "Unit; flagged share", "A Python function or a 40-line window of code; the share of lines in units the detector "
                                      "flags at its threshold.", "ai_detect"],
        ["AI", "AUROC; detection rate at 5% FP", "Chance that an AI unit scores above a human unit; share of AI units flagged when "
                                                 "5 percent of human units are.", "ai_detect"],
        ["AI", "Corrected share", "Flagged share adjusted for the detector's misses and false alarms (Rogan–Gladen), truncated "
                                  "to 0–100 percent.", "ai_detect"]]


def references(base_path):
    d = docx.Document(base_path)
    ps = [p.text for p in d.paragraphs]
    i, j = ps.index("Works Cited"), ps.index("Appendix A: Metric Definitions")
    refs = [x for x in ps[i + 1:j] if x.strip()]
    out = []
    for x in refs:
        if x.startswith("Shi, Yuling"):
            x = ('Shi, Yuling, et al. "Between Lines of Code: Unraveling the Distinct Patterns of Machine and Human Programmers." '
                 'Proceedings of the 47th International Conference on Software Engineering, IEEE, 2025, arxiv.org/abs/2401.06461.')
        if x.startswith("SonarSource."):
            x = ("SonarSource. SonarQube Community Build. Versions 26.9.0 and 26.10.0, SonarSource, 2026, "
                 "www.sonarsource.com/products/sonarqube.")
        out.append(x)
    out += ['Hui, Binyuan, et al. "Qwen2.5-Coder Technical Report." arXiv, 2024, arxiv.org/abs/2409.12186.',
            'Li, Hao, et al. "The Rise of AI Teammates in Software Engineering (SE) 3.0: How Autonomous Coding Agents Are '
            'Reshaping Software Engineering." arXiv, 2025, arxiv.org/abs/2507.15003.',
            "Seipp, Jendrik. Vulture. Version 2.16, GitHub, github.com/jendrikseipp/vulture."]
    key = lambda s: s.replace('"', "").lower()
    return sorted(out, key=key)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(BASE))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    tabs = base_tables(a.base)
    C = ai_counts()
    r = Report(a.base)
    front(r)
    data_methods(r)
    stats_section(r, tabs)
    headline(r)
    preai_section(r)
    tech_stack(r)
    ai_section(r, tabs, C)
    closing(r, references(a.base))
    appendices(r, tabs, DEFS)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    r.save(a.out)
    print("wrote", a.out, f"({r.n_tab} tables, {r.n_fig} figures)")


if __name__ == "__main__":
    main()
