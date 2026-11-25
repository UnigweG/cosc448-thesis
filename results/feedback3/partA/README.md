# Round 3, Part A: does file size drive the DroidDetect curve? (notes 2-5)

Python only, DroidDetect only, **no SLOC band**, no new scoring. Scores are read from `data/detect/detect.sqlite`
(`files` table, `language = 'python'`); they match `results/detect/file_level.csv` exactly (SLOC identical, p(AI) max difference 1e-16).

## What was run

- `scripts/36_file_size_bins.py`: full file table, SLOC per year, k = 5 equal-count SLOC bins per year, p(AI) per bin,
  Spearman(SLOC, p(AI)), and a random baseline (1,000 random splits per year into 5 groups of the same sizes, seed 448).
- `scripts/37_size_adjusted_curve.py`: per-year mean / median p(AI) three ways: all files, 30-300 SLOC band (old view),
  size-adjusted (direct standardisation: pooled SLOC quintiles over all 3,901 files, equal weight 0.2 per stratum in every year).
  95% intervals: 2,000 file bootstrap resamples (seed 448).

## Counts (checked by assertion in script 36)

| year | files | repos | SLOC median | Q1-Q3 (IQR) | min-max | share in 30-300 |
|---|---|---|---|---|---|---|
| 2022 | 76 | 1 | 71.5 | 35-142 (107) | 6-440 | 0.72 |
| 2023 | 252 | 15 | 40 | 10-96.5 (86.5) | 1-1,297 | 0.48 |
| 2024 | 422 | 13 | 66 | 31-117 (86) | 1-1,779 | 0.73 |
| 2025 | 2,916 | 20 | 118 | 54-247 (193) | 1-4,869 | 0.68 |
| 2026 | 235 | 1 | 101 | 42-344 (302) | 5-3,411 | 0.57 |
| all | 3,901 | 50 | 102 | 46-221 (175) | 1-4,869 | 0.66 |

2023 and 2024 files are smaller; 2025 and 2026 larger with long tails. Bins per year: 2022 16/15/15/15/15 (**small, flagged**),
2023 51/51/50/50/50, 2024 85/85/84/84/84, 2025 584/583x4, 2026 47x5. Bins are rank-based, so sizes differ by at most one file;
with tied SLOC values the same SLOC can sit at the edge of two adjacent bins (e.g. 2023 bin 1 = 1-10, bin 2 = 10-24).
Per-bin SLOC ranges: `size_bins_by_year.csv`.

## Findings

**Size and p(AI) are related, mostly positively, and more strongly in later years.** Spearman(SLOC, p(AI)):

| 2022 | 2023 | 2024 | 2025 | 2026 | pooled | pooled, within-year ranks |
|---|---|---|---|---|---|---|
| 0.03 (p 0.78) | 0.12 (p 0.07) | 0.06 (p 0.21) | **0.30** (p < 1e-60) | **0.71** (p < 1e-35) | 0.22 | 0.28 |

The low Spearman in 2022-2024 hides a U-shape: the smallest bin (often < 25 SLOC: `__init__.py`, stubs) scores high, the
second bin lowest, then p(AI) rises with size (`figs/p_ai_by_size_bin.png`). In 2025 and 2026 the largest bin is near 0.9 / 0.84 mean
and spread shrinks as size grows (bigger files get confident, high scores).

