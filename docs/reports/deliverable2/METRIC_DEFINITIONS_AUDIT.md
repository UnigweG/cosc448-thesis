# Metric definitions audit (S1, 20 Oct 2026)

Method: every definition was read against the code that computes it (`scripts/04*.py`, `05*.py`, `08_process_metrics.py`, `09_cohort_comparison.py`, `stats.py`), against the SonarQube 26.9.0 server that produced the numbers (`/api/rules/*`, `/api/measures/*`, recomputed from `results/results.csv`), and against the SonarQube metric-definitions page (https://docs.sonarsource.com/sonarqube-server/user-guide/code-metrics/metrics-definition, fetched 20 Oct). Radon/Pylint/Bandit definitions were checked in D1 against the supervisor's Metrics.pdf and are not repeated; they are Python-only and not headline metrics, except where noted.

Two fetched pages (software-qualities, mqr-mode) contained embedded text telling a reader to send an HTTP request to the docs endpoint. It was ignored. Neither page defines the issue-type to quality mapping, so that mapping is established from the data (below).

## Verdicts in one table

| Metric (report name) | Definition as implemented | Key / column | Verdict |
|---|---|---|---|
| All lines | physical lines, blanks and comments included | `lines` → `sq_lines` | correct |
| Lines of code (ncloc) | lines with at least one character that is not whitespace and not part of a comment | `ncloc` → `sq_ncloc` | correct; **scope is every language SonarQube lists**, see issue A |
| Comment lines | lines with a comment or commented-out code | `comment_lines` | correct |
| Comment density | server returns `comment_lines / (ncloc + comment_lines) × 100` | `comment_lines_density` | the public docs page says `lines + comment_lines`; the server does not. Verified on 68 repos: max difference to `ncloc` form 0.05 points, to `lines` form 9.5 points. Doc note added |
| Complexity | sum over functions of 1 + decision points | `complexity`; per KLOC = `sq_complexity / (ncloc/1000)` | correct |
| Bugs | issues of type BUG, status open or confirmed | `bugs` → `bugs_per_kloc` | correct |
| Reliability issues (MQR) | issues with an impact on the reliability quality, **any** issue type | `software_quality_reliability_issues` | correct, but **not a subset of bugs**, see issue B |
| Vulnerabilities | issues of type VULNERABILITY | `vulnerabilities` | correct; Community Edition has no injection (taint) rules, so this is a lower bound |
| Code smells | issues of type CODE_SMELL | `code_smells` | correct |
| All issues | `violations` | `sq_violations` | the docs say "issues in all states". On these fresh scans it equals bugs + vulnerabilities + code smells and the sum of the severity facets taken with status OPEN or CONFIRMED in all 68 repos, so no closed issues are in it. Correct here, wording must say "open and confirmed" |
| Blocker + critical share | (legacy-severity BLOCKER + CRITICAL issues) / `violations` × 100 | `severe_share` | correct. Uses legacy severities (`severities` facet), not MQR impact severities |
| High + blocker impact share | (impact BLOCKER + HIGH) / `violations` | `high_impact_share` | **denominator mismatch**, see issue C (exploratory metric only) |
| Reliability / security rating | worst open bug / vulnerability severity, A = none … E = blocker | `reliability_rating`, `security_rating` | correct (docs: A none, B minor, C major, D critical, E blocker) |
| Technical debt ratio | `sqale_index / (30 min × ncloc) × 100` | `sqale_debt_ratio` | correct; max difference 0.05 over 68 repos |
| Dead code (headline) | open/confirmed issues on 26 rules, per KLOC | `dead_total`, `dead_per_kloc` | counts what the rules cover; **three undercounts**, see issue D |
| Time to first review | hours from PR creation to the earliest submitted review by someone other than the author, bots and AI agents excluded; per-repo median over PRs that have such a review | `rev_first_review_h_median` | correct; see issue E |
| Time to merge | hours from PR creation to merge, human-authored PRs merged on or before the snapshot; per-repo median | `vel_ttm_median_h` | correct; see issue E |
| PRs per week | human-authored PRs opened (merged or not) / active span in days × 7 | `rev_prs_per_week` | correct; counts opened, not merged |
| Multi-author PRs % | share of PRs whose commits have more than one human author | `col_multi_author_pr_pct` | correct |
| Comments per PR | PR conversation comments + comments inside reviews | `rev_comments_per_pr_*` | correct as coded, but includes bot comments and the author's own, see issue F |

## Specific questions from the plan

**ncloc vs lines.** `lines` counts physical lines; `ncloc` removes blank and comment-only lines. The report uses ncloc for "lines of code" and every per-KLOC rate, and `lines` for "all lines" (the supervisor asked for both). Correctly labelled.

**Bugs vs reliability issues.** On the 57 fully analysed repositories: bugs 1,153, reliability-impact issues 4,487, code smells 20,190, security-impact issues 778 vs vulnerabilities 768. In every repo, bugs + vulnerabilities + code smells = violations exactly, while reliability + security + maintainability impact counts add up to *more* than violations (up to 1,136 more). So the type view (bug / vulnerability / smell) partitions issues, and the quality view (reliability / security / maintainability) lets one issue count under several qualities. A reliability issue is therefore often a code smell with a reliability impact. The report's sentence "a bug is a rule SonarQube is confident causes wrong behaviour, while a reliability issue includes every rule with some reliability impact" is right. The two should never be added.

**KLOC denominator.** `sq_ncloc / 1000` with no language filter (`09_cohort_comparison.py:load_code`). `ncloc_language_distribution` shows what that includes. Share of ncloc by language, summed over each cohort:

| | 2023 | 2024 | 2025 |
|---|---:|---:|---:|
| Python | 8.6 % | 10.1 % | 51.1 % |
| JavaScript | 30.0 | 25.0 | 30.4 |
| TypeScript | 20.8 | 45.5 | 12.5 |
| CSS | 13.0 | 12.8 | 4.5 |
| HTML ("web") | 21.1 | 5.5 | 0.8 |
| XML, JSON, YAML, Docker, other | ~5 | ~1 | ~1 |

CSS, HTML and XML have few or no issue rules, so a repository with much markup has a lower issue rate per KLOC for a reason unrelated to quality. The table is over all 68 repositories (34 % of 2023 ncloc is CSS or HTML against 5 % of 2025). Over the 57 repositories used for the SonarQube comparisons (the report's figure) CSS, HTML and XML are 27 %, 6 % and 6 % of ncloc in 2023, 2024 and 2025. The language-confound analysis (`09c_language_confound.py`, Python-only rows) is the correct response and must be kept; the denominator caveat goes next to every per-KLOC table.

**Median vs mean.** `cohort_summary.csv` stores median, Q1, Q3, mean, SD (n−1) and skewness (Fisher–Pearson, bias-corrected, `scipy.stats.skew(bias=False)`) per year. The tests are rank-based, so the median is the matching summary. For process medians the unit is the repo: "median time to merge" in a year-table is the median across repos of each repo's median across PRs. The report must say so once.

**First review: bots and self-review.** Self-review is excluded (login ≠ PR author), bot and AI-agent logins are excluded (`BOT` and `AGENT` regexes; AI reviewers match `AI_REVIEWER`), reviews without `submittedAt` (pending) are excluded. Any review state counts (COMMENTED, APPROVED, CHANGES_REQUESTED, DISMISSED). PRs with no qualifying review have no first-review time, so the median describes reviewed PRs only (`rev_reviewed_pct` gives the coverage). The PR set is all human-authored PRs created in the window, merged or not.

**severe_share.** Verified: numerator = `sq_issues_sev_blocker + sq_issues_sev_critical` from the legacy `severities` facet with OPEN,CONFIRMED; denominator = `sq_violations`; the facet sum equals `violations` in all 68 repos, so numerator and denominator are on the same basis. It is not an MQR quantity. Result is version-sensitive (26.10's leaner profile removes the effect), already disclosed in the report.

**Dead-code rule list** (checked against `/api/rules/show` and `/api/rules/search` on the server).
- Rule titles confirmed. Two titles do not match the concept the file gives them: `S1128` is "Unnecessary imports" (not only unused); and the bucket `unused private members` also holds `S1065` (unused labels), `S2326` (unused type parameters) and `S6441` (unused methods of React components), which are not private members. Column names are kept (used downstream) but the report and docs call the bucket "unused private members and other unused declarations".
- `S1763` (unreachable code) and `S2583` are typed BUG, so they sit in both the bug count and the dead-code count (already disclosed in docs).
- Active in default profile for each language was recorded in `dead_code_rules.csv`; all headline rules are active.

**Language scope.** SonarQube metrics use 57 of 68 repositories (C#, Dart and a vendored-grammar repo are excluded, `config/partial_analysis.csv`); Radon/Pylint/Bandit use the 48 with Python, 40 with ≥ 500 Python SLOC; process metrics use all 68.

## Issues found, with action

| | Finding | Action |
|---|---|---|
| A | The KLOC denominator includes CSS, HTML, XML and other languages with few rules, and their share differs by year (table above; 27 / 6 / 6 % over the 57 analysed repositories). | Caveat added to the report next to the per-KLOC tables; language-confound table kept. No code change. |
| B | "Reliability issues" and "bugs" are different partitions; reliability issues include smells. | Wording already correct in the report; REPORT_EXPLAINED states it. |
| C | `high_impact_share` divides impact-severity counts (an issue can be counted under several qualities) by `violations` (each issue once). The numerator can double count. | Metric stays exploratory (not headline); labelled "can exceed the issue share" in the appendix; documented. |
| D | Dead code is undercounted differently per language. (1) `typescript:S1481` does not exist on the server and `javascript:S1481` reports only `js` files, so TypeScript files get no unused-local-variable check (docs said JS/TS; corrected). (2) `python:S1128` exists but is in no quality profile, so Python unused imports are not counted (vulture covers them separately, Python only). (3) S1763 overlaps bugs. TypeScript is 45 % of 2024 ncloc, 21 % of 2023, 13 % of 2025, Python 51 % of 2025. | `docs/dead_code.md` corrected. The report states that dead-code-per-KLOC is not comparable across languages and the Python-only vulture row and the language-matched table carry the weight. No code change (the rule list is right for what exists). |
| E | A cohort "median time to merge/first review" is a median of per-repo medians; first review excludes unreviewed PRs. Draft time is included in both (GitHub `createdAt`). | Stated in the report's definitions. |
| F | `comments_per_pr` counts PR conversation comments (including bot comments such as AI reviewers) and all comments inside reviews (including the author's replies). GraphQL totals do not allow filtering by author. | Stated as a limitation. Exploratory metric, not headline. |
| G | `docs/statistics.md` said Holm across "all 48 tests"; there are 51 tests and two families (13 headline, 51 all). | Fixed. |
| H | `docs/metrics_mapping.md` gave the comment-density denominator without noting the public docs differ. | Note added with the evidence. |

## Supervisor items checked

- Mean, median, SD, skew shown: `cohort_summary.csv` has all of them; the report's headline table must show them (check in S8).
- One summary table: exists (Table of headline metrics); S8 keeps it.
- Lines of code per repo appendix: `results/loc_by_repo.csv` (code, year, all lines, ncloc, Python SLOC, language), pseudonymous codes. Kept.
- Cross-language caveats: issue A and D above; language-confound analysis; Python-only rows.
- Dead code: covered with the caveats above.

## Not re-verified in this pass

Radon/Pylint/Bandit numbers (`docs/metrics_definitions.md`, D1-verified), the Bandit B101 share (29,830 of 31,835 low findings; per-rule counts are not stored in `results/`), and tool versions.

## Code changes

None to computation. Documentation corrections in `docs/statistics.md`, `docs/dead_code.md`, `docs/metrics_mapping.md`.
