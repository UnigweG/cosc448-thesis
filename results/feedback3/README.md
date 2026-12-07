# Meeting feedback, round 3 (COSC 448): file size, structure, mixing and comment-only detection

Source: the handwritten notes from the 18 Nov 2026 meeting. The plan and the agreed reading of each note are in `PLAN.md`. Every number below comes from the four part READMEs and their CSVs: `partA/README.md`, `partB/README.md`, `partC/README.md`, `partD/README.md`. Nothing in earlier `results/` folders was changed. The work is on branch `feat/feedback3` (uncommitted).

## Summary

**File size and code structure do not drive the year curve.** We used all 3,901 scored Python files (no SLOC cap). Bigger files do score higher, mostly in 2025-2026. But the DroidDetect year curve keeps its shape when years are reweighted to the same mix of file sizes: it peaks in 2024 and is lowest in 2026, and no year moves by more than 0.07 (Part A). Structure counts (classes, functions, methods, comments) add only 3-6 points of R² over year and size. Most variation is between files inside the same repo (77%), not between repos (10%) or years (13%) (Part B).

**DroidDetect's P(AI) is a yes/no signal, not a percentage.** In the DroidCollection test split we added human code to 200 files DroidDetect calls AI. Even with whole human files making up 75% of the code, the mean P(AI) only falls from 0.985 to 0.85-0.87, and 76-80% of files stay above the matched threshold of 0.773. Human *comments* move the score more than human code does (Part C).

**Comment text is called AI more in later years.** The comments of the most-commented files, scored on their own by ZeroGPT, rise year by year: 0 of 8 files are called AI in 2022 and 8 of 8 in 2025 and 2026. This broadly agrees with DroidDetect's code scores (Spearman 0.56). All 14 disagreements are DroidDetect calling the code AI while ZeroGPT calls the comments human, mostly in 2022 and 2023 (Part D).

## Notes from 18 Nov and where each is answered

| # | Note (agreed meaning) | Part | Figure | Finding |
|---|---|---|---|---|
| 1 | Put only the comments through a text detector | D | `partD/figs/zerogpt_vs_droid_by_year.png` | ZeroGPT mean AI% on comment-only text: 0.0 (2022), 38.5, 71.8, 99.8, 94.1 (2026). It agrees with DroidDetect on 26 of 40 files. |
| 2 | Is file size affecting the curve? | A | `partA/figs/curve_three_ways.png` | No. The curve keeps its shape after size adjustment (2024 highest, 2026 lowest in all three views), and no year moves by more than 0.07. |
| 3 | All Python files from all years, no 30-300 cap | A, B, D | n/a | All 3,901 scored Python files are used: 76 / 252 / 422 / 2,916 / 235. |
| 4 | Distribution of Python lines of code by year | A | `partA/figs/sloc_boxplot_by_year.png` | Median SLOC: 71.5 / 40 / 66 / 118 / 101. 2023 and 2024 files are smaller; 2025 and 2026 are larger, with long tails. |
| 5 | Equal-count size bins per year vs random selection | A | `partA/figs/p_ai_by_size_bin.png`, `partA/figs/random_baseline_range.png` | Size bins differ more than 1,000 random equal splits in every year on the mean (p ≤ 0.007). 2024 is not different on ranks (p 0.51). |
| 6 | Accuracy is yes/no AI, maybe not a percentage of AI | C, D | `partC/figs/code_mix_versions_compare.png` | Confirmed for DroidDetect: at 75% human code it still averages 0.85-0.87 (a proportional score would be about 0.25). ZeroGPT on comments is also nearly all-or-nothing (37 of 40 scores are ≤ 8.4% or ≥ 96.6%). |
| 7 | DroidCollection: add human code to a file and see whether P(AI) changes; do code and comment shares change the decision? | C | `partC/figs/code_mix_curves.png`, `partC/figs/code_mix_versions_compare.png`, `partC/figs/comment_mix.png` | Adding human code lowers P(AI) only slightly. Swapping in human comments lowers it by 0.16 and adding them by up to 0.22. Adding the same amount of AI comments changes nothing. |
| 8 | How does it change with classes, functions, lines and task? | B, C | `partB/figs/binned_pai_counts.png`, `partB/figs/repo_pai_by_year.png`, `partC/figs/breakdown_curves.png` | Weak to moderate links (comment lines 0.29, methods 0.23, SLOC 0.22). Task (repo) explains about as much as year. In DroidCollection, short files and some sources react more. |

