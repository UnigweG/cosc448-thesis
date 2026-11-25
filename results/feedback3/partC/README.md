# Part C: DroidCollection mixing experiment (notes 7, 6)

Status: **run, steps 8-13.** Uncommitted on `feat/feedback3`. Raw data and every score are in `data/droidcollection/` (git-ignored).

**Read this first: there are two versions of step 10.**
- **(a) Cut-out functions:** the first run. Its human material scores 0.665 on its own, so it is not clean.
- **(b) Whole files:** the follow-up, using whole human files that each score ≤ 0.05 alone.

Both are reported side by side in "Step 10 follow-up: whole human files". Version (b) lowers P(AI) a little more, but the conclusion is the same: DroidDetect barely reacts to added human code. One new finding: **several human files joined together no longer score human.** Each file scores ≤ 0.05 alone, but a group of them scores higher the more files are joined (median 0.02 for 1 file, 0.13 for 2, 0.5-0.8 for 6 or more). So neither version gives perfectly "human" material at 50-75%. The clean cases (human part ≤ 0.05 alone, which exist up to 50%) show the same under-reaction.

## Data and setup (step 8)

- **Data:** DroidCollection (`project-droid/DroidCollection`), **test split only**, one 65 MB parquet. DroidDetect was trained on the train split. The train and dev splits were not downloaded.
- **Row counts** (`dc_row_counts.csv`):

  | Set | Rows |
  |---|---|
  | Test split, all languages | 105,826 |
  | Python | 32,810 |
  | Python that parses | 29,544 |
  | Python, 30-300 SLOC (the student band) | 10,305 |
  | **Scoring candidates** (30-300 SLOC, parses, at least one def/class) | **8,440** |

- **Metadata** (`dc_metadata_counts.csv`, `dc_source_by_label*.csv`, `dc_sloc_by_label.csv`): Label, Source (task domain, e.g. LeetCode, Codeforces, TheVault), Generation_Mode, Model_Family and Generator.
- **Scorer:** the same DroidDetect model, chunking (≤ 512 tokens, cut at line ends) and aggregation (token-weighted mean of chunk P(AI)) as the student files. Rescoring 15 random student files reproduced their stored scores exactly (`check_scorer_vs_student_scores.csv`).

## Threshold

The primary cut is **0.773**, the round-1 DroidDetect cut matched to Binoculars at 50% flagged (`results/feedback/link_matched_thresholds.csv`). This is the confirmed "matched round-1 threshold", and Part D uses the same cut. The other matched cuts (0.949 at 25%, 0.997 at 10%, 0.999 at 5%) and the 0.5 default are reported as sensitivity in `code_mix_crossing_summary.csv`.

## Pools (step 9)

Pools are chosen by **DroidDetect's score, not the dataset label** (agreed). The label is recorded. All are in `candidates_scored.csv`.

| Pool | Rule | Files | HUMAN | MACHINE_GEN | ADVERSARIAL | REFINED |
|---|---|---|---|---|---|---|
| AI | P(AI) ≥ 0.773 | 5,014 | 106 | 3,910 | 331 | 667 |
| Human | P(AI) ≤ 0.05 | 1,185 | 1,165 | 0 | 16 | 4 |
| Middle (unused) | | 2,241 | 2,033 | 38 | 84 | 86 |

The median P(AI) by label is 0.21 for human-written files and 0.997-1.0 for the three machine labels.

- **AI base files:** 200, sampled with a fixed seed from the 3,040 AI-pool files that have at least 2 top-level def/class. They are spread across 11 sources (1-32 each). By label: 116 machine-generated, 52 refined, 24 adversarial and 8 human-written. The base files' mean P(AI) is 0.985.
- **Human material** (`human_material.csv`): 1,519 top-level def/class units of 3-80 SLOC (median 30) from 1,156 human-pool files, plus 804 full-line comments, 131 trailing comments and 411 docstrings.

## Code mixing (step 10)

**Human share** h is human SLOC divided by the final file's SLOC. Human units are added until the share is within 3% of the target, and each level keeps the units of the level below. Levels are 0, 10, 25, 50 and 75%; the actual means are 0, 8.8, 24.0, 49.6 and 74.8% (largest gap from target: 4.2 points). The same units go into both placements:
- **append:** after the AI file.
- **splice:** after the AI file's top-level def/class blocks, taken in turn.

In total, 2,000 texts; all parse. At level 0 the mixed file is identical to the base file, and its score matches the base score exactly (`checks.csv`).

