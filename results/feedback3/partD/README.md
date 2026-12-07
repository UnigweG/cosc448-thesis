# Part D: comments only, through GPTZero / ZeroGPT (note 1)

Status: **scored and analysed (ZeroGPT, 40 texts).** Scores were entered in `tracking.csv` from Chrome on 2026-11-24; the analysis is in "Results" below.

Script: `scripts/40_extract_comments.py` (`.venv/bin/python scripts/40_extract_comments.py`; deterministic, no scoring).

## What was extracted

For each of the 3,901 Python files already scored by DroidDetect, every comment and docstring, in file order, one per line:

- `#` comments (full-line and trailing), with the `#` removed.
- Docstrings and other bare string statements, with the quotes and common indentation removed.
- **Names are kept**, as agreed.

**Dropped as not the students' prose:**
- **Pragmas:** shebang, encoding, `type:`/`noqa`/`pylint:`/`fmt:` lines, and divider lines made only of punctuation.
- **Licence headers:** any run of `#` lines or docstring with copyright or licence wording, e.g. the Apache header in some 2023 repos.
- **Commented-out code, line by line:** a line counts as code if it has a bracket or `=` (or starts with `import`, `return`, …) and parses as Python. Sentences like `Search in skills`, `Note: text` and `Args:` are kept. In the selected files, a median of 6 lines per file is dropped this way (`code_lines_dropped`). The filter is a heuristic: a few prose lines with brackets are lost, and some code-like lines without brackets stay.

`comments_all_files.csv` has every file, with its comment chars/words/lines, `code_lines_dropped`, and why it was or was not selected.

## Detector limits (assumed; check on the site)

| | Minimum | Max per check (free) | Free volume |
|---|---|---|---|
| GPTZero | 250 characters | ~5,000 characters | about 10,000 words a month (free plan) |
| ZeroGPT | ~250 characters | 15,000 characters | not stated; may rate-limit |

Texts are kept between **250 and 5,000 characters**, so each one fits a single free check on both tools. Longer texts are cut at the last line break before 5,000 characters (`truncated` = True). `comment_chars_full` keeps the uncut length.

## Selection

1. **Eligible:** at least 250 characters after cleaning, and no duplicate text (identical comment text keeps one file).
2. **Per year:** the 20 files with the most comment text, with at most 5 per repo. The repo cap is not applied to 2022 and 2026, which have only one repo each.
3. **`score_order`:** a round-robin across the years (rank 1 of 2022, 2023, 2024, 2025, 2026, then rank 2, …). Stopping after any block of 5 leaves every year with the same count.

| Year | Files | Eligible | Selected | Repos | Chars range | Truncated | Mean DroidDetect P(AI) |
|---|---|---|---|---|---|---|---|
| 2022 | 76 | 41 | 20 | 1 | 675–3,573 | 0 | 0.75 |
| 2023 | 252 | 111 | 20 | 7 | 2,362–4,989 | 9 | 0.91 |
| 2024 | 422 | 239 | 20 | 8 | 2,147–4,995 | 5 | 0.96 |
| 2025 | 2,916 | 1,948 | 20 | 11 | 4,912–4,999 | 20 | 0.95 |
| 2026 | 235 | 141 | 20 | 1 | 4,673–4,997 | 14 | 0.78 |

That is **100 texts, about 374,500 characters and 56,000 words**. This is well over one month of GPTZero's free words, so scoring spans several sessions; follow `score_order`. 2022 texts are shorter because 2022 files have little comment text.

## Tracking sheet: `tracking.csv`

One row per text: `score_order, text_id, year, year_rank, repo, path, sloc, droid_p_ai, comment_chars_full, code_lines_dropped, chars, words, truncated, text_file`, followed by the columns to fill:

- `gptzero_ai_pct`, `gptzero_label`, `gptzero_date`
- `zerogpt_ai_pct`, `zerogpt_date`
- `scored_by`: `chrome` or `manual paste`
- `notes`: for example blocked, captcha, or a different length shown by the site

Paste the whole of `texts/<text_id>.txt`. It is exactly the text to submit, with no header.

## Caveats

- **Selection bias:** the most-commented files are not typical files. This is a check of the comments, not a sample of the years.
- **Single repos:** 2022 and 2026 are one repo each, so their 20 texts come from one team.
- **Truncation:** cut texts are scored on their first ~5,000 characters only.
- **Repeated phrasing:** docstrings in one repo often reuse the same phrasing; the 5-per-repo cap limits this.
- Scoring limitations are listed under "Results" below.

## Results (step 17)

Script: `scripts/41_comments_detector_analysis.py` (`.venv/bin/python scripts/41_comments_detector_analysis.py`). Input: `tracking.csv`.

**What was scored:** ZeroGPT AI% for `score_order` 1-40, the 8 most-commented files in each year 2022-2026. They were scored in Chrome on 2026-11-24, with the text set directly on the page and the full length confirmed on the site. Orders 41-100 were not scored. GPTZero is not used in any table or figure (see Limitations).

### ZeroGPT AI% on comment-only text, by year (`zerogpt_by_year.csv`)

