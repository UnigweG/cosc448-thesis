# COSC 448 D2 v3: overnight data run

You are running unattended overnight. The user is asleep and cannot answer questions. Make sensible decisions,
write down every decision and every problem in `results/detect/RUN_SUMMARY.md`, and never invent numbers.
Everything must be real output from the real tools. If something fails, say so plainly in the summary.

Repo: `/Users/igwe/Desktop/cosc448-thesis`, branch `d2-v3` (cut from `dev`). Read `README.md`, `scripts/common.py`
and `scripts/03_sonar_scan.py` first. Use `.venv/bin/python`.

## Goal (supervisor's request: CSVs first, correct data before any report)

Years: 2022 = pre-AI baseline, 2023/2024/2025 = AI years (the 68 repos already in `config/repo_selection.txt`),
2026 = the user's capstone (n=1 for now).

Produce, for every year and every repo:
1. **SonarQube repo-level CSV** for the two new groups (2022, 2026) with the same columns as the existing 2023-25 results.
2. **File-level detector CSV**: one row per source file per repo per year, with the raw outputs of Binoculars and DroidDetect,
   joined with that file's SonarQube measures (bugs, vulnerabilities, code smells, reliability/security/maintainability
   ratings, ncloc, complexity, duplication, dead-code rule counts where the server provides them).
3. **Repo-level detector CSV**, derived from the file-level CSV (never scored separately).
4. **Manual-check kit for ZeroGPT and GPTZero** (these are closed web tools: do NOT call them, do NOT automate them).

## Hard rules

- NO `git push`, NO `gh pr`, NO uploads, NO network writes of any kind. Work stays local on `d2-v3`.
- Do not touch other branches, tags, or the stash. Do not rewrite history. Do not delete anything you did not create.
- Commit only on `d2-v3`. Commit messages must have NO Claude/AI trailers or attribution (a commit-msg hook rejects them).
- No paid/remote model APIs and no Claude API calls from scripts. Detectors run locally on Hugging Face models:
  Binoculars-style = `Qwen/Qwen2.5-Coder-1.5B` (observer) + `Qwen/Qwen2.5-Coder-1.5B-Instruct` (performer);
  DroidDetect = `project-droid/DroidDetect-Large-Binary` (base `answerdotai/ModernBERT-large`).
  All are already in `~/.cache/huggingface`. Set `HF_HUB_OFFLINE=1`. Use mps (device helper), fall back to cpu.
  Do not download other models.
- Source repos 2022 and capstone are READ-ONLY originals: make local clones under `data/repos/2022/` and `data/repos/2026/`
  (`git clone --local`, then disable the push URL like the other clones). Never write into the originals.
- The only allowed change outside the repo: `git -C "/Users/igwe/cosc 499/capstone-capstone-project-team-11" pull --ff-only`
  (the clone is clean and 17 commits behind). If it is not a clean fast-forward, skip the pull and note it.
- Keep `caffeinate -dimsu` running (it already is; start your own if `pgrep caffeinate` shows none).
- Spend tokens sparingly: the heavy work is local scripts. Launch long jobs in the background and wait for their exit
  notification; do not poll in a tight loop. Check progress at most every ~20-30 minutes.

## Inputs

- 2022: `/Users/igwe/Desktop/UBCO-COSC-499-Summer-2022/` has 4 folders. `database` has no source files: list it as skipped
  with the reason. The other 3 are real. `hot-desking-deploy` has ~3,000 source files, probably vendored or node_modules:
  apply the same exclusions as SonarQube (`EXCLUSIONS` in `03_sonar_scan.py`) and record what was excluded.
- 2023-25: clones should be in `data/repos/<year>/` (git-ignored). Verify they exist and match `config/repo_selection.txt`.
  If missing, re-clone read-only with `scripts/02_clone.sh` logic (`gh` is logged in). Report any that cannot be cloned.
- 2026: `/Users/igwe/cosc 499/capstone-capstone-project-team-11`.
- Scan the whole repo at its latest commit (HEAD), as the earlier scans did, and record the SHA.
- SonarQube 26.9 is running on localhost:9000 and `.env` has `SONAR_TOKEN`. Keep 26.9 for consistency. Project key
  `cosc448_<year>_<repo>` as in `03_sonar_scan.py`. Reuse existing server projects/results for 2023-25 if they are still on
  the server; rescan only what is missing. Languages SonarQube cannot analyse (e.g. MATLAB `.m`) must be recorded, not hidden.

## Steps

### 0. Preflight (stop and write `results/detect/STOPPED.md` if any of these fail and you cannot fix them)
branch is `d2-v3`; SonarQube UP; token present; models in cache; free disk > 20 GB; venv imports torch + transformers.
If packages are missing, install the versions pinned in `git show d2-v2-backup:requirements.txt` into `.venv`, nothing else.

