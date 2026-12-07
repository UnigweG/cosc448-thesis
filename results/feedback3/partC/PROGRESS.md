# Part C: progress / handoff

**Complete (2026-11-24): steps 8-13 are done, see README.md.** The notes below are the pause state from earlier the same day, kept for the record.


## Done

- **Step 8, download.** DroidCollection (`project-droid/DroidCollection`), test split only: one 65 MB parquet. The train and dev splits were not downloaded. Raw data is in `data/droidcollection/` (git-ignored by `data/`).
  - Test split: 105,826 rows. Python: 32,810. Python that parses: 29,544. Python at 30-300 SLOC: 10,305.
  - **Scoring candidates** (30-300 SLOC, parses, at least one def/class): **8,440** (8,438 unique texts). See `dc_row_counts.csv` and the other `dc_*.csv` summaries in this folder.
- **Scorer check:** rescoring 15 random student files reproduces their stored DroidDetect scores exactly (difference 0; `check_scorer_vs_student_scores.csv`).
- **Step 9, candidate scoring: partly done.** **7,229 of 8,440 candidates are scored** (about 1,200 left, roughly 3 minutes on MPS). Every text is committed to `data/droidcollection/partC.sqlite` as soon as it is scored, so a rerun resumes from there.

## Scripts

| Script | What it does | State |
|---|---|---|
| `scripts/50_dc_prepare.py` | Step 8: reads the test parquet, keeps Python, parses it, writes the summaries and puts the candidates in `partC.sqlite`. Also holds the shared helpers (store, DroidDetect scorer with the student-file chunking, SLOC rule). | done |
| `scripts/51_dc_score.py` | Scores every unscored text in `partC.sqlite`, keyed by text hash and resumable. `--kind` limits it to one kind of text; `--check-students N` runs the scorer check. | stopped at 7,229 / 8,440 candidates |
| `scripts/52_dc_pools_and_mixes.py` | Steps 9-11: builds the pools (AI ≥ 0.773, the round-1 50% matched cut; human ≤ 0.05), samples 200 AI base files spread across sources, and writes every code-mixing text (0/10/25/50/75% human SLOC, appended and spliced) and comment-mixing text (strip / swap / add human / add AI comments) into `partC.sqlite`. No scoring. | written, not run yet |
| `scripts/53_dc_mixing_analysis.py` | Steps 10-13: curves, threshold crossings, comment effects, breakdowns and the accuracy caveat. No scoring. | written, not run yet |

## To resume (in order)

```
cd /Users/igwe/Desktop/cosc448-thesis
.venv/bin/python scripts/51_dc_score.py --kind candidate     # finish the ~1,200 remaining candidates (~3 min)
.venv/bin/python scripts/52_dc_pools_and_mixes.py            # build pools + mixed texts
.venv/bin/python scripts/51_dc_score.py                      # score all mixed texts (~2,000+), resumable
.venv/bin/python scripts/53_dc_mixing_analysis.py            # tables + figures
```

The log of the stopped run is `logs/partC_score_candidates.log`.

## Remaining

- **Step 9, pools:** finish candidate scoring, run 52, and check the pool sizes. If the AI pool has fewer than about 200 files with at least 2 top-level def/class, or the human pool at ≤ 0.05 is too small, revisit the cuts. Then send the step-9 message to the coordinating session: pool sizes, threshold used, label make-up of each pool.
- **Step 10, code mixing:** score the mixed texts, then curves of P(AI) against human share and threshold crossings, for both placements.
- **Step 11, comment mixing:** strip / swap / add human comments / add AI comments.
- **Step 12, breakdown:** by classes, functions, SLOC and DroidCollection source/task.
- **Step 13, accuracy caveat:** does P(AI) track the AI fraction smoothly, or flip yes/no?
- **`README.md`** for Part C, with caveats: test split only, pools chosen by DroidDetect score (circular), and synthetic mixing is not real co-authoring.

## Open issues

- **Scripts 52 and 53 are untested:** they have not been run yet, so check their output before trusting it.
- **Pool sizes:** the AI and human pool sizes are not known until all candidates are scored.
- **No step-9 message yet:** the agent that wrote the scripts was stopped before step 9, so the coordinating session has not had the step-9 message.