**SLOC bins vs random equal splits** (`random_baseline.csv`, `figs/random_baseline_range.png`; empirical p = (1 + #random >= observed) / 1,001):

| year | range of bin means | random median (95th pct) | p (range) | Kruskal-Wallis H | random median (95th pct) | p (H) |
|---|---|---|---|---|---|---|
| 2022 | 0.298 | 0.139 (0.223) | 0.007 | 22.7 | 3.6 (9.1) | 0.001 |
| 2023 | 0.368 | 0.104 (0.179) | 0.001 | 19.1 | 3.4 (9.4) | 0.004 |
| 2024 | 0.202 | 0.057 (0.098) | 0.001 | 3.2 | 3.3 (9.8) | **0.51** |
| 2025 | 0.310 | 0.024 (0.041) | 0.001 | 423.9 | 3.4 (9.5) | 0.001 |
| 2026 | 0.585 | 0.095 (0.158) | 0.001 | 137.9 | 3.3 (9.2) | 0.001 |

0.001 is the floor with 1,000 draws (no random split reached the observed value). Size bins differ far more than random splits in
every year by the mean. 2024 is the exception on ranks: its medians are all about 0.99, and the mean gap comes from a minority of
small files with low scores, so the rank test (H) sees no difference.

**The per-year curve shape holds under size adjustment** (`curve_three_ways.csv`, `curve_three_ways_wide.csv`, `figs/curve_three_ways.png`):

| year | all files | 30-300 band | size-adjusted |
|---|---|---|---|
| 2022 | 0.640 | 0.584 | 0.660 |
| 2023 | 0.696 | 0.740 | 0.764 |
| 2024 | 0.868 | 0.900 | 0.896 |
| 2025 | 0.747 | 0.710 | 0.735 |
| 2026 | 0.540 | 0.432 | 0.525 |

(mean p(AI); medians in the CSV.) All three views rise to a 2024 peak, fall in 2025 and are lowest in 2026; 2024 is highest and 2026
lowest in every view. Adjustment moves years by at most 0.07 (2023, which has the most tiny files). The only order change is 2023 vs 2025:
2025 is above 2023 with all files (intervals 0.655-0.736 vs 0.737-0.756, just touching), below it in the band and size-adjusted views. So file size
affects individual scores but is **not what drives the year curve**. The 30-300 band pulls 2022 and 2026 down more than size
adjustment does, because the band also drops their large, high-scoring files.

## Caveats

- 2022 and 2026 are one repository each; their bins and curves describe one project, not a cohort. 2022 bins hold 15-16 files.
- Size-adjusted cells are thin in places: 2022 has only 5 files in the largest pooled stratum (267+ SLOC), 2024 has 22, 2023 has 21
  (`year_sloc_mix.csv`, counts in the script-37 output). Those cells get weight 0.2, so their few files count a lot.
- Bootstrap intervals resample files, not repos, so they understate uncertainty where files cluster in repos.
- Correlation only: size also goes with file kind (stubs, tests, generated code), which is Part B's territory.
- Empirical p-values are per year and uncorrected for the five years (all but 2024-H are at the 0.001 floor, so this does not matter).

## Files

| File | Contents |
|---|---|
| `file_table.csv` | all 3,901 files: year, repo, path, sloc, is_test, droid_p_ai, in_band_30_300 |
| `sloc_by_year.csv` | SLOC median, Q1, Q3, IQR, min, max, mean, share in 30-300, per year and overall |
| `file_size_bins.csv` | per file: within-year size bin (1-5) |
| `size_bins_by_year.csv` | per year and bin: n, SLOC range and median, p(AI) mean / median / sd, share >= 0.5, repos, small-bin flag |
| `spearman_sloc_p_ai.csv` | Spearman per year, pooled, pooled on within-year ranks |
| `random_baseline.csv` | observed vs random range of means and Kruskal-Wallis H, empirical p-values |
| `random_baseline_draws.csv` | the 1,000 random draws per year |
| `pooled_sloc_strata.csv`, `year_sloc_mix.csv` | pooled SLOC quintile edges; each year's share of files per stratum |
| `curve_three_ways.csv`, `curve_three_ways_wide.csv` | per-year mean, median, 95% interval per view; wide table with ranks |
| `figs/sloc_boxplot_by_year.png` | SLOC boxplot per year (log scale, n and median on each box, 30-300 band shaded) |
| `figs/sloc_histogram_by_year.png`, `sloc_histogram_counts.csv` | SLOC histogram per year (30 log-spaced bins, same bins in every panel, y = % of that year's files, median line, 30-300 band shaded); the CSV has the counts per bin |
| `figs/p_ai_by_size_bin.png` | p(AI) boxplots per size bin per year (bin range and n on the axis, Spearman in the title) |
| `figs/random_baseline_range.png` | null distribution of the range of group means vs the size bins, per year |
| `figs/curve_three_ways.png` | per-year mean and median p(AI), three views on one figure |

## Rerun

```
.venv/bin/python scripts/36_file_size_bins.py
.venv/bin/python scripts/37_size_adjusted_curve.py
```

Both are deterministic (seed 448; a second run reproduced the CSVs byte for byte). Runtime a few seconds each.