### 1. Bring over the detector code (copy, do not merge branches)
`git show d2-v2-backup:<path> > <path>` for: `scripts/ai_detect/zero_shot.py`, `supervised.py`, `device.py`, `units.py`
(plus `__init__.py` trimmed to what these need). Read them first and adapt. Do not bring benchmark, ensemble, BinoDroid or report code.

### 2. SonarQube for 2022 and the capstone
Add the new repos to the scan flow with minimal changes to existing scripts (prefer a small new script or an extra-repos option).
Export the same repo-level metrics CSV schema as the existing results, so the years stack. Write `results/sonar_2022.csv` and
`results/sonar_2026.csv` (or the existing naming convention if there is one; follow the repo's style).
Also export per-file measures for every year (component tree API, paginated) to `results/detect/sonar_file_measures.csv`.

### 3. File-level detector driver: `scripts/20_file_detect.py`
- Enumerate source files per repo with the same exclusions plus generated/lock/min files. Write
  `results/detect/file_inventory.csv` with EVERY candidate file: year, repo, path, language, bytes, lines, sloc,
  included (yes/no) and the reason if no.
- Language/extension list: py, js, jsx, ts, tsx, java, c, cc, cpp, h, hpp, cs, go, php, rb, rs, kt, swift, m (MATLAB), sql, html, css.
  Add a column `detector_language_supported` for DroidDetect/Binoculars (they are trained mostly on mainstream languages; MATLAB,
  SQL, HTML, CSS are likely outside training data: score them anyway but flag it).
- Long files: split into chunks (first 512 tokens per Binoculars chunk, DroidDetect at its max length), score every chunk, and
  aggregate to the file by token-length-weighted mean. Never silently truncate a file to its start.
- Save ALL raw outputs per chunk and per file, not just a headline number: Binoculars score, observer log-perplexity,
  cross-perplexity, performer log-perplexity; DroidDetect logits, probability(AI), predicted label; token counts, chunk counts,
  chars, lines, sloc, language, repo, year, path, sha, device, model ids, timestamp.
- **Resumable**: append results as you go (SQLite or JSONL keyed by year/repo/path/content-hash). A rerun skips completed
  work. Failures go to `results/detect/failed.csv` with the error, are retried once at the end, and any still failing stay in
  `failed.csv` with the reason. Nothing is dropped without a record.
- **No time cap and no sampling.** Only a per-file hang guard. Process repos in order: 2022, 2026, 2025, 2024, 2023.
- Free model memory between repos if needed; machine is an M4 Pro with 24 GB.
- No calibrated threshold exists for the Qwen-based Binoculars, so store raw scores only, plus the percentile of each file's score
  across the whole run. For DroidDetect also store its own binary label. Say this in the summary.

### 4. Smoke test BEFORE the full run
Pick the smallest real repo, run steps 2-3 on it end to end, and check: all expected columns present; scores are finite and not
constant; row counts match the inventory; a rerun resumes and skips everything; the CSV joins with the Sonar file measures.
Print a time estimate for the full run from measured seconds per token. If the smoke test fails, fix and retry (up to 5
attempts). If still failing, write `STOPPED.md` explaining why and do NOT launch the full run.

### 5. Full run
Launch in the background: `nohup caffeinate -dimsu .venv/bin/python scripts/20_file_detect.py ... > logs/detect/run.log 2>&1 &`
(logs are git-ignored). Update `results/detect/PROGRESS.md` after every repo (repos done/total, files done/total, failures,
elapsed, estimated remaining), so the user can read it from a phone.

### 6. Aggregate
- `results/detect/file_level.csv` and one file per year (`file_level_<year>.csv`), detector columns + Sonar per-file measures.
- `results/detect/repo_level.csv` and per year: per repo, file counts, total sloc and tokens, token-weighted mean, median, std dev,
  min/max of each detector metric, share of files and share of sloc flagged by DroidDetect's own label, plus repo-level Sonar metrics.
  Also a data dictionary `results/detect/DATA_DICTIONARY.md` defining every column.
- `results/detect/manual_kit/`: for each repo, up to 5 files (the largest source files by sloc), each cut to at most 4,500
  characters at a line boundary, saved as `<year>/<repo>/file_N.txt`, plus `manual_kit.csv` listing them with blank columns
  `zerogpt_ai_percent`, `zerogpt_label`, `gptzero_ai_probability`, `gptzero_label`, `notes`.

### 7. Verify and report
Check: every repo present for every year; row counts equal inventory minus recorded failures; null/NaN rate per column;
no duplicate keys. Spot-check 3 files by hand against the raw output. Write `results/detect/RUN_SUMMARY.md`:
what ran, what was skipped and why, failures, counts per year, timing, caveats (Qwen pair differs from the original Falcon
Binoculars; n=3 for 2022 and n=1 for 2026; unsupported languages; no calibration), and the exact commands to rerun.
Commit the scripts, docs and CSVs on `d2-v3` (split into sensible commits, no AI attribution, no push).
Large intermediate files (raw chunk stores, logs) stay out of git; add to `.gitignore` if needed.

When done, print a 10-line summary as your last message.
