# Meeting-feedback work (COSC 448): Python files only

Everything in this folder answers the notes from the last meeting. **All analysis is on Python files.** The one all-language table is the per-repo language breakdown, which the meeting still wants as context (`repo_language_*.csv`).

- Two scopes are used throughout. **band** = Python files with 30-300 non-blank lines (the analysis set, so no 10-line file is compared with a 200-line one). **python** = every scored Python file.
- Nothing is labelled "AI". The detector scores are signals, and the work describes their distributions.
- Every number quoted below was recomputed by `scripts/28_verify_feedback.py` (`VERIFICATION.md`, 60 checks).

---

## 1. The meeting notes (transcribed)

> **COSC 448**
> - Email Scott and Gema for proper 2018-2021 and summer 2026
>   - Hunt him down if we have to
>   - We had access but the files are missing and like we need actually code to analyze
> - Understand how the binoculars and droid detect work
>   - How are they detecting
>   - What are those detectors trying to calculate and pull those out feature by feature
>     - What individual features work best for us
> - Can we change the threshold of the detectors to match
> - Pick up straight .py files that have certain amount of code
>   - dont want one with 10 lines of code vs 200 lines
> - What is the intersection between the thresholds of droid detect and binoculars
>   - If they are contradictory then what is making them that way
>   - What are these tools missing
>   - How can we manipulate what the tools are doing
> - Get to a point where 2022 shows as no AI as 0
> - Looking at testing vs app
>   - How the tools detect ai in testing vs src
> - Git blame
>   - Tells u the entire history of the file from conception
>   - Is there a pattern in the process of coding pre and post AI
>   - Post AI maybe more lines of code and more redundant code
>   - Post AI maybe touching more number of previous files
> - We want means and medians and standard deviations for raw numbers
>   - Do not classify and make assumptions
>   - Look at FILE SIZES, lines of code, and number of files
> - How many different types of files per programming language in each year
>   - enumeration of data set - then later define filtering criteria
>   - number of files per repo per year per language
> - Look at formulas and metrics of each ai detector
>   - Get the threshold graphs
>   - What each variable means and why it is being used
>   - If metrics are different then we can play around substitute
>   - It could be metrics are same but calculations are different
> - Stick to file level per year
> - For the 2 line plots
>   - 1 data set with code and comments and 1 data set with just strict code and no comments
>   - Inverse the plot for one of the ai detectors with 1 - so that they are easier to think about
> - What is the reason it is classifying old repos as ai even though we know they are not

Decisions made since the meeting: **work on Python files only**; still list how much of each language each repo uses; the new 2018-2021 and summer-2026 data was requested by email and is pending.

---

## 2. What was asked, what was done, where it is, how it was checked

Status: **Done** = finished; **Partly** = done as far as the current data allows, with the gap stated; **Blocked** = waiting on something outside the code; **Not done** = can be done, needs a decision or a long rescore.