| Human share | append: mean P(AI) [95% CI] | append: ≥ 0.773 | splice: mean P(AI) [95% CI] | splice: ≥ 0.773 |
|---|---|---|---|---|
| 0% | 0.985 [0.978, 0.990] | 100% | 0.985 | 100% |
| 10% | 0.975 | 99.5% | 0.948 | 90.5% |
| 25% | 0.960 | 97.0% | 0.920 | 86.0% |
| 50% | 0.926 [0.909, 0.942] | 85.5% | 0.886 [0.867, 0.904] | 79.5% |
| 75% | 0.910 [0.894, 0.924] | 88.0% | 0.863 [0.847, 0.878] | 77.0% |

*(`code_mix_curve.csv`, `figs/code_mix_curves.png`, `figs/code_mix_histograms.png`)*

**Threshold crossing at 0.773** (`code_mix_crossings.csv`, `code_mix_crossing_summary.csv`):
- **append:** 80% of base files are still flagged at every level up to 75% human.
- **splice:** 61.5% are still flagged at every level.
- **Crossing point:** for the files that do drop below, the median crossing is at 40% human (append) and 36% (splice).
- **Bounce back:** 8% (append) and 17% (splice) rise back above the cut at a higher human share.

**Stricter cuts:** these flag fewer files to start with, so they drop off sooner. At 0.949, 45% (append) and 69% (splice) are below at 75% human. At 0.997, 93% and 97% are.

Splicing lowers P(AI) more than appending at every level.

### Check: the human part scored alone (`scripts/54_dc_human_part_check.py`, `human_part_alone.csv`)

For each base file, the human code in its 75% append mix (everything after the AI text) was scored on its own:
- **Mean 0.665, median 0.695.** None of the 200 is ≤ 0.05, 12% are below 0.5 and 21.5% are at or above 0.773.
- **Where the human part does score low:** for the 24 files whose human part alone is below 0.5, the 75% mix still averages 0.849, and 71% stay at or above 0.773.

So functions taken out of human files lose most of their "human" score. Even where they keep it, mixing them with AI code leaves the file flagged far more often than a proportional mix would.

## Step 10 follow-up: whole human files (`scripts/55_dc_wholefile_mixes.py`, `scripts/56_dc_wholefile_analysis.py`)

**Design.** The same 200 AI base files, levels, share definition, placements and thresholds as above. Only the human material changes:

- **Pool:** whole DroidCollection test files that DroidDetect scores **≤ 0.05 on their own**. Base files are short (median 46 SLOC), so a 10% share needs about 5 human lines, but the step-9 human pool starts at 30 SLOC. Short files were therefore added:
  - All 3-10 SLOC Python test files labelled human-written, plus a fixed-seed sample of 2,500 at 11-29 SLOC. 5,943 were scored (`wf_short_candidate`), and those at ≤ 0.05 were kept.
  - The label was only used to choose what to score; pool membership is still decided by the score.
  - Files with `from __future__` were left out, since that import cannot sit in the middle of another file.
- **Pool size:** 6,520 files (1,176 from step 9, 5,344 short), with median 11 SLOC (`wholefile_human_pool.csv`).
- **Matching to the target:** for each base file and level separately (not nested), with a per-base seed:
  1. Walk the pool in random order and add every whole file that still fits under the target human SLOC.
  2. Stop when within max(1, 3%) of the target.
  3. If a gap remains, add the single unused file whose SLOC is closest to the gap.
- **Actual shares:** mean 0 / 9.7 / 25.0 / 49.9 / 74.8% (largest gap from target 3.0 points). That takes on average 1.3 / 2.4 / 4.6 / 10.3 whole files per level (`code_mix_wholefile_construction.csv`).
- **Size:** 2,000 mixes, all parse. Level 0 equals the base score exactly (`checks_wholefile.csv`).

**Check: the human part alone** (`wholefile_human_alone_summary.csv`, `wholefile_human_alone_by_files_joined.csv`). The joined human files for each base and level were scored on their own:

| Level | Mean | Median | ≤ 0.05 | < 0.5 |
|---|---|---|---|---|
| 10% | 0.19 | 0.02 | 70% | 83% |
| 25% | 0.32 | 0.17 | 28% | 72% |
| 50% | 0.34 | 0.32 | 10% | 77% |
| 75% | 0.64 | 0.65 | 0% | 19% |

Each file is ≤ 0.05 alone, but joined files score higher the more of them there are: median 0.02 for 1 file, 0.13 for 2, 0.21 for 3, 0.37 for 5, and 0.6-0.8 for 8 or more. So "whole human files" is clean at 10% and mostly not at 75%. At 75% the two versions are about equally unclean (cut-out functions 0.665, whole files 0.64). The function version's human part was only scored at 75%, so lower levels cannot be compared directly.

**Results, both versions side by side** (`code_mix_versions_comparison.csv`, `figs/code_mix_versions_compare.png`, `figs/code_mix_wholefile_curves.png`):