## Part A: file size (notes 2-5)

All 3,901 Python files, with no new scoring. Details are in `partA/README.md`.

- **SLOC by year:** median 71.5 (2022), 40, 66, 118, 101 (2026). In every year 48-73% of files are in the old 30-300 band (`partA/sloc_by_year.csv`, `partA/figs/sloc_boxplot_by_year.png`).
- **Spearman(SLOC, P(AI)):** 0.03 (2022), 0.12, 0.06, **0.30** (2025), **0.71** (2026); pooled 0.22. In 2022-2024 the weak values hide a U-shape: the smallest files (stubs, `__init__.py`) score high, the second bin lowest, then P(AI) rises with size (`partA/figs/p_ai_by_size_bin.png`).
- **Size bins vs random splits:** 5 equal-count bins per year, compared with 1,000 random equal splits. The range of bin means is bigger than random in every year (p = 0.007 in 2022, 0.001, the floor, in the others). On Kruskal-Wallis H, 2024 is not different (p 0.51), because nearly all 2024 medians are about 0.99 (`partA/random_baseline.csv`).
- **Year curve three ways** (mean P(AI); `partA/curve_three_ways.csv`, `partA/figs/curve_three_ways.png`):

  | Year | All files | 30-300 band | Size-adjusted |
  |---|---|---|---|
  | 2022 | 0.640 | 0.584 | 0.660 |
  | 2023 | 0.696 | 0.740 | 0.764 |
  | 2024 | 0.868 | 0.900 | 0.896 |
  | 2025 | 0.747 | 0.710 | 0.735 |
  | 2026 | 0.540 | 0.432 | 0.525 |

  The only order change is 2023 vs 2025. **File size affects individual scores but does not drive the year curve.**

## Part B: structure and task (note 8)

All 3,901 files parsed with `ast` (one deliberately broken test file failed). Class and function counts match SonarQube on all 3,898 files it measured. Details are in `partB/README.md`.

- **Correlations with P(AI)** (pooled Spearman): comment lines 0.29, methods 0.23, SLOC 0.22, defs 0.22, classes 0.16, functions −0.04. Holding SLOC fixed, only comment lines (+0.20), methods (+0.16), inline comments (+0.14) and functions (−0.16) keep a link (`partB/spearman_pai_vs_counts.csv`, `partB/figs/binned_pai_counts.png`).
- **Regression** (logit P(AI), year fixed effects, repo-clustered SEs): R² 0.210, against 0.130 for year alone and 0.148 for year plus log SLOC. The counts add 3-6 points. In the per-100-SLOC model, bigger files and files with more methods and comments per line score higher (`partB/regression_*.csv`).
- **Task = repo** (`partB/variance_repo_vs_year.csv`, `partB/figs/repo_pai_by_year.png`): variance of logit P(AI) is 13.0% year, 9.8% repo within year and 77.3% between files within a repo (ICC 0.158). For 2023-2025 only, it is 9.7% / 10.6% / 79.7%.

## Part C: DroidCollection mixing (notes 7, 6, 8)

DroidCollection **test split only** (DroidDetect was trained on the train split): 8,440 Python candidates (30-300 SLOC, parse, at least one def/class), all scored. The scorer reproduces stored student scores exactly (15/15). The threshold is **0.773**, the round-1 matched cut. Details are in `partC/README.md`.