| # | Note | Status | What was done (or can be done) | Where | Verified by |
|---|---|---|---|---|---|
| 1 | Email Scott and Gema for 2018-2021 and summer 2026 | **Blocked** | Emailed; waiting. The baseline is still 4 repos in 2022 (one with Python files). When data arrives, re-run `scripts/20_file_detect.py` then scripts 21-30 in order. | not code | n/a |
| 2 | How do Binoculars and Droid detect; what are they calculating | **Done** | Formulas, what each variable means and why it is used, exact decomposition of the Binoculars score, what the code in `scripts/ai_detect/` does. | `DETECTOR_FORMULAS.md` | Score = perf/xppl proven on raw chunk rows (300 files); token-weighted file means rechecked |
| 2a | Pull out the features one by one; which work best | **Partly** | Binoculars has 3 readable parts (`obs_logppl`, `perf_logppl`, `xppl`); each compared with Droid's logit and probability by AUC for 2022 vs later and by correlation with 16 text features. Droid has no readable internal features, only its two logits. | `detector_features_2022_vs_later.csv`, `drivers_feature_correlations.csv`, `drivers_linear_models.csv`, `drivers_binoculars_decomposition.csv` | AUC recomputed by brute-force pairwise count; correlations vs pandas; log identity exact |
| 3 | Change the thresholds to match | **Done** | Cut-offs that flag the same share of files, a grid of all Droid/Binoculars threshold pairs, best pair by file overlap and by repo-level agreement. | `link_matched_thresholds.csv`, `link_threshold_grid.csv`, `link_best_threshold_pairs.csv`, `figs/link_overview.png` | Thresholds = quantiles; counts recomputed by direct filter |
| 4 | Pick `.py` files with a set amount of code | **Done** | Python, 30-300 SLOC: 2,592 files. Counts for other bands are tabulated. | `analysis_set_python_band.csv`, `band_counts.csv` | Direct filter; counts equal |
| 5 | Intersection of the two thresholds; why they contradict; what they miss; how to manipulate | **Done** | Overlap tables, contradiction groups (Droid-AI/Binoculars-human and the reverse), what text features move each score, and the effect of removing comments. | `link_*.csv`, `detector_contradictions.csv`, `drivers_*.csv`, `comments_vs_no_comments.csv` | Overlaps and group counts recomputed |
| 6 | Get 2022 to read as 0 | **Partly** | A 2022-anchored cut-off (the threshold that flags 0% or 5% of 2022) was found for both detectors and applied to every year. With one 2022 Python repo (55 band files) this shows the method, not a result. | `calibration_2022_anchored_python_scopes.csv` | Recomputed with `numpy.percentile` |
| 7 | Testing vs app | **Done** | Test and source files compared by year with means, medians and std; test-file share by year. | `test_vs_src_python.csv`, `test_vs_src_band.csv`, `test_share_*.csv` | Means/medians vs the `statistics` module |
| 8 | Git blame / history from conception; pre vs post AI; more lines, more redundancy, more earlier files touched | **Done** | Per-file history (commits, authors, lines added and deleted over its life, churn, age, blame authors and line ages) and per-commit history (files touched, new vs existing, lines added/deleted) for Python files. | `history_file_level.csv`, `history_commit_level.csv`, `history_repo_level.csv`, `history_*_year_summary.csv` | Compared with raw `git log --numstat`, `git blame`, `git log --name-only` |
| 9 | Means, medians, std of raw numbers; file sizes, lines, number of files; no classification | **Done** | SLOC, lines, bytes and tokens per file; files and SLOC per repo; per year, both scopes. | `raw_stats_python_*.csv`, `raw_stats_band_*.csv`, `repo_sizes_*.csv` | Recomputed with the `statistics` module |
| 10 | Types of files per language per year; enumerate first, filter later; files per repo per year per language | **Done** | Whole dataset enumerated before any filter (all languages, as context); Python enumeration by year and repo with the reason every excluded file was dropped. | `enum_*.csv`, `enum_python_*.csv` | Every repo's candidate count recomputed from `git ls-tree` |
| 10a | Language by repo (requested again) | **Done** | Each repo's share of SLOC and files by language; main language per repo. | `repo_language_share_sloc_wide.csv` (start here), `repo_language_breakdown.csv`, `repo_main_language_counts.csv` | Shares sum to 1 for all 73 repos; SLOC equals the inventory |
| 11 | Formulas and metrics of each detector; threshold graphs; what each variable means; substitutions | **Partly** | Formulas, variable meanings and threshold graphs done. Substitutions are listed with the cheap one already possible (logit instead of probability). Swapping the Binoculars model pair or the ratio needs a rescore. | `DETECTOR_FORMULAS.md`, `figs/threshold_curves_band.png`, `figs/threshold_curves_python.png`, `figs/score_cdf_*.png` | Curve points equal direct shares |
| 12 | File level per year | **Done** | Every table is one row per file, summarised per year. | all | n/a |
| 13 | Two line plots: code + comments, and strict code | **Done** | The same 2,590 Python files scored again after removing comments and docstrings; plots for both datasets and a paired comparison. Binoculars is inverted as `1 - score` on its own axis. | `figs/line_plot_python_30_300.png`, `figs/line_plot_python_30_300_nocomments.png`, `figs/comments_vs_no_comments.png`, `file_level_nocomments.csv` | Same blob scored; stripping never adds lines; 2 files too short after stripping are recorded |
| 14 | Why old repos are classed as AI | **Partly** | Within Python, the 2022 flag rate rises with file size and is also weakly linked to comment density; no single cause found. See the findings. | `calibration_2022_why_flagged.csv`, `calibration_2022_confounders.csv` | Flag shares recomputed |