| Year | n | Mean | Median | Range | ≥ 50% | DroidDetect mean (same files) | Truncated |
|---|---|---|---|---|---|---|---|
| 2022 | 8 | 0.0 | 0.0 | 0-0 | 0/8 | 0.74 | 0 |
| 2023 | 8 | 38.5 | 4.2 | 0-100 | 3/8 | 0.92 | 8 |
| 2024 | 8 | 71.8 | 99.0 | 0-100 | 6/8 | 0.98 | 5 |
| 2025 | 8 | 99.8 | 100.0 | 98.1-100 | 8/8 | 0.95 | 8 |
| 2026 | 8 | 94.1 | 97.7 | 78.0-100 | 8/8 | 0.81 | 8 |
| All | 40 | 60.8 | 97.4 | 0-100 | 25/40 | 0.88 | 29 |

ZeroGPT on the comment text rises steadily by year: none of the 2022 texts is called AI, and all of the 2025 and 2026 texts are. The scores are almost all-or-nothing: 37 of 40 are 0-8.4% or 96.6-100%, and only 3 fall in between (76.1, 78.0, 83.2). ZeroGPT gives a yes/no call here more than a graded percentage (note 6).

### Agreement with DroidDetect on the same files

**Spearman(DroidDetect P(AI), ZeroGPT AI%)** (`zerogpt_vs_droid_spearman.csv`):

| Scope | n | rho | p |
|---|---|---|---|
| All 40 | 40 | 0.56 | 0.0002 |
| 2022 | 8 | undefined: ZeroGPT is 0% for all 8 | |
| 2023 | 8 | 0.66 | 0.07 |
| 2024 | 8 | 0.82 | 0.01 |
| 2025 | 8 | 0.58 | 0.13 |
| 2026 | 8 | 0.22 | 0.60 |
| Within-year ranks, 2023-2026 | 32 | 0.54 | 0.001 |

The overall 0.56 is partly the shared year trend. Even after ranking both scores inside each year, the same files tend to score high on both (0.54). The per-year tests have only 8 files each, so none is strong evidence alone.

**Yes/no agreement** (`zerogpt_vs_droid_agreement.csv`): with ZeroGPT ≥ 50% and DroidDetect ≥ 0.5, the two agree on 26 of 40 files (65%). All 14 disagreements go the same way: DroidDetect calls the code AI, but ZeroGPT calls the comments human. With DroidDetect at the round-1 50% matched cut (0.773; `results/feedback/link_matched_thresholds.csv`), they agree on 27/40. That leaves 10 cases where DroidDetect says AI and ZeroGPT says human, and 3 the other way round (all 2026).

**Where they disagree** (`zerogpt_vs_droid_files.csv`):
- **2022 (7/8 at the 0.5 cut):** DroidDetect scores the code 0.49-0.84 (mean 0.74), but ZeroGPT scores every comment text 0%. The eighth file, at 0.49, counts as human on both. 2022 predates ChatGPT, so the comment result fits what we expect. This supports the round-1 finding that DroidDetect over-flags 2022 code.
- **2023 (5/8):** DroidDetect scores all 8 files at 0.81 or higher, but ZeroGPT scores 5 of the 8 comment texts 0-8%.
- **2024 (2/8):** two files score 0.95 and 1.00 on DroidDetect but 0% on ZeroGPT.
- **2025-2026:** no disagreements at 0.5. In 2026, ZeroGPT is higher than DroidDetect, which scores those files only 0.70-0.91.

Figure: `figs/zerogpt_vs_droid_by_year.png`, with ZeroGPT AI% and DroidDetect P(AI) per year in two panels (points plus median bar).

### Limitations

- **Selection:** these are the most-commented files only, not a random sample. The results describe heavily commented files, not each year as a whole.
- **Sample size:** 8 texts per year, 40 in total. Per-year correlations are noisy.
- **Single repos:** 2022 and 2026 each come from one repo (one team). Their results are about that team as much as that year.
- **One detector:** ZeroGPT is the only comment detector here. GPTZero gave usable scores for only two texts, on model 5.0b: y2022_r01 0% and y2023_r01 4%. From y2024_r01 onward the site fell back to model 3.3b, which is unreliable. The same y2022_r01 text scored 0% on 5.0b and 100% on 3.3b, and a passage from an 1813 novel also scored 100%. Those 8 rows are flagged UNRELIABLE in `tracking.csv` and are not analysed. Orders 11-40 have no GPTZero score.
- **Truncation:** 48 of the 100 prepared texts were cut to 5,000 characters, including **29 of the 40 scored** (every 2023, 2025 and 2026 text, and 5 of 8 in 2024). Those are scored on the first ~5,000 characters of the comments only.
- **Comment text vs code:** comment-only prose is a different signal from code scoring. A student can write the code with AI and the comments by hand, or the other way round. The two detectors also judge different kinds of text, prose vs code.
- **Cleaning:** removing commented-out code is a heuristic (see "What was extracted").
- **Repeated text:** the same tool scored texts that are similar within a repo, so they are not independent.
