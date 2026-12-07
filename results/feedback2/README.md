# Meeting feedback, round 2 (COSC 448): comment variants, DroidDetect only, Python only

Source: the 6 Nov meeting with Dr. Hui asked for new graphs. The code (`scripts/comment_variants.py`,
`32_score_variants.py`, `35_variant_plots.py`, `tests/test_comment_variants.py`) was written by a teammate (Gurkirn) and then
adapted to this repo's real `20_file_detect.py`. Nothing in the existing pipeline or in earlier `results/` folders was changed.

## What was run

- **Detector:** DroidDetect-Large-Binary only (same model, chunking and scoring code as `scripts/20_file_detect.py`).
- **Files:** Python (`.py`) files with 30-300 non-blank lines (SLOC) in the committed file: the same band as last round. **2,592 files** from 49 repos.
- **Three versions of every file** (details and an example in `COMMENT_VARIANTS.md`):
  - `all_comments`: as committed. Not rescored; the scores are last round's.
  - `inline_only`: removes docstrings and other bare strings, the header block (comments before the first code line) and comment blocks of 3+ consecutive lines. Keeps trailing comments and short (1-2 line) comments.
  - `no_comments`: removes every comment, docstring and bare string.
- **Run:** `.venv/bin/python scripts/32_score_variants.py` (29 min on the MacBook, Apple MPS, resumable), then `--export`, then `scripts/35_variant_plots.py`. Log: `logs/32_score_variants.log`. Scores are in `data/detect/variants_<variant>.sqlite` (git-ignored).
- **Binoculars was dropped on purpose.** It is a detector for English text, not code, and the team decided after the 6 Nov meeting not to use it for this round. Script 32 therefore loads only the Qwen *tokenizer* (to apply last round's `MIN_TOKENS` rule), not the Qwen language models, which is also why the run took 29 minutes instead of the 2-3 hours first estimated. No Binoculars, DeepSeek pair, or DroidCollection test was run (the teammate's `binoculars_alt.py`, `33_check_bino_alt.py`, `34_droidcollection_eval.py` were not copied in).
- **Other code detectors:** `CODE_DETECTORS.md` (research only, nothing run).

## Counts

| year | repos | all_comments | inline_only | no_comments |
|---|---|---|---|---|
| 2022 | 1 | 55 | 55 | 55 |
| 2023 | 14 | 122 | 122 | 122 |
| 2024 | 13 | 309 | 309 | 309 |
| 2025 | 20 | 1,973 | 1,971 | 1,971 |
| 2026 | 1 | 133 | 133 | 133 |
| **all** | | **2,592** | **2,590** | **2,590** |

**Failures** (`variant_failures.csv`): 2 files in 2025 (`capstone-project-team-6`, `src/tests/backend_test/test_authentication.py` and `test_traversal.py`) have fewer than 8 Qwen tokens left once comments are removed (they are almost entirely comments), so neither stripped variant was scored. They are kept in `all_comments`. No file failed to tokenize and no scoring error occurred. The per-file plots use only the files that exist in all three variants.

## Checks that were done

- Tests: `pytest tests/test_comment_variants.py`: 5 passed.
- Stripping changes only comments and strings: on all 2,592 files both variants tokenize and parse, and the syntax tree equals the original's apart from string statements and `pass` placeholders.
- The new DroidDetect-only scorer, fed the original text, reproduces the stored `all_comments` scores (15 files from all years: max difference 1e-16).
- `all_comments` scores in `file_level_variants.csv` match `detect.sqlite` and the per-year `results/detect/file_level_<year>.csv` for all 2,592 files (max difference 1e-16; `32_score_variants.py --check-all`).

## What the numbers say (descriptive only)