---

## 3. What was done in this session

1. Read the meeting notes and mapped each item to existing data and scripts.
2. Built the descriptive tables (`24_descriptive.py`), the detector analysis (`25_detector_analysis.py`), the git history features (`26_history.py`) and the comment-stripped rescore (`27_strip_and_rescore.py`, about 90 minutes of scoring).
3. Wrote `28_verify_feedback.py`, an independent recomputation of the results. Its first run found real errors, which were fixed (section 7).
4. Added `29_threshold_link.py` (threshold matching, inversion, repo and year link) and `30_score_drivers.py` (what drives each score).
5. After the decision to use Python only, rebuilt everything on Python files: descriptive tables, detector analysis, history (commits counted only if they change a `.py` file), plots and calibration. The all-language outputs were deleted.
6. Reran the verification (60 checks) and rewrote the formulas document and this README with Python-only numbers.
7. Git on this machine fails on the unaccepted Xcode licence, so the scripts call `/Library/Developer/CommandLineTools/usr/bin/git` directly.

---

## 4. What each new file does

### Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `24_descriptive.py` | Enumeration, Python enumeration, language share by repo, raw statistics, SLOC bands and the analysis set, test vs source. |
| `25_detector_analysis.py` | Feature-by-feature AUC for 2022 vs later, threshold curves and CDFs, contradiction groups, why 2022 reads as AI, the two line plots and the comments comparison. |
| `26_history.py` | Per-file and per-commit git history and blame for Python files. |
| `27_strip_and_rescore.py` | Removes comments and docstrings from the analysis-set files and rescores them with both detectors (`--strip-only`, `--limit`, `--export`). Resumable. |
| `28_verify_feedback.py` | Recomputes the results by different routes and checks the numbers quoted in this README. Writes `VERIFICATION.md`. |
| `29_threshold_link.py` | Matched thresholds, threshold grid, repo and year link, 2022-anchored calibration, Python-band history summary. |
| `30_score_drivers.py` | Exact Binoculars decomposition and 16 text features against every score. |
| `tests/test_strip_comments.py` | Tests the comment and docstring stripper. |

### Documents (`results/feedback/`)

| File | What it is |
|---|---|
| `README.md` | This file. |
| `DETECTOR_FORMULAS.md` | How the two detectors compute their scores, what each variable means, what separates 2022 from later years, where the detectors agree, what contributes to each score. |
| `VERIFICATION.md` | The checks and their results. |

### Data files (`results/feedback/`)

| Group | Files | Contents |
|---|---|---|
| Enumeration | `enum_year_language.csv`, `enum_year_language_ext.csv`, `enum_types_per_language.csv`, `enum_repo_year_language.csv`, `enum_exclusion_reasons.csv` | Whole-dataset counts, all languages (context). |
| Python enumeration | `enum_python_year.csv`, `enum_python_repo_year.csv`, `enum_python_exclusion_reasons.csv` | Python files candidate / included / scored / in band, and why files were dropped. |
| Language by repo | `repo_language_share_sloc_wide.csv`, `repo_language_breakdown.csv`, `repo_main_language_counts.csv` | Share of each language per repo. |
| Analysis set | `analysis_set_python_band.csv`, `band_counts.csv` | The 2,592 files and the effect of other band choices. |
| Raw statistics | `raw_stats_python_file_by_year.csv`, `raw_stats_band_file_by_year.csv`, `raw_stats_*_repo_by_year.csv`, `repo_sizes_*.csv` | Mean, median, std, min, max. |
| Test vs source | `test_vs_src_python.csv`, `test_vs_src_band.csv`, `test_share_*.csv` | Detector scores and sizes by test/source. |
| Detector features | `detector_features_2022_vs_later.csv`, `detector_features_by_year.csv`, `detector_feature_spearman.csv` | AUC and effect sizes, per-year means with repo-resampled intervals. |
| Threshold curves | `threshold_curves.csv`, `figs/threshold_curves_*.png`, `figs/score_cdf_*.png` | Share flagged against threshold. |
| Link between detectors | `link_file_correlation.csv`, `link_repo_correlation.csv`, `link_repo_means_*.csv`, `link_matched_thresholds.csv`, `link_matched_by_year.csv`, `link_year_profile_similarity.csv`, `link_threshold_grid.csv`, `link_best_threshold_pairs.csv`, `figs/link_*.png` | Correlation, matched cut-offs, year profiles, best pairs. |
| Contradictions | `detector_contradictions.csv` | Files the two detectors disagree on. |
| 2022 calibration | `calibration_2022_anchored_python_scopes.csv`, `calibration_2022_why_flagged.csv`, `calibration_2022_confounders.csv` | 2022-anchored cut-offs and why 2022 is flagged. |
| Score drivers | `drivers_python_band_features.csv`, `drivers_feature_correlations.csv`, `drivers_linear_models.csv`, `drivers_leave_year_out.csv`, `drivers_binoculars_decomposition.csv` | Text features and the Binoculars split. |
| Strict code | `file_level_nocomments.csv`, `comments_vs_no_comments.csv`, `line_plot_python_30_300_nocomments.csv` | The comment-free dataset and its comparison. |
| Line plots | `line_plot_python_30_300.csv`, `line_plot_python_all.csv`, `figs/line_plot_*.png`, `figs/comments_vs_no_comments.png` | Mean and median per year, both detectors. |
| History | `history_file_level.csv`, `history_commit_level.csv`, `history_repo_level.csv`, `history_year_summary.csv`, `history_file_year_summary.csv`, `history_python_band_year_summary.csv` | Git history of Python files. |

