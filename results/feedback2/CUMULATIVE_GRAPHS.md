# Cumulative graphs: what function, and why these statistics

All numbers here are DroidDetect `p(AI)` for Python files with 30-300 SLOC. Figures are in `figs/`; the numbers behind them are in `ecdf_summary.csv`.

## The function: the empirical cumulative distribution function (ECDF)

For one group of files (say, every Python file of 2024 in the `no_comments` variant) with scores s₁ … sₙ:

**F(x) = (number of files with score ≤ x) / n**

So F(0.8) = 0.30 means "30% of that year's files score 0.8 or less", which is the same as "70% score above 0.8".

In code (`ecdf()` in `scripts/35_variant_plots.py`):

```python
x = np.sort(scores)                     # the scores, smallest first
y = np.arange(1, len(x) + 1) / len(x)   # 1/n, 2/n, ..., 1
ax.step(x, y, where="post")             # flat until the next score, then a jump of 1/n
```

Nothing is fitted, smoothed or binned. Every file is one step of height 1/n. The line is drawn from (0, 0) to (1, 1) so every curve spans the full axis.

## How to read one

- **Further right = more AI-like.** If one year's curve sits to the right of another's, that year's files score higher across the whole range, not only on average. (Careful: a curve that is *lower* on the page is the one further right.)
- **Where a curve crosses the dotted line at height 0.5 is the median.** The dot on each curve marks it.
- **A steep part** means many files have nearly the same score. DroidDetect piles files up near 1, which shows as a near-vertical climb at the right edge (very visible for 2024).
- **A flat part** means no files in that score range.
- **Height at a cut-off:** read the curve at x = 0.5 or 0.9. **1 − F(x)** is the share of files a threshold at x would flag. So one ECDF holds every threshold curve at once, without having to pick a threshold. That fits the meeting's "do not classify".
- **Two curves crossing** means the groups differ in shape, not just in level, for example more very low and more very high scores.

## The graphs made

| File | Lines | Question it answers |
|---|---|---|
| `ecdf_droid_overall_by_year.png` | one per year | How is the DroidDetect score of *all* that year's files spread, as committed? |
| `ecdf_droid_all_comments_by_year.png`, `..._inline_only_by_year.png`, `..._no_comments_by_year.png` | one per year | The same question once per comment variant. Does the year-to-year picture survive when comments are removed? |
| `ecdf_droid_<year>_by_variant.png` (one per year) | one per variant | Within one year, how much does removing comments move the distribution, and in which direction? |
| `ecdf_droid_grid.png` | all of the above on one page | Overview for the meeting |

"Overall" is the `all_comments` variant: the files as committed, which is what the detector normally sees. Every legend shows the number of files behind each line.

## Why an ECDF instead of (or next to) the mean-per-year line plot

1. **DroidDetect's score is skewed and saturates.** Many files sit at 0.95-1.0. A mean is pulled by that pile-up and hides whether the rest of the distribution moved. The ECDF shows every file.
2. **Years have very different sizes** (55 files in 2022, 1,973 in 2025). The ECDF is a *share*, so every year runs from 0 to 1 and the curves compare directly. A histogram of counts could not do that.
3. **No bins.** A histogram changes shape with the bin width. The ECDF has no choice to make.
4. **It contains the threshold curves.** 1 − F(x) is "share flagged at threshold x".
5. **It supports a standard test.** The Kolmogorov-Smirnov (KS) distance is the largest vertical gap between two ECDFs: 0 (identical) to 1 (no overlap).

## The statistics in `ecdf_summary.csv`, and why each one

One row per (variant, year).

| Column | What | Why we use it |
|---|---|---|
| `files` | number of files | Every other number depends on it. 2022 and 2026 are one repository each. |
| `mean`, `std` | average and spread | They match the line plots. The mean is sensitive to the pile-up near 1. |
| `median` | middle file (the curve at 0.5) | Robust: half the files are above it whatever the tail does. Better than the mean for a skewed score. |
| `p10`, `p25`, `p75`, `p90` | the score below which 10 / 25 / 75 / 90% of files fall | They describe shape: is the low tail moving, the high tail, or both? |
| `iqr` | p75 − p25 | A robust spread: how different the middle half of files are. |
| `share_ge_0.5`, `share_ge_0.9` | share of files at or above 0.5 (DroidDetect's own cut-off) and 0.9 | The ECDF read at two thresholds, for people who want one number. Descriptions, not labels. |
| `ks_distance_vs_2022`, `ks_pvalue_vs_2022` | KS distance and p-value against 2022, within the same variant | One number for "how different is this year's whole distribution from the earliest year". |

**Caveats on the KS p-value:** it assumes files are independent, but files from the same repo (same students, same style) are not, so p-values are too optimistic (nearly all are ≈ 0 here, which says little). Use the **distance** as a description. The 2022 baseline is one repository, so any comparison to 2022 is a comparison with one student project.

## The other graphs this round (not cumulative)

| File | What it shows |
|---|---|
| `variant_by_year_droid_p_ai.png` | Mean (left) and median (right) DroidDetect score per year, one line per comment variant, with n per year on the axis |
| `droid_per_file_<year>_lines.png` | One point per file, one figure per year. Files are sorted by their as-committed score (blue line). Orange circles and green squares are the same file with inline comments only and with no comments. The grey bar is that file's range across the three. |
| `droid_per_file_<year>_clusters.png` | The same numbers as three clusters (one per variant), with a box for the quartiles and the median and mean printed above |

The per-file plots use only files scored in all three variants (2025: 1,971 of 1,973; two files had almost no code left after stripping, see the README).

Table behind the line plots: `variant_by_year_summary.csv` (files, mean, std, median, quantiles and IQR for every variant and year).