| Human share | append, functions | append, whole files | splice, functions | splice, whole files |
|---|---|---|---|---|
| 0% | 0.985 | 0.985 | 0.985 | 0.985 |
| 10% | 0.975 | 0.961 | 0.948 | 0.923 |
| 25% | 0.960 | 0.946 | 0.920 | 0.896 |
| 50% | 0.926 | 0.909 | 0.886 | 0.864 |
| 75% | 0.910 | 0.874 [0.855, 0.892] | 0.863 | 0.846 [0.829, 0.864] |
| **≥ 0.773 at 75%** | 88.0% | **80.0%** | 77.0% | **76.0%** |
| ≥ 0.949 at 75% | 55.0% | 37.0% | 31.5% | 28.0% |
| ≥ 0.997 at 75% | 7.5% | 3.5% | 3.0% | 3.0% |

**Crossing the 0.773 threshold** with whole files (`code_mix_wholefile_crossing_summary.csv`):
- **Never cross by 75%:** 71% (append) and 59% (splice), against 80% and 61.5% with functions.
- **Median crossing point**, for files that do cross: 44% (append) and 25% (splice) human, against 40% and 36%.
- **Bounce back:** 9.5% (append) and 20% (splice) rise above the cut again at a higher share.

**Clean cases only** (`wholefile_clean_subset.csv`): these are the mixes whose human part alone really scores ≤ 0.05. There are 139 at 10%, 56 at 25%, 20 at 50% and none at 75%.

| Level | append: mean P(AI) | append: ≥ 0.773 | splice: mean P(AI) | splice: ≥ 0.773 |
|---|---|---|---|---|
| 10% | 0.956 | 96% | 0.918 | 86% |
| 25% | 0.905 | 89% | 0.845 | 66% |
| 50% | 0.926 | 90% | 0.811 | 65% |

With human code that DroidDetect itself calls human, a file that is half human still averages 0.81-0.93, and 65-90% stay flagged.

**How much did the effect size change?** With clean(er) human material, the drop in mean P(AI) from 0% to 75% human grows from 0.075 to 0.111 (append) and from 0.122 to 0.139 (splice). The share still flagged at 75% falls from 88% to 80% (append) and from 77% to 76% (splice). That is a modest change: the function version overstated the under-reaction by a few points, not by enough to change the conclusion.

## Comment mixing (step 11)

The code is held fixed:
- **strip:** all comments and docstrings removed.
- **swap:** every AI comment and docstring replaced in place by a human one.
- **add_human:** human full-line comments added to the stripped code until comments make up 10%, 25% or 50% of SLOC.
- **add_ai:** the same positions and counts, using comments from other AI-pool files.

1,600 texts; all parse. Results are in `comment_mix_summary.csv` and `figs/comment_mix.png`.

| Variant (all 200 base files) | Mean P(AI) | Change | ≥ 0.773 | Flipped to below the cut |
|---|---|---|---|---|
| Original | 0.985 | | 100% | |
| Strip | 0.965 | −0.020 | 96.5% | 3.5% |
| Swap | 0.829 | −0.156 | 69.0% | 31.0% |
| Add human comments, 10% | 0.869 | −0.116 | 78.5% | 21.5% |
| Add human comments, 25% | 0.763 | −0.221 | 57.0% | 43.0% |
| Add human comments, 50% | 0.766 | −0.218 | 53.5% | 46.5% |
| Add AI comments, 10 / 25 / 50% | 0.967 / 0.985 / 0.992 | −0.018 / +0.001 / +0.007 | 95-100% | 0-5% |

All changes are significant (Wilcoxon p < 0.05). The 165 base files that had comments show the same pattern (swap −0.189).

**What this shows:**
- **Removing comments does little:** stripping lowers P(AI) by only 0.02.
- **Human comments move the score a lot:** adding human comments lowers it by up to 0.22, and replacing AI comments with human ones by 0.16. These moves are larger than adding 75% human *code*.
- **It is the content, not the amount:** the same amount of AI-written comments leaves the score unchanged.

## Breakdown (step 12)

Files: `per_file_effects.csv`, `breakdown_by_group.csv`, `breakdown_spearman.csv`, `figs/breakdown_curves.png`.
- **By source (task):** effects vary by source, but most groups are small (1-32 files). Among the larger groups:
  - Splice crossing rates: DROID_PERSONAHUB has 81% never crossing, against 42-58% for Codeforces, StarCoder and TACO.
  - Comment sensitivity: TheVault sources are the most sensitive (swap −0.20 to −0.23), against −0.05 to −0.06 for Codeforces and TACO.
- **By size:** short files (30-40 SLOC) drop more under splice (−0.13 at 50%) than long files (55-251 SLOC, −0.06), and cross more often (52% vs 31%).
- **By structure:** files without classes, and files with 2-3 defs, drop slightly more than files with classes or more defs. The differences are small next to the spread between files.
- **By label:** the 8 base files labelled human-written barely move. The adversarial ones are the most comment-sensitive (swap −0.27).

