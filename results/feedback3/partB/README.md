# Round 3, Part B: structure and task (note 8)

Plan: `../PLAN.md`, steps 5-7. DroidDetect only, Python only, **no SLOC band, no new scoring**: the stored
DroidDetect P(AI) from `data/detect/detect.sqlite` is used for every file.

## What was run

```
.venv/bin/python scripts/38_structure_counts.py        # step 5: parse every file (about 10 s)
.venv/bin/python scripts/39_structure_task_analysis.py # steps 6-7: correlations, bins, regressions, repo vs year
```

- **Files:** all Python files with a DroidDetect score: **3,901** (2022: 76, 2023: 252, 2024: 422, 2025: 2,916, 2026: 235;
  matches the plan). 50 repo-years (1 / 15 / 13 / 20 / 1).
- **Step 5 (parse):** each committed blob is read with `git cat-file` (the `Blobs` reader from `30_score_drivers.py`) and parsed with `ast`.
  Counts: `classes` (every class, nested included), `methods` (def directly inside a class), `functions` (every other def),
  `defs_total`, `sloc` (non-blank lines, same rule as `20_file_detect.py`), `comment_lines` (full-line `#` comments, tokenize),
  `inline_comments` (`#` after code), `docstring_lines` (non-blank lines of module/class/function docstrings), `code_lines`
  (SLOC minus comment and docstring lines), and each count per 100 SLOC.
- **Step 6:** Spearman of P(AI) with each count (all files and per year), plus a partial Spearman given SLOC; mean P(AI)
  per count bin; three OLS regressions with year fixed effects and standard errors clustered by repo (predictors standardised).
- **Step 7:** P(AI) per repo within year; variance split year / repo-within-year / file, by nested sums of squares and by
  a mixed model (year fixed, repo random).

## Checks

- **Parse failures: 1 of 3,901** (`parse_failures.csv`): `capstone-project-team-13` (2025), `tests/testMismatch/wrongPythonFile.py`,
  a deliberately invalid 1-line test fixture. Its comment count comes from tokenize; its ast counts are empty and it is
  left out of the regressions.
- Recomputed SLOC equals the stored `sloc` for all 3,901 files.
- `classes` and `defs_total` equal SonarQube's `classes` and `functions` for all 3,898 files Sonar measured (100% agreement).
- Nested sums of squares add up to the total (check_sum = 1.000); the mixed-model year share (0.144, logit) agrees with
  the sums-of-squares share (0.130).

## What the numbers say (descriptive)

**Structure (step 6).** All correlations with P(AI) are weak to moderate. Pooled Spearman: comment lines 0.29, methods 0.23,
SLOC 0.22, defs 0.22, inline comments 0.22, code lines 0.20, classes 0.16, docstring lines 0.14, functions −0.04.
Per 100 SLOC: comment lines 0.20, methods 0.19, functions −0.15, docstrings 0.01. Most counts track size, so controlled for
SLOC (partial Spearman) only comment lines (0.20), methods (0.16), inline comments (0.14) and functions (−0.16) keep
an association. 2026 (one repo) has much stronger correlations (SLOC 0.71, defs 0.68) than any other year; 2023 docstrings
go the other way (−0.25).

Binned plots: P(AI) rises from about 0.6 for files of 36-75 SLOC to about 0.9 for files above 267 SLOC; the shortest
quintile (1-36 SLOC) is slightly higher than the next one. Files with more comments, methods and classes score higher.

Regression of logit P(AI), year fixed effects, repo-clustered SEs, 3,900 files (`regression_*.csv`):

| model | R² | R² year only | R² year + log SLOC | significant terms (standardised coef.) |
|---|---|---|---|---|
| log1p counts + log SLOC | 0.210 | 0.130 | 0.148 | comment lines +0.54, methods +0.52, docstrings +0.22, log SLOC −0.42 |
| same, outcome P(AI) | 0.223 | 0.063 | 0.165 | methods +0.057, comment lines +0.057, functions +0.035 |
| per 100 SLOC + log SLOC (SLOC ≥ 10, 3,690 files) | 0.250 | 0.153 | 0.219 | log SLOC +0.67, methods/100 +0.33, comments/100 +0.23 |

The counts add only 3-6 points of R² over year + size. **Collinearity:** in the raw-count model log SLOC has VIF 3.6, and
its sign turns negative once the counts that grow with it are in (it is positive alone and in the density model, VIFs ≤ 1.4).
Read the density model for "size vs make-up": bigger files and files with more methods and comments per line score higher.

**Task = repo (step 7).** Repo means within a year spread widely: 2023 0.52-1.00 (but the extremes are repos with 1-2 files),
2024 0.74-1.00, 2025 0.60-0.86 (all 20 repos have 39+ files). Variance of logit P(AI) (`variance_repo_vs_year.csv`):

| scope | year | repo within year | within repo (files) | ICC repo (mixed) |
|---|---|---|---|---|
| all years, sums of squares | 13.0% | 9.8% | 77.3% | 0.158 |
| 2023-2025 only, sums of squares | 9.7% | 10.6% | 79.7% | 0.151 |

On the P(AI) scale: year 6.3%, repo 7.0%, file 86.7%. So **repo and year explain about the same, small share; most variance
is between files inside a repo.** A model with both year and repo as random effects gives year a larger share (31%), but with
3-5 years that estimate is very unstable; the table above is the preferred view.

## Files

| File | Contents |
|---|---|
| `structure_counts.csv` | one row per file: year, repo, path, DroidDetect P(AI) and logits, all counts and per-100-SLOC densities, parse status |
| `parse_summary.csv`, `parse_failures.csv` | files, repos and parse failures per year; the failed file |
| `spearman_pai_vs_counts.csv` | Spearman rho, p-value and partial rho given SLOC, per variable and scope (all, each year) |
| `binned_pai_by_counts.csv` | mean, median, 95% CI and n of P(AI) per bin, per variable and scope |
| `regression_coefficients.csv`, `regression_fit.csv`, `regression_vif.csv` | the three regressions, fit and VIFs |
| `repo_pai_by_year.csv`, `repo_spread_by_year.csv` | per-repo P(AI) within year; spread of repo means per year |
| `variance_repo_vs_year.csv` | nested sums-of-squares shares, mixed-model variances/ICC, variance-component shares |
| `figs/binned_pai_counts.png` | mean P(AI) by count bin (count bins 0, 1, 2, 3-4, 5-9, 10-19, 20+; SLOC and code lines by quintile) |
| `figs/binned_pai_per100sloc.png` | mean P(AI) by quintile of each count per 100 SLOC |
| `figs/repo_pai_by_year.png` | every file's P(AI) per repo, grouped by year, repo mean as a bar |

## Caveats

- **2022 and 2026 each have one repo**, so their year effect and repo effect cannot be separated; the 2023-2025 rows are the
  fair repo-vs-year comparison. 2026's strong correlations describe one project.
- Several 2023 repos have 1-2 Python files; their means are noisy and drive the 2023 range.
- Bins per year are small for 2022 (76 files) and in the upper count bins; the per-year lines in the binned plots are
  illustrative. Only the pooled line has CIs.
- Spearman p-values treat files as independent; files in a repo are not. The regressions use repo-clustered SEs for that reason.
- DroidDetect is not calibrated for student code (earlier rounds), and nobody labelled these files: associations describe
  what the detector responds to, not who wrote the code.
- Per-100-SLOC densities are unstable for tiny files; the density regression drops files under 10 SLOC (211 files).
- Logit P(AI) is computed from the file-level P(AI) (a mean over chunks), not from the stored per-file logits.
