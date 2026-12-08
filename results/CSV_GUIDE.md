# 📂 What is in the folder? A guide to the CSVs

**Project:** COSC 448 thesis, AI-assisted code in student capstone repos
**Data:** 73 repos across 5 cohorts (2022 baseline, 2023-25 main, 2026 capstone)
**Files:** 19 (17 CSVs and 2 short write-ups)

> **Read this first.** Nothing here labels a student's work as "AI". The detector scores and the PR overlap are *signals*, and every file explains its own caveats. The 2022 repos (pre-AI-tools) are the reference point. 2022 has only 4 repos and 2026 has only 1, so those years are descriptive only.

---

## 🗺️ The map

| Group | Question it answers | Files |
|---|---|---|
| 🟦 **SonarQube** | How big and how clean is each repo's code? | 3 |
| 🟪 **AI detectors** | Does the code *look* machine-written? | 10 |
| 🟩 **PR file overlap** | Do later PRs keep re-touching the same files? | 5 + findings |
| 🟨 **Comments vs no comments** | Does removing comments change the DroidDetect score? | 4 + figures |
| 📝 **Write-ups** | Plain-language summaries | 2 |

---

## 🟦 1. SonarQube (code quality, per repo)

One row per repo. Standard SonarQube measures: size, complexity, bugs, code smells, duplication, ratings.

| File | Rows | What it is |
|---|---|---|
| `sonarqube_metrics.csv` | 68 | The 2023, 2024 and 2025 repos. |
| `sonar_2022.csv` | 4 | The 2022 baseline repos, same columns. |
| `sonar_2026.csv` | 1 | The 2026 capstone repo, same columns. |

**Handy columns:** `sq_ncloc` (lines of code), `sq_complexity`, `sq_cognitive_complexity`, `sq_code_smells`, `sq_bugs`, `sq_duplicated_lines_density`, `sq_sqale_debt_ratio`.
**Tip:** stack the three files to get all 73 repos.

---

## 🟪 2. AI detectors (per file and per repo)

We scored source files with two local, offline detectors:

- **Binoculars-style score** (Qwen2.5-Coder pair): **lower means more AI-like**. There is no threshold, and it is only comparable within this run.
- **DroidDetect** (`droid_p_ai`, `droid_label`): a classifier's probability that code is machine-generated.

> ⚠️ **Caution:** DroidDetect labels about **59% of the 2022 (pre-AI) files as AI**. It is not calibrated for student code, so don't read it as "x% of the code is AI". Compare against the 2022 baseline instead.

### The files

| File | Rows | What it is |
|---|---|---|
| `detect_file_level.csv` | 15,290 | ⭐ **Main file.** One row per scored file, all years, with every detector score. |
| `detect_file_level_2022.csv` … `_2026.csv` | 448 / 3,682 / 5,500 / 4,911 / 749 | The same table split by year, in case you only need one cohort. |
| `detect_repo_level.csv` | 73 | ⭐ One row per repo: file counts, plus means, medians and spreads of each score. Best for repo-versus-repo comparisons. |
| `detect_file_inventory.csv` | 74,098 | Every candidate file we *considered*, with `included` yes/no and the `reason` it was dropped (generated, vendored, minified, too small, binary…). Shows exactly what was and wasn't scored. |
| `detect_sonar_file_measures.csv` | 16,173 | Per-file SonarQube measures (complexity, smells, dead code) that can be joined to the file-level scores. C# files have no Sonar measures. |

### Columns worth knowing in `detect_file_level.csv`

| Column | Meaning |
|---|---|
| `year`, `repo`, `path` | Which file. |
| `language`, `sloc`, `is_test` | Size and type. |
| `bino_score` | Binoculars score. **Lower = more AI-like.** |
| `bino_score_percentile` | Rank within this run only. |
| `droid_p_ai` | DroidDetect probability of AI (0-1). |
| `droid_label` | `MACHINE_GENERATED` when `droid_p_ai >= 0.5`. |
| `detector_language_supported` | `no` for MATLAB, SQL, HTML and CSS: scored, but less reliable. |

---

## 🟩 3. PR file overlap (is the later-term work "redo"?)

**The idea:** the TAs noticed that students open few PRs early in the term and many late, and suspected the late PRs are partly AI redoing earlier work. For each merged PR we measure *what share of its files were also touched by other PRs merged in the previous 14 or 28 days*.