---

## 5. Overall findings (Python only)

Years are 2022 / 2023 / 2024 / 2025 / 2026 in every row.

### The data

| Row | 2022 / 2023 / 2024 / 2025 / 2026 |
|---|---|
| Python files scored | 76 / 252 / 422 / 2,916 / 235 |
| Files in the analysis set | 55 / 122 / 309 / 1,973 / 133 |
| Repos with Python files | 1 / 15 / 13 / 20 / 1 |
| Median SLOC per file | 72 / 40 / 66 / 118 / 101 |
| Mean SLOC per file | 104 / 95 / 102 / 205 / 325 |
| Test-file share | 21% / 29% / 30% / 42% / 34% |
| Project length in days | 85 / 195 / 214 / 215 / 81 |

The 3,901 Python files are 26% of the 15,290 scored files, and Python is the main language of 25 of the 73 repos (1 / 2 / 3 / 19 / 0 by year; `repo_main_language_counts.csv`). Most 2023 Python candidates (4,199 of 4,583) were never scored because they sat in `venv` or `site-packages`.

### 1. Without comments, 2022 is the lowest year for both detectors

On the same 2,590 files, scored with and without comments and docstrings:

| Row | 2022 / 2023 / 2024 / 2025 / 2026 |
|---|---|
| DroidDetect mean, code + comments | 0.58 / 0.74 / 0.90 / 0.71 / 0.43 |
| DroidDetect mean, strict code | 0.61 / 0.76 / 0.86 / 0.79 / 0.78 |
| Binoculars mean, code + comments | 0.056 / 0.075 / 0.100 / 0.089 / 0.024 |
| Binoculars mean, strict code | 0.057 / 0.097 / 0.124 / 0.103 / 0.090 |

(Binoculars shown as `1 - score`, higher = more AI-like.) With comments, 2026 looks the least AI-like year. Strict code removes that dip and leaves 2022 lowest for both detectors, so the 2026 dip was a comment effect. Comments do not move the scores in one direction: the Droid mean changed by +0.02, +0.02, -0.05, +0.08 and +0.35 across the five years (`comments_vs_no_comments.csv`). 2022 and 2026 are one repo each.

### 2. The two detectors move together by repo and year, but not by file

| Row | Value |
|---|---|
| Spearman, per file | 0.22 |
| Spearman, per repo | 0.45 |

The per-repo figure uses the 36 repos with at least 10 band files; across years the profiles of the two detectors correlate 0.59-0.93 at matched cut-offs (`link_year_profile_similarity.csv`, five points, descriptive). Inverting Binoculars only flips the sign.

**Matched thresholds** (`link_matched_thresholds.csv`): the cut-offs that flag the same share of files are Droid >= 0.999 and Binoculars <= 0.776 for 5%; 0.997 and 0.811 for 10%; 0.949 and 0.867 for 25%; 0.773 and 0.921 for 50%. At 50% the two flag 1,296 files each and agree on 743 (independence would give 648). The best repo-level agreement (Spearman 0.54) is Droid >= 0.90 with Binoculars <= 0.875; the best file overlap (Jaccard 0.45) is Droid >= 0.725 with Binoculars <= 0.925.