- **Pools** (chosen by DroidDetect's score, not the dataset label): AI pool (≥ 0.773) 5,014 files; human pool (≤ 0.05) 1,185 files. Base files: 200 sampled from the AI pool across 11 sources, mean P(AI) 0.985.
- **Code mixing** (human share of final SLOC 0/10/25/50/75%; appended at the end, or spliced between top-level defs). It was run twice:
  - (a) with functions cut out of human-pool files;
  - (b) with whole human files that each score ≤ 0.05 (`partC/code_mix_versions_comparison.csv`, `partC/figs/code_mix_versions_compare.png`).

  | Human share | append (a) | append (b) | splice (a) | splice (b) |
  |---|---|---|---|---|
  | 0% | 0.985 | 0.985 | 0.985 | 0.985 |
  | 10% | 0.975 | 0.961 | 0.948 | 0.923 |
  | 25% | 0.960 | 0.946 | 0.920 | 0.896 |
  | 50% | 0.926 | 0.909 | 0.886 | 0.864 |
  | 75% | 0.910 | 0.874 | 0.863 | 0.846 |
  | Still ≥ 0.773 at 75% | 88.0% | 80.0% | 77.0% | 76.0% |

  With whole files, 71% (append) and 59% (splice) of files never drop below 0.773 by 75% human. The whole-file version is only slightly steeper than the function version (`partC/code_mix_wholefile_crossing_summary.csv`).
- **Comment mixing** (code fixed, all 200 files; `partC/comment_mix_summary.csv`, `partC/figs/comment_mix.png`):
  - Stripping comments: −0.020.
  - Swapping AI comments for human ones: −0.156 (31% drop below the cut).
  - Adding human comments to 10/25/50% of SLOC: −0.116 / −0.221 / −0.218 (up to 46.5% drop below).
  - Adding the same amount of AI comments: −0.018 / +0.001 / +0.007.
- **Breakdown** (`partC/breakdown_by_group.csv`, `partC/figs/breakdown_curves.png`): short files (30-40 SLOC) drop more under splicing than long ones (−0.13 vs −0.06 at 50%). TheVault sources are the most sensitive to comments and Codeforces/TACO the least. Class and def differences are small, and several source groups have only 1-6 files.
- **Accuracy (step 13):** the median per-file slope is −0.02 to −0.13 per 100% human, against −0.985 for a proportional score. 61-79% of mixed scores are below 0.1 or above 0.9. When a file's score falls by more than 0.05, about three quarters of the drop comes in one step. **P(AI) behaves as "contains AI-looking code: yes/no", not as a percentage of AI** (`partC/accuracy_graded_vs_flip*.csv`).

## Part D: comments only, through ZeroGPT (note 1)

For each file, all comments and docstrings were extracted, without licence headers, pragmas or commented-out code; names were kept. The 20 most-commented files per year were prepared (100 texts of 250-5,000 characters), and the first 8 per year in a round-robin order (40 texts) were scored on ZeroGPT on 2026-11-24. Details are in `partD/README.md`.

| Year | n | Mean AI% | Median | Called AI (≥ 50%) | DroidDetect mean, same files |
|---|---|---|---|---|---|
| 2022 | 8 | 0.0 | 0.0 | 0/8 | 0.74 |
| 2023 | 8 | 38.5 | 4.2 | 3/8 | 0.92 |
| 2024 | 8 | 71.8 | 99.0 | 6/8 | 0.98 |
| 2025 | 8 | 99.8 | 100.0 | 8/8 | 0.95 |
| 2026 | 8 | 94.1 | 97.7 | 8/8 | 0.81 |
| All | 40 | 60.8 | 97.4 | 25/40 | 0.88 |

- **Spearman with DroidDetect:** 0.56 over all 40 files (p 0.0002), and 0.54 within years (2023-2026). In 2022 it is undefined, because ZeroGPT gives all 8 files 0% (`partD/zerogpt_vs_droid_spearman.csv`).
- **Yes/no agreement** (ZeroGPT ≥ 50 vs DroidDetect ≥ 0.5): 26 of 40 files. All 14 disagreements are DroidDetect AI / ZeroGPT human: 7 in 2022, 5 in 2023 and 2 in 2024. At the 0.773 cut, 27 of 40 agree (`partD/zerogpt_vs_droid_agreement.csv`).
- **Pre-ChatGPT 2022:** ZeroGPT scores every 2022 comment text 0%, while DroidDetect scores the same code 0.49-0.84. This fits round 1's observation that DroidDetect flags much of the 2022 code.

## Choices and caveats

- **Part D uses the most-commented files only.** It is not a random sample, so the results describe heavily commented files, not each year. There are 8 texts per year, and 29 of the 40 scored texts were cut to 5,000 characters.
- **ZeroGPT is the only usable comment detector.** GPTZero switched to model 3.3b after the first two texts. That model is unreliable: the same text scored 0% on 5.0b and 100% on 3.3b, and a passage from an 1813 novel scored 100%. Only two GPTZero 5.0b scores exist (0% and 4%); none are used in the tables.
- **2022 and 2026 are one repo each.** Their year results describe one team, and their year and repo effects cannot be separated (Parts A, B, D).
- **2023 is thin per repo.** Several 2023 repos have only 1-2 Python files, so repo means there are noisy (Part B).
- **"AI" in Part C means "DroidDetect says AI".** Pools were chosen by DroidDetect's own score, as agreed. The AI pool is 78% machine-generated by label; the human pool is 98% human-written.
- **The human material in the Part C mixing is not perfectly clean:**
  - Functions cut out of human files score 0.665 on their own.
  - Whole human files score ≤ 0.05 one at a time, but joined they score higher (median 0.02 for 1 file, 0.13 for 2, 0.5-0.8 for 6 or more). So the "human part alone ≤ 0.05" check holds for 70% of cases at 10% human and for none at 75%.
  - On the clean cases (up to 50% human), half-human files still average 0.81-0.93.
  - Synthetic mixing is not how students actually co-write code with AI.
- **DroidCollection may overlap with DroidDetect's training data:** the test split was used, but tasks and templates may still be shared with the train split.
- **Confidence intervals resample files, not repos**, so they understate uncertainty where files cluster within repos (Part A). The Part B regressions use repo-clustered standard errors.
- **No labels for the student code:** the student files are not labelled, so every student-data result shows what the detectors respond to, not who wrote the code.

## How to rerun

From the repo root with the project venv. Seed 448 throughout. Scoring runs on Apple MPS and resumes from where it stopped.

```
# Part A: file size (seconds)
.venv/bin/python scripts/36_file_size_bins.py
.venv/bin/python scripts/37_size_adjusted_curve.py
# Part B: structure and task (about 10 s)
.venv/bin/python scripts/38_structure_counts.py
.venv/bin/python scripts/39_structure_task_analysis.py
# Part D: comment texts, then (after ZeroGPT scores are entered in partD/tracking.csv) the analysis
.venv/bin/python scripts/40_extract_comments.py
.venv/bin/python scripts/41_comments_detector_analysis.py
# Part C: first put data/test-00000-of-00001.parquet from the Hugging Face dataset project-droid/DroidCollection
# (65 MB) in data/droidcollection/raw/data/
.venv/bin/python scripts/50_dc_prepare.py
.venv/bin/python scripts/51_dc_score.py --kind candidate        # 8,440 candidates (~16 min)
.venv/bin/python scripts/52_dc_pools_and_mixes.py
.venv/bin/python scripts/51_dc_score.py                         # code and comment mixes (~9 min)
.venv/bin/python scripts/53_dc_mixing_analysis.py
.venv/bin/python scripts/54_dc_human_part_check.py
.venv/bin/python scripts/55_dc_wholefile_mixes.py --candidates
.venv/bin/python scripts/51_dc_score.py --kind wf_short_candidate  # short human files (~3 min)
.venv/bin/python scripts/55_dc_wholefile_mixes.py --mixes
.venv/bin/python scripts/51_dc_score.py                         # whole-file mixes (~9 min)
.venv/bin/python scripts/56_dc_wholefile_analysis.py
```

Note: `40_extract_comments.py` rewrites `partD/tracking.csv` with empty score columns. Do not rerun it after scoring unless the filled sheet is backed up first.

## Not done / next

- **Part D, remaining texts:** 60 of the 100 prepared texts (`score_order` 41-100) have no ZeroGPT score. No second comment detector was usable.
- **Part C at 75% human:** there is no clean test at 75%, because there are no long enough single human files that score ≤ 0.05.
- **Small breakdown groups:** several Part C breakdown groups by source have only 1-6 files.
- **One-repo years:** 2022 and 2026 still need more repos. The extra 2018-2021 and summer-2026 data from earlier rounds is still pending.
- **Commit:** nothing in round 3 is committed or pushed yet.
