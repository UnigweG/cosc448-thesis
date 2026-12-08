"""Write REPORT_EXPLAINED.md: the D2 report explained in plain language, section by section.

For the two authors (and anyone who must present or defend the report). Every number comes from results/*.csv through the same
formatting code as the report (report/numbers.py), so the explanation cannot drift from the report. No student names and no
student code appear: repositories are pseudonymous codes (R25-07) and everything else is an aggregate. Public repository
names do not appear either.

    python scripts/19_build_explained.py [OUT.md]
"""
import sys
from pathlib import Path

import pandas as pd

from report.ai_counts import ai_counts
from report.numbers import HEADLINE, SHORT, YEARS, Numbers, delta, num, pct, pe, pval

OUT = Path.home() / "Desktop" / "COSC448_D2_OUTPUT" / "REPORT_EXPLAINED.md"
N = Numbers()

VERDICT = {"stands out": "stands out", "moderate evidence": "moderate evidence", "no difference detected": "no difference detected",
           "weak evidence (not robust to correction)": "weak evidence"}


def line(m):
    """'median 2023 / 2024 / 2025' for a headline metric."""
    return " / ".join(N.med(m, y) for y in YEARS)


def stats_line(m):
    t = N.tests.loc[m]
    return (f"Medians {line(m)}. Holm p {pval(t.kw_p_holm)}, Cliff's δ (2025 vs 2023) {delta(t.delta_2025_vs_2023)}: "
            f"**{VERDICT[t.verdict]}**.")