### 3. How the detectors get their answers

| Row | Value |
|---|---|
| Variance share, numerator | 2.05 |
| Spearman of perf_logppl and xppl | 0.96 |

Binoculars is `perf_logppl / xppl`. In a variance split of its logarithm the numerator contributes 2.05 times the score's variance and the denominator -1.05, because the two are almost the same number (Spearman 0.96). The score therefore measures where the performer departs from what the observer expects, not how predictable the code is. DroidDetect has no readable internal features.

Which piece separates 2022 from 2023-25 (AUC, 55 vs 2,404 band files; 0.5 = nothing):

| Row | AUC |
|---|---|
| AUC droid_p_ai | 0.69 |
| AUC bino_score | 0.63 |
| AUC perf_logppl | 0.56 |
| AUC obs_logppl | 0.55 |
| AUC xppl | 0.48 |

What goes with a high score in this code (Spearman, band): Droid rises with file size (+0.30), comment-line share (+0.25), mean line length (+0.24) and longest line (+0.22), and falls with type-annotated functions (-0.24) and import-line share (-0.18). Binoculars rises (more human-like) with longer lines (+0.16) and longer identifiers (+0.14) and falls with more classes (-0.16).

| Row | Droid probability / Droid logit / Binoculars |
|---|---|
| Variance explained by text features | 29% / 33% / 10% |

These are associations, not causes. The 16 text features explain a third of Droid's score and only a tenth of Binoculars'.

### 4. The 2022 problem

Droid at its own 0.5 label flags a large share of every year, including 2022:

| Row | 2022 / 2023 / 2024 / 2025 / 2026 |
|---|---|
| Droid flagged at 0.5 | 64% / 80% / 95% / 80% / 42% |

Inside Python the 2022 flag rate rises with file size: 43% of 30-60 SLOC files against 89.5% of 120-300 SLOC files, and Spearman 0.48 between `droid_p_ai` and SLOC (the 2022 repo only). Source files are flagged more than test files (68% vs 53%). The flag rate also rises with comment density (Spearman +0.15, from 38% with no comments to 79% at 5-15% comments). No single cause was found.

A threshold anchored on 2022 (the cut-off that flags 5% of the 55 2022 band files: Droid > 0.912, Binoculars < 0.813):

| Row | 2022 / 2023 / 2024 / 2025 / 2026 |
|---|---|
| Droid flagged, 2022-anchored (5%) | 5.5% / 36.9% / 69.9% / 25.7% / 0.0% |
| Binoculars flagged, 2022-anchored (5%) | 5.5% / 5.7% / 11.7% / 11.3% / 3.0% |

At the 2022 extremes (Droid > 0.998, Binoculars < 0.75) 2022 flags 0%, and Droid flags 13.9% / 39.2% / 4.8% / 0.0% of the 2023-26 band files and Binoculars 3.3% / 3.9% / 3.2% / 0.0%. This is one repo, so it shows the method, not a result.

### 5. Test vs source (all Python files)

The test-file share rises from 21% to 42%. The mean Droid p(AI) of test vs source files is 0.55 vs 0.67 (2022), 0.76 vs 0.67, 0.93 vs 0.84, 0.75 vs 0.74 and 0.68 vs 0.47 (2026). The Binoculars score (high = human-like) is higher for tests in 2022, 2023, 2025 and lower in 2024 and 2026. There is no consistent direction.

### 6. Git history

Python repos only; commits counted only if they change a `.py` file; means are over repos (one repo in 2022 and 2026).

| Row | 2022 / 2023 / 2024 / 2025 / 2026 |
|---|---|
| Commits changing .py files | 844 / 119 / 103 / 525 / 413 |
| Lines added per commit | 55 / 84 / 111 / 155 / 260 |
| Share of file-touches on existing files | 0.81 / 0.63 / 0.67 / 0.80 / 0.86 |
| Deleted / added lines | 0.80 / 0.34 / 0.47 / 0.38 / 0.15 |