## Accuracy: graded or yes/no? (step 13, note 6)

Results are in `accuracy_graded_vs_flip.csv` (functions) and `accuracy_graded_vs_flip_wholefile.csv` (whole files).

| | append, functions | append, whole files | splice, functions | splice, whole files |
|---|---|---|---|---|
| Median per-file slope of P(AI) per 100% human | −0.02 | −0.08 | −0.13 | −0.13 |
| Proportional-mix slope (for comparison) | −0.985 | −0.985 | −0.985 | −0.985 |
| Files still ≥ 0.773 at 75% human | 88% | 80% | 77% | 76% |
| Mixed-file scores that are extreme (< 0.1 or > 0.9) | 79% | 73% | 66% | 61% |
| Mixed-file scores in the middle (0.3-0.7) | 4% | 6% | 9% | 13% |
| Files with a drop > 0.05 whose largest single step holds ≥ 80% of the drop | 77% of 81 | 73% of 112 | 76% of 127 | 76% of 132 |
| Mean \|P(AI) − AI fraction\| | 0.28 | 0.27 | 0.26 | 0.26 |

**Verdict (unchanged by the whole-file follow-up): DroidDetect's P(AI) is not a measure of how much of a file is AI.**
- **It barely falls:** with whole human files at 75% of the code it still averages 0.85-0.87, against about 0.25 for a proportional score. The median file slope is −0.08 to −0.13 per 100% human.
- **Where it falls, it drops:** when a file's score falls, about three quarters of the drop comes in one step. Most scores stay at the extremes.
- **The clean cases agree:** where the human part alone really scores ≤ 0.05, half-human files still average 0.81-0.93.
- **What changed:** the whole-file curves are a little steeper than the function curves, with 0.01-0.04 more drop at each level and up to 8 points fewer files flagged at 75%. That is not enough to change the picture.

So the score works as a yes/no ("contains AI-looking code") signal, not a percentage, which supports note 6.

## Caveats

- **The human material is not perfectly clean in either version:**
  - Cut-out functions score 0.665 on their own.
  - Whole human files score ≤ 0.05 one at a time, but joined they score higher (0.64 at 75%, when about 10 short files are needed).
  - The function version overstates the under-reaction by a few points (see the follow-up). The clean subset (≤ 0.05 alone, up to 50%) gives the same conclusion.
  - Up to 75% human there is no clean test, because there are no long enough single human files that score ≤ 0.05.
- **Short human files were chosen by label:** the whole-file pool's short files were picked for scoring by their human-written label (scoring every short file would have cost more), then filtered by score.
- **Possible training overlap:** only the test split is used, but DroidCollection test files can still share tasks or templates with the training data.
- **Circular pools:** pools are chosen by DroidDetect's own score, as agreed, so the AI pool is by construction files DroidDetect is sure about. The base files average 0.985.
- **Synthetic mixing:** whole functions stuck together, and comments inserted at random statement lines, are not how students actually write code together with AI.
- **Small groups:** some sources have 1-6 base files in the breakdown.
- **Threshold:** the 0.773 cut was matched on student data, not on DroidCollection.


## Files and rerun

```
.venv/bin/python scripts/50_dc_prepare.py              # step 8: read parquet, summaries, candidates -> data/droidcollection/partC.sqlite
.venv/bin/python scripts/51_dc_score.py --kind candidate  # score candidates (resumable)
.venv/bin/python scripts/52_dc_pools_and_mixes.py      # step 9-11: pools, 2,000 code mixes, 1,600 comment mixes
.venv/bin/python scripts/51_dc_score.py                # score the mixes (resumable)
.venv/bin/python scripts/53_dc_mixing_analysis.py      # steps 10-13: tables + figures
.venv/bin/python scripts/54_dc_human_part_check.py     # check: human part scored alone
# step 10 follow-up, whole human files
.venv/bin/python scripts/55_dc_wholefile_mixes.py --candidates   # short human files -> store
.venv/bin/python scripts/51_dc_score.py --kind wf_short_candidate
.venv/bin/python scripts/55_dc_wholefile_mixes.py --mixes        # 2,000 whole-file mixes + 800 human-alone texts
.venv/bin/python scripts/51_dc_score.py
.venv/bin/python scripts/56_dc_wholefile_analysis.py             # tables + figures, both versions side by side
```

Seed 448 throughout. Checks are in `checks.csv` and `checks_wholefile.csv`. Figures are in `figs/`: `code_mix_curves`, `code_mix_histograms`, `code_mix_flagged_share`, `comment_mix`, `breakdown_curves`, `code_mix_wholefile_curves`, `code_mix_versions_compare`.