- Removing comments **raises** DroidDetect's score on average: mean p(AI) 0.717 (all) → 0.807 (inline only) → 0.789 (none). Files with nothing to remove do not move (mean change −0.007, n = 231), so the shift comes from the removal itself.
- **It is not the same for every file or every year.** Per file, `inline_only`: 48% of files go up, 27% go down, 25% do not change. `no_comments`: 51% up, 42% down, 7% unchanged. Mean change by year (inline / none): 2022 +0.05 / +0.02, 2023 +0.04 / +0.03, **2024 +0.01 / −0.05**, 2025 +0.09 / +0.08, 2026 +0.33 / +0.35. 2024 does not rise because its files already score about 0.99 as committed (nothing left to gain); with no comments it falls.
- How much is removed (lines) is barely related to how far the score moves (|Spearman| ≤ 0.05 among files that lost something). A plausible reading is that comments and docstrings are cues DroidDetect associates with *human* code, so taking them out makes the file look more machine-like; this is an interpretation, not tested.
- The year pattern **depends on the comment version**. As committed, 2024 is highest (mean 0.90) and 2026 lowest (0.43). With comments removed, 2026 jumps to 0.76-0.78, about the level of 2025, and 2022 is then the lowest year in both stripped variants (0.61-0.63; 0.58 as committed, where only 2026 is lower).
- 2026 is one repository and moves the most (+0.33 mean); read it as that repo's own commenting style, not a cohort effect.
- Inline-only and no-comments give similar overall means (0.807 vs 0.789); most of the rise is already there at `inline_only` (+0.09 vs +0.07 for `no_comments`), i.e. when docstrings, headers and big blocks go. The exception is 2024, where `no_comments` is lower than `inline_only` (0.855 vs 0.906).

Tables: `variant_by_year_summary.csv`, `ecdf_summary.csv`. How to read the cumulative graphs: `CUMULATIVE_GRAPHS.md`.

## Files

| File | Contents |
|---|---|
| `file_level_variants.csv` | One row per file per variant (7,772 rows): `droid_p_ai`, `droid_logit_ai`, `sloc` (after stripping), `orig_sloc`, `is_test` |
| `variant_by_year_summary.csv` | files, mean, std, median, p10/p25/p75/p90, IQR per variant and year |
| `ecdf_summary.csv` | same per variant and year, plus share ≥ 0.5, share ≥ 0.9, KS distance and p-value vs 2022 |
| `variant_failures.csv` | files not scored, with the reason |
| `figs/droid_per_file_<year>_lines.png`, `_clusters.png` | per-file graph for each year, in the "lines" and "clusters" styles |
| `figs/ecdf_droid_overall_by_year.png` | cumulative graph of all files, one line per year (as committed) |
| `figs/ecdf_droid_<variant>_by_year.png` | cumulative graph per comment style, one line per year |
| `figs/ecdf_droid_<year>_by_variant.png`, `ecdf_droid_grid.png` | per-year cumulative graphs (one line per variant) and the one-page grid |
| `figs/variant_by_year_droid_p_ai.png` | mean and median per year, one line per comment version |
| `COMMENT_VARIANTS.md`, `CUMULATIVE_GRAPHS.md`, `CODE_DETECTORS.md` | explanations and the detector research |

Colours are the Okabe-Ito colour-blind-safe set, and the three comment versions also differ by line style. Every legend shows its file counts.

## Caveats

- **2022 is one repository** (55 files) and **2026 is one repository** (133 files). Their lines show one project's files, and any year-to-year comparison with them is weak.
- **KS p-values are optimistic**: files in a repo are not independent (same authors, same style), and the test treats them as independent. Use the KS distance as a description.
- **Band scope only.** 30-300 SLOC is measured on the committed file, so after stripping some files are shorter than 30 lines. The same 2,592 files are used in every variant on purpose.
- **DroidDetect is not calibrated for student code** (earlier rounds: it flagged most of the pre-AI 2022 files). Compare years and variants against each other, not against 0.5.
- **Nobody labelled these files**, so a score change after stripping is not evidence about authorship; it shows how sensitive the detector is to comments.
- Each stripped file is scored once; no repeat runs were done to measure run-to-run noise (the 15-file reproduction check above suggests none on this device).

## Choices (made without asking; please confirm)

1. **"Big explanation" = 3 or more consecutive full-line comments** (`BIG_BLOCK = 3` in `comment_variants.py`). The header block is every comment line before the first line of code. **To confirm with Dr. Hui**, since it decides what "inline only" means.
2. Bare string statements anywhere (not only docstrings) are removed in `inline_only` and `no_comments`. The old `file_level_nocomments.csv` from last round only removed first-statement docstrings, so its numbers differ slightly from the new `no_comments`; both files are kept.
3. Band scope (30-300 SLOC, inclusive), as last round, not all Python files.
4. Files that fall under 8 tokens after stripping are recorded as failures and left out of the stripped variants rather than scored on a near-empty text.
5. Per-file plots include only files present in all three variants; the ECDF graphs use every file available in each variant (so 2025 shows n = 1,973 for `all_comments` and 1,971 for the others).
6. The `all_comments` variant is last round's scores, not rescored (verified identical).