- **More lines per commit after 2022**: rises every year, from 55 to 260. This fits "post-AI means more lines of code".
- **Touching earlier files**: the share rises from 2023-24 to 2025-26 but 2022 is as high as 2025 (0.81 vs 0.80), so this does not separate a pre-AI from a post-AI period.
- **Deleted over added**: 2022 deleted the most (0.80; a translation project rewriting code), 2023-25 sit at 0.34-0.47 and 2026 at 0.15, so the latest work rewrites least.
- **Redundant code**: file-level SonarQube duplicated-line density (Python files) averages 54%, 20%, 38%, 19%, 17% by year (`history_repo_level.csv`, column `py_dup_density_file_mean`; Sonar measures exist for only 7 of the 15 repos of 2023). It is highest in 2022 and 2024, which does not support "more redundant code post-AI".
- **Authors per file** (blame): the top author owns 91% / 91% / 94% / 87% / 85% of surviving lines.
- **Project length** is a confound: the Python repos span 85 days (2022) and 81 days (2026) against about 195-215 days for 2023-25 (see the project-length row above), so absolute ages and counts are not comparable across years.

---

## 6. Limits to keep next to every number

- 2022 and 2026 are **one Python repo each**. They get no intervals and are descriptive.
- 2022 is a MATLAB-to-Python translation project; its language and purpose differ from the capstone repos.
- The 2022 and 2026 projects last 81-85 days; 2023-25 about 195-215.
- No label of any file as AI-written exists, so no score is a rate of AI use.
- Text-feature associations are not causes.
- History follows files by current path (a rename restarts a file's history); merge commits are skipped; author names are as committed.
- `git blame` is run with `-w`, so a whitespace-only edit does not take over the ownership of a line.
- "New file" in the history counts a path's first appearance in a Python commit.

---

## 7. Accuracy check: what was found and fixed

`VERIFICATION.md` lists 60 passing checks. They recompute the candidate count of each repo from `git ls-tree`; bytes, lines and SLOC of 250 random Python files from the git blobs; every raw statistic with the `statistics` module; language shares summing to 1; file-level detector scores from the raw SQLite chunk rows (300 Python files); each chunk's Binoculars score as perf/xppl; AUCs by brute-force pairwise counts; the 2022-anchored thresholds with `numpy.percentile`; repo means, matched-threshold counts and overlaps by direct filtering; commits per repo from `git log --name-only`; commits, added and deleted lines and authors per file from `git log`; blame from a fresh `git blame`; project lengths from `git log`; and the labelled number rows in this README.

Errors found and fixed along the way:

1. I had claimed a threshold at the 2022 extremes flags nothing in later years. That was wrong for Droid (all languages: it flags 6.0% / 8.1% / 1.6% / 0.4% of 2023-26 files). Fixed, and superseded by the Python-only table.
2. The checker grouped a repo name that appears in two years as one repo.
3. Git's default path-limited `git log` hides some side-branch commits; the checker now uses `--full-history`. The history numbers themselves were right.
4. The commit table first included commits that changed no Python file (which diluted "files touched per commit"); it now keeps only commits that change a `.py` file.
5. The all-language history showed a steady rise in the share of touches on existing files and falling duplication. Python alone shows neither, so those all-language claims were dropped.

---

## 8. Re-running and open items

```bash
.venv/bin/python scripts/24_descriptive.py
.venv/bin/python scripts/26_history.py
.venv/bin/python scripts/27_strip_and_rescore.py            # ~90 min; --export writes the CSV
.venv/bin/python scripts/27_strip_and_rescore.py --export
.venv/bin/python scripts/25_detector_analysis.py
.venv/bin/python scripts/29_threshold_link.py
.venv/bin/python scripts/30_score_drivers.py
.venv/bin/python scripts/28_verify_feedback.py              # last: checks everything, including this README
```

If plain `git` fails on the Xcode licence prompt, put `/Library/Developer/CommandLineTools/usr/bin` first on `PATH` (the scripts also call that git directly).

Open items:

- **New 2018-2021 and summer-2026 data**: pending from Scott and Gema; it would fix the one-repo years.
- **Metric substitutions**: swapping the Binoculars model pair or using `perf_logppl / obs_logppl` needs a rescore of the 2,592 files (about the same time as the strict-code run).
- **Strict-code run for other languages**: not done, by decision.
- Everything from this work is committed on the branch `feat/feedback-python-analysis` (branched from `feat/pr-overlap`).