| File | Rows | What it is |
|---|---|---|
| `pr_overlap_pr_level.csv` | 12,971 | ⭐ One row per merged PR: files changed, overlap shares (14 and 28 days), flags such as release PR or non-default branch. |
| `pr_overlap_repo_level.csv` | 73 | One row per repo: PR counts, average overlap, first-half versus second-half PR counts (term shape). |
| `pr_overlap_weekly.csv` | 1,981 | One row per repo per week: PR count and average overlap. For plotting a term's shape. |
| `pr_overlap_year_comparison.csv` | 40 | ⭐ The year-versus-year table with 95% intervals (resampling whole repos). **Start here for the headline answer.** |
| `pr_overlap_year_summary.csv` | 225 | Median and mean of each repo-level metric per year. |

### 🔑 What it found

| Year | Mean 28-day overlap (code files) |
|---|---|
| 2022 (baseline) | **0.71** |
| 2023 | 0.75 |
| 2024 | 0.67 |
| 2025 | 0.69 |
| 2026 | 0.71 |

- Overlap is **high in every year, including the pre-AI baseline**, and the intervals overlap. There is **no evidence of a difference** at this resolution.
- "Few PRs early, many later" **is real**, but it also appears in 2022, so it is normal for this course.
- Overlap cannot tell **AI redo** from bug fixes, refactors or review rounds. At best it is an upper bound.
- Release PRs (`dev` → `main`) score higher, so `integration_pr` is flagged and the `*_excl_integration` columns remove them.
- **Empty means undefined, not zero.** A PR with no other PR in its window has no history to overlap with.

---

## 📝 4. Write-ups (Markdown)

| File | What it is |
|---|---|
| `pr_overlap_FINDINGS.md` | The PR-overlap results set against the TAs' claims, with discussion questions for the meeting. |
| `detect_RUN_SUMMARY.md` | How the 7.6-hour detector run went: counts, decisions, caveats. Read the **Caveats** section before analysing. |

---

## 🟨 5. Feedback round 2: comments vs no comments (`results/feedback2/`)

DroidDetect only, Python files with 30-300 lines (2,592 files). Each file is scored three ways: as committed (`all_comments`), with docstrings, header and big comment blocks removed (`inline_only`), and with every comment removed (`no_comments`). Read `feedback2/README.md` first; it lists the caveats (2022 and 2026 are one repo each, KS p-values are optimistic).

| File | Rows | What it is |
|---|---|---|
| `feedback2/file_level_variants.csv` | 7,772 | ⭐ One row per file per variant: `variant`, `droid_p_ai`, `droid_logit_ai`, `sloc` (after stripping), `orig_sloc`, `is_test`. |
| `feedback2/variant_by_year_summary.csv` | 15 | Files, mean, std, median, quantiles and IQR per variant and year. The table behind the mean/median line plot. |
| `feedback2/ecdf_summary.csv` | 15 | The same plus `share_ge_0.5`, `share_ge_0.9` and the KS distance and p-value against 2022. Explained in `feedback2/CUMULATIVE_GRAPHS.md`. |
| `feedback2/variant_failures.csv` | 4 | The 2 files (×2 variants) too short after stripping to be scored. |

The graphs are in `feedback2/figs/` (per-file graphs per year, cumulative graphs, mean/median per year). `feedback2/CODE_DETECTORS.md` is a write-up of other open-source code detectors (nothing run).

---

## 🧭 Quick start: which file for what?

| If you want to… | Open |
|---|---|
| Compare repos on code quality | `sonarqube_metrics.csv` (+ `sonar_2022.csv`, `sonar_2026.csv`) |
| Compare repos on AI-likeness | `detect_repo_level.csv` |
| Inspect individual files | `detect_file_level.csv` |
| Check what was excluded and why | `detect_file_inventory.csv` |
| See the PR-overlap headline | `pr_overlap_year_comparison.csv` |
| Plot a team's term | `pr_overlap_weekly.csv` |
| Drill into single PRs | `pr_overlap_pr_level.csv` |
| See what removing comments does to the scores | `feedback2/file_level_variants.csv`, `feedback2/ecdf_summary.csv` |

## ⚠️ Limits to keep in mind

1. **2022 = 4 repos, 2026 = 1 repo.** Treat comparisons involving them as descriptive.
2. **No ground truth.** Nobody has labelled which code is AI-written, so scores can't be turned into "% AI" without a calibration.
3. **Student code.** `detect_file_inventory.csv` lists student file paths, so check with Dr. Hui before sharing it beyond the team.
4. **No tests were run.** Everything is descriptive.
