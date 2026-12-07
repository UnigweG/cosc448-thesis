# Meeting feedback, round 3 (COSC 448): plan

Source: handwritten notes from the 18 Nov 2026 meeting. Status: **plan only, nothing run yet.**

## The notes, as agreed

| # | Note | Agreed meaning |
|---|---|---|
| 1 | Remove the comments from the code and only put comments through a text detector | Extract all comments and docstrings per file and score that text with GPTZero or ZeroGPT (via Chrome), to see whether the comments alone come back as AI text. Names in comments are fine to keep. Pick the most-commented files to fill each free-limit pass. |
| 2 | Is the size of the file impacting the curve | Yes: check whether file size drives the per-year P(AI) curve. |
| 3 | Take all the Python files from all the years, no 30-300 cap | All Python files, no SLOC band. |
| 4 | By year: distributions for lines of Python code | Boxplot of SLOC per year. |
| 5 | Each year: equal-count bins (e.g. 2025, n = 2500, k = 5 → 5 bins of 500) to compare the distribution against random selection | Both: (a) compare P(AI) across the size bins, (b) compare the bins against random equal splits. |
| 6 | Accuracy is focused on yes AI / no AI; possibly limited at detecting a percentage of AI | A limitation for the write-up, shown with the Part C curves. |
| 7 | Use DroidCollection to see p(AI), then add human code to the same file and see if p(AI) changes; do code and comment proportions/quantity change our threshold and probability of being AI | DroidCollection only. "Human" and "AI" pools are chosen by **DroidDetect's score** (not the dataset label). |
| 8 | How does it change based on classes, functions, lines, tasks | Both structure counts and task (what the code was meant to solve). For student data, task = repo / project. |

## What already exists

- All **3,901** Python files (no band) are already scored by DroidDetect in `data/detect/detect.sqlite`:
  2022: 76, 2023: 252, 2024: 422, 2025: 2,916, 2026: 235. Parts A and B need no new scoring.
- DroidCollection is **not downloaded** yet; only the DroidDetect models are cached.
- DroidDetect was **trained on DroidCollection**, so Part C must use its **test split**.

## Setup

- New folder `results/feedback3/`; new scripts numbered from `36_`. Earlier rounds are not touched.
- New branch off `feat/feedback-python-analysis`.

## Part A: file size (notes 2-5). Cheap, no new scoring

1. **Full set:** all 3,901 Python files with SLOC, DroidDetect P(AI), year, repo.
2. **SLOC boxplot** per year side by side, n on each box; table of median, IQR, range per year.
3. **Equal-count bins:** per year, k = 5 quantile bins by SLOC (2025: about 583 per bin). Small years (2022: ~15 per bin) are flagged.
   - **(a)** P(AI) boxplots per bin per year, plus Spearman(SLOC, P(AI)).
   - **(b)** Random baseline: split each year into 5 random equal groups, 1,000 times, and measure how far group means differ by chance. Size bins differing more than random splits = size matters.
   - Report each bin's SLOC range.
4. **Does size drive the curve?** Per-year P(AI) curve three ways: all files, 30-300 band (old view), and size-adjusted (each year reweighted to the same SLOC mix). If the shape holds, size is not driving it.

## Part B: structure and task (note 8). Cheap, no new scoring

5. **Parse every file** (AST): classes, functions/methods, SLOC, comment lines.
6. **P(AI) vs each count:** correlations, binned plots, one regression with all counts plus year.
7. **Task:**
   - Student data: task = repo / project. P(AI) per repo within year; how much variance is repo vs year.
   - DroidCollection: its task / source metadata (done in Part C).

## Part C: DroidCollection mixing experiment (notes 7, 6)

8. **Download** DroidCollection, Python only, test split.
9. **Score candidates with DroidDetect** and build pools:
   - AI pool: high P(AI), above our threshold.
   - Human pool: low P(AI).
10. **Code mixing:** ~200 AI base files; add human code at 0, 10, 25, 50, 75% of SLOC; rescore. Two placements: appended at the end, and spliced at function boundaries. Output: P(AI) vs human share curves, and the share where the file crosses the threshold.
11. **Comment mixing:** code fixed; (i) strip AI comments, (ii) swap in human comments from the human pool, (iii) add more comments in steps. Track P(AI) and the threshold decision.
12. **Breakdown** of mixing results by classes, functions, lines and task (DroidCollection metadata).
13. **Accuracy caveat (note 6):** use the step-10 curves to show whether P(AI) tracks the AI percentage or just flips yes/no.

## Part D: comments only through GPTZero / ZeroGPT in Chrome (note 1)

14. **Extract comments:** per student file, all comments and docstrings joined into one block (names kept). Rank by amount of comment text; drop files below the detector's minimum length.
15. **Sample:** most-commented files, stratified by year so 2022/2023 are not swamped by 2025.
16. **Submit via Chrome** in passes that use up the free limit each time. Tracking CSV: file, year, tool, date, AI % / label, submitted yes/no, so each session resumes. Spans several days.
17. **Compare** comment-only text score vs the file's DroidDetect code score: per file, per year, and plotted against each other.

## Output

`results/feedback3/README.md` in the round-2 style: what was run, counts, checks, findings, caveats, choices.

## Order

A → B → C → D. A and B are quick wins on existing data. C needs a download plus scoring (an hour or two on MPS). D runs alongside C over several days because of free limits.

## Open questions (to confirm before running)

1. **Threshold** in Part C: the matched threshold from round 1 (`scripts/29_threshold_link.py`), or 0.5?
2. **Pool size:** ~200 AI base files × 5 mix levels × 2 placements (~2,000 scores). OK?
3. **Chrome automation:** if GPTZero / ZeroGPT show captchas or forbid automated use, pause and paste manually using the tracking CSV.