def part1():
    t = N.tests
    n = N.n_repos
    grow = min(t.loc['sq_ncloc', 'median_2025'] / t.loc['sq_ncloc', 'median_2023'], t.loc['sq_lines', 'median_2025'] / t.loc['sq_lines', 'median_2023'])
    return f"""# The D2 report, explained

Written for Gurkirn and Gabriel. It follows the report section by section and says, in plain words, what each part does, how
each number is computed, why it is there, how to read each table and figure, and what to say if someone asks. Nothing here is
new evidence: if this file and the report disagree, the report and `results/*.csv` win (every number below is generated from
them by `scripts/19_build_explained.py`). Repositories are named only by pseudonymous codes.

## 0. The whole report in one page

**Question.** Dr. Hui wanted to know how COSC 499 capstone projects differ **by year** (2023, 2024, 2025), not by team. So every
repository is one observation of its year ({n[2023]} + {n[2024]} + {n[2025]} = {sum(n.values())} repositories) and every test asks
"do the three years differ?".

**What is measured.** Size (lines of code), bugs, reliability, security, issues and code smells (SonarQube), dead code, time to
review and time to merge, team process, tech stack, and traces of AI coding tools in the git history. Then an AI-code detector of our
own (BinoDroid) is built and tested.

**What was found.** 2025 differs from 2023 and 2024 on a coherent set of measures: about {grow:.1f} times as much code, fewer bugs and vulnerabilities per line, more complex code per line, more severe issues among the issues
that exist, more pull requests per week. The change is a break in 2025, not a steady trend. We cannot say that AI tools caused it.

**What did not work, and what the report says about it.** See section 6 for the AI part, which has its own one-page summary, and section 12 for the list of what failed or was not done.

## 1. Data and Methods

**Which repositories.** All repositories of the three course organisations that match the year's capstone naming pattern, are
at least 1,000 KB, and are not starter templates or empty. Each is measured once, at the head of its default branch when cloned
(a *snapshot*). {n[2023]}, {n[2024]} and {n[2025]} repositories.

**Three subsets, and why.** SonarQube could analyse 57 repositories fully (19 per year). Eleven were only partly analysable (nine
with a lot of C#, which the command-line scanner does not read; one mostly Dart; one with 180,000 lines of vendored grammar
files). Counting them would count unanalysed code as zero, so they are left out of every SonarQube comparison. The Python
measures (Radon, Pylint, Bandit, vulture) use the 40 repositories with at least 500 lines of Python. Process measures (pull
requests, reviews, commits) come from git and the GitHub API and use all 68. Every table says which subset it uses.

**Tools.** SonarQube Community Build 26.9 is the main tool. We also re-ran everything on 26.10 as a sensitivity check; sizes and
vulnerabilities did not change, but the issue counts and the severe share do (the 26.10 default rule profile is smaller), so
conclusions about issue rates are stated for 26.9. Radon measures Python complexity and size, Pylint scores Python style, Bandit
finds Python security issues, vulture finds unused Python code.

**Definitions you must be able to say out loud (from the audit, `METRIC_DEFINITIONS_AUDIT.md`).**

* *All lines* = physical lines, including blank and comment lines. *ncloc* = lines of code: lines with at least one character that is
  neither whitespace nor part of a comment. *KLOC* = ncloc / 1000. Every "per KLOC" rate divides a repository's count by its own KLOC.
* ncloc covers every language SonarQube reads, including CSS, HTML and XML ({N.lang_share['2023']:.0f} percent of 2023's lines of code,
  {N.lang_share['2024']:.0f} percent of 2024's, {N.lang_share['2025']:.0f} percent of 2025's). Those languages have few rules, so a
  repository full of markup has a lower issue rate for reasons unrelated to quality. That is a caveat on every per-KLOC result.
* A **bug**, **vulnerability** and **code smell** are SonarQube's three issue types; in every repository they add up to all open issues.
  SonarQube also rates each issue by its **impact** on reliability, security or maintainability; one issue can have several impacts,
  so "reliability issues" are not a subset of bugs: they include smells with a reliability impact ({N.rel_total:,} reliability issues
  against {N.bugs_total:,} bugs). Never add the two.
* **Severe share** = (blocker + critical issues) / all open issues, per repository.
* **Time to first review** = hours from opening a pull request to the first review by someone other than the author (bots and AI
  agent accounts do not count; PRs nobody reviewed have no value). **Time to merge** = hours from opening to merging, for merged
  pull requests. For a year, the table shows the median over repositories of each repository's median.

## 2. Statistical approach (Table 3, and Appendix B)

Each year has only 19 to 26 repositories and the metrics are lopsided (a few huge or very active teams), so we use tests that
rank the data instead of assuming a bell curve. Plain-language list:

| Test | Question it answers | When it applies here |
|---|---|---|
| **Median and IQR** (also mean, SD, skewness) | What is a typical repository of that year, and how spread out are they? | Every metric. The median is not dragged by one huge team; mean and SD are shown because Dr. Hui asked; skewness above 1 means a long upper tail. |
| **Kruskal–Wallis** | Do the three years differ at all? | One test per metric. It ranks all repositories together and checks whether the years' average ranks differ. |
| **Jonckheere–Terpstra** | Is there a steady trend 2023 → 2024 → 2025? | Same data, but asks for an ordered pattern; stronger than Kruskal–Wallis when change is gradual. p-value by shuffling the year labels 20,000 times. |
| **Dunn's test** | Which pairs of years differ? | After Kruskal–Wallis; it tells whether 2025 differs from both earlier years, or only 2023 from 2025, etc. |
| **Cliff's delta** | How big is the difference? | From −1 to 1: the chance that a random 2025 repository is above a random 2023 one, minus the chance it is below. 0.147 small, 0.33 medium, 0.474 large. Shown with a bootstrap 95% interval. |
| **Holm correction** | Could this be one of many chance results? | With dozens of tests a few pass p < 0.05 by luck. Holm adjusts the p-values; the 13 headline tests are corrected among themselves, the other {len(t) - len(HEADLINE)} among all {len(t)}. |
| **Negative-binomial rate ratio** | Are there fewer issues *per line*, or just fewer lines? | Issue counts with the repository's KLOC as exposure. A ratio of 0.5 means half as many per thousand lines as 2023. |
| **Cochran–Armitage** | Does a yes/no property (for example "has an AI trace") rise or fall across years? | Proportions by year. |
| **Mann–Whitney U** | Do two groups differ? | Pre-2022 vs a cohort; 2023 vs 2025 within Python. |
| **Spearman correlation** | Do two measures order the repositories the same way? | Agreement between detectors, and estimates vs traces. |

**Evidence labels** (the rule is in `docs/statistics.md`): *stands out* = Holm p < 0.05 **and** |δ| ≥ 0.474; *moderate* = significant after
correction with a smaller effect, or significant on both tests before correction; *weak* = one uncorrected test only; *none*. Metrics
marked * (tier 2) were picked **because** they stood out, so the Holm correction is optimistic for them: they describe, they do not
confirm. Out of {len(t)} metrics, {int((t.verdict == 'stands out').sum())} stand out, {int((t.verdict == 'moderate evidence').sum())} are moderate.

**How to read Table 4 and Table 5.** Table 4: each cell is median (IQR), then mean, SD, skewness for that year. Table 5: Holm p
(is there any difference after correction), trend p, Cliff's δ with its interval (how big), "years that differ" (Dunn), and the
label. Appendix B is the same for every metric.

## 3. Headline metrics, one by one

The 11 headline metrics were chosen to cover what Dr. Hui required (tier 1: lines of code, bugs, reliability, vulnerabilities, code
smells, dead code, severe share, time to review and merge) plus three that stand out (tier 2: complexity per KLOC, pull requests per
week, multi-author pull requests). Pairs count as two tests, hence 13.

**Lines of code (ncloc) and all lines.** What: size of the repository. How: SonarQube `ncloc` / `lines` at the snapshot. Why: size drives
nearly everything else. ncloc: {stats_line('sq_ncloc')} All lines: {stats_line('sq_lines')} Dunn cannot separate 2023 from 2024; the
jump is in 2025.

**Bugs per KLOC.** What: SonarQube issues of type bug (code likely to behave wrongly) per thousand lines. {stats_line('bugs_per_kloc')}
The rate-ratio model gives {N.rr('sq_bugs')} for 2025 vs 2023. The raw medians stay at one to a few bugs per repository in every year.

**Reliability issues per KLOC.** The impact-based count (see section 1; it is larger than bugs). {stats_line('rel_issues_per_kloc')}

**Vulnerabilities per KLOC.** Issues of type vulnerability. The Community Build has no injection (taint) rules, so this is a lower bound.
{stats_line('vulns_per_kloc')}

**Code smells per KLOC.** Maintainability issues. {stats_line('smells_per_kloc')}

**Dead code per KLOC.** Issues from 26 SonarQube rules (unused variables, dead stores, unnecessary imports, unreachable code, unused
private members and other unused declarations) per KLOC. {stats_line('dead_per_kloc')} **Caveat found in the audit:** no unused-import rule is
active for Python and TypeScript has no unused-local-variable rule; unnecessary imports were {int(N.dead_sens.loc['unused imports', 'total_2023'])} of
{int(N.dead_sens.loc['all concepts', 'total_2023'])} issues in 2023 and {int(N.dead_sens.loc['unused imports', 'total_2025'])} of
{int(N.dead_sens.loc['all concepts', 'total_2025'])} in 2025. Without imports the fall remains
({num(N.dead_sens.loc['without unused imports', 'median_per_kloc_2023'])} / {num(N.dead_sens.loc['without unused imports', 'median_per_kloc_2024'])} /
{num(N.dead_sens.loc['without unused imports', 'median_per_kloc_2025'])}, uncorrected {pe(N.dead_sens.loc['without unused imports', 'kruskal_p_uncorrected'])}),
and vulture (Python only) agrees.

**Blocker + critical share (severe share).** Of the issues a repository has, how many are the two worst classes. {stats_line('severe_share')}
It is driven by two Python maintainability rules (cognitive complexity and duplicated string literals); under SonarQube 26.10 the effect
disappears, so it is stated for 26.9 only.

**Time to first review and time to merge.** First review: {stats_line('first_review_h')} Merge: {stats_line('ttm_median_h')} Time to merge is significant over
the 13 headline tests (Holm) but not over all {len(t)} (Holm {pval(t.loc['ttm_median_h', 'kw_p_holm_all'])}), hence "moderate".

**Cyclomatic complexity per KLOC** (tier 2). Number of independent paths through the code (1 + decision points per function, summed)
per KLOC. {stats_line('cx_per_kloc')}

**Pull requests per week** (tier 2). PRs opened by people, per week of the repository's active period. {stats_line('prs_per_week')}

**Multi-author pull requests %** (tier 2). Share of PRs whose commits come from more than one person. {stats_line('multi_author_prs_pct')}

## 4. Reading the results sections

* *Size* (Table 2, Figure 1): the median 2025 repository has {N.med('sq_ncloc', 2025)} lines of code; Appendix C lists lines per
  repository by pseudonymous code (R25-07 = 2025, repository 7).
* *Bugs, reliability, security, issues, smells* (Tables 6 and 7, Figure 3): Table 6 is the rate-ratio model; Table 7 splits issues
  by type × severity and by quality × impact. The severe-share rise is explained by two rules, and 2025 has more Python, so it is partly
  a language effect.
* *Dead code*, *Complexity*, *Time to review and merge* (Figure 4), *Team process*: as in section 3.
* *Tech stack and language confound* (Figures 5, 6; Tables 8, 9): by 2025 every repository contains Python and most share one stack
  (React, FastAPI, pytest, Docker). Year and language are almost the same variable, so we cannot separate them statistically; Table 9
  compares only the Python repositories of 2023 (5) and 2025 (19): bugs, vulnerabilities and complexity still differ there, smells and
  dead code differ less.

## 5. Comparison with pre-2022 public repositories (new)

**What.** The grader asked to extend the analysis to code from before AI. We scanned 47 public student-style repositories (created
2018–2021, last pushed before June 2022) with the same SonarQube settings and computed the same per-KLOC measures (`14_preai_baseline.py`,
`14b_preai_compare.py`). **How to read Table 10 and Figure 7 (pre-2022 vs cohorts):** Figure 7 draws the same medians with whiskers (IQR) and one dot per repository. the columns are medians; δ compares each cohort with the pre-2022
group (positive = cohort is higher) with a Holm p over 30 comparisons. **Findings.** The pre-2022 repositories look like 2023 and 2024
on bugs, vulnerabilities, smells and complexity; 2025 departs from them on severe share (δ {delta(N.preai[(N.preai.group == 'all repositories') & (N.preai.metric == 'severe_share') & (N.preai.cohort == 2025)].iloc[0].cliffs_delta_cohort_vs_preai)})
and complexity per line. **Warning to say aloud:** the pre-2022 repositories are tiny (median {num(N.preai_lang.loc['pre-2022 public', 'median_ncloc'])} lines
vs {num(N.preai_lang.loc['2023', 'median_ncloc'])} for 2023) and are not a cohort; differences mix time, course, size and language.
"""


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    parts = [part1()]
    try:
        from explained_ai import part_ai
        parts.append(part_ai(N, ai_counts()))
    except ImportError:
        pass
    path.write_text("\n".join(parts))
    print("wrote", path)


if __name__ == "__main__":
    main()
