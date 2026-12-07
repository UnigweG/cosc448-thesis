# COSC 448: PR file-overlap "style" feature, all years

Repo: `/Users/igwe/Desktop/cosc448-thesis`. Start by reading `README.md`, `scripts/common.py`, `scripts/07_github_api.py`,
`scripts/08_process_metrics.py`, `scripts/03b_sonar_extra.py` and `results/detect/RUN_SUMMARY.md`. Use `.venv/bin/python`.
Create a new local branch `feat/pr-overlap` from `d2-v3` (PR #4 into `dev` is still open, so build on top of it).

## Where this comes from (Discord, 2026-10-23, Gabriel + teammate eeyore + supervisor Dr. Bowen Hui)

The TAs notice students make few PRs early in the term and many more later. They suspect the later PRs are partly AI redoing
earlier work, because those PRs touch the same files as earlier, already-merged PRs. The idea: capture this as a "style" feature.
Agreed first approach: **file overlap** = how often a PR touches files from PRs merged in the previous weeks (easy to pull from the
GitHub data). Later ideas, NOT for now: git blame (how much merged code is rewritten within weeks), burn-up chart.
Caveat raised: some rework is normal iteration, so we need a baseline and a way to separate fixes/refactors from AI redo.
Dr. Hui's steer: try ONE approach, write down its assumptions and the cases it cannot handle, and use that as the discussion point
at the next meeting. So the deliverable is the feature AND an honest `ASSUMPTIONS.md`.

## Scope: ALL repos, all years

2022 (4 repos), 2023, 2024, 2025 (68 repos in `config/repo_selection.txt`), 2026 (the capstone). Do not pilot on a subset only;
you may test on one repo first, but the final run covers everything.

## Hard rules

- NO `git push`, NO `gh pr create`, NO uploads or any GitHub writes. Commit locally on `feat/pr-overlap` only. Commit messages
  must have NO Claude/AI trailers or attribution (a hook rejects them).
- GitHub access is read-only (GraphQL queries, `git fetch` of `refs/pull/*`). Source clones in `data/repos/` have push disabled.
- Do not touch other branches, tags or the stash. Do not delete anything you did not create. `data/` is git-ignored.
- Never print or commit GitHub logins/emails in outputs that are committed (the PR JSON holds them; results CSVs must not).
  Use a per-repo anonymous author code if you need author-level numbers, or skip author-level numbers.
- No Claude API calls from scripts. This feature needs no models.

## Data

- 2023-25: `data/github/<year>/<repo>/prs.json` exists (14,354 PRs) and clones in `data/repos/<year>/<repo>` have every PR head
  under `refs/pull/`. Each PR has number, createdAt, mergedAt, state, author login, baseRefName, headRefName, additions, deletions,
  `changedFiles`, and `commits(first:100)` with oids (plus `totalCount`). There is NO per-PR file list.
- 2022 and 2026 are not in `config/repo_selection.txt`. They are on GitHub and `gh` has read access:
  `UBCO-COSC-499-Summer-2022/{api-development-and-testing-project1-helpya-services-inc, database, hot-desking-deploy,
  matlab-to-python-application-translation-project2-nrc}` (81, 1, 8, 158 PRs) and
  `UBCO-COSC499-S2026/capstone-capstone-project-team-11` (228 PRs, 206 merged). Their local clones are at
  `data/repos/2022/<repo>` and `data/repos/2026/capstone-project-team-11` (note: the clone folder is `capstone-project-team-11`,
  the GitHub repo is `capstone-capstone-project-team-11`) and currently have NO PR refs and no `data/github` JSON.
  Write a small script `scripts/07b_github_extra.py` that, for these five repos only, (a) downloads PRs and issues using the
  query and helpers in `07_github_api.py` (import it with importlib, as `03b_sonar_extra.py` does) into `data/github/<year>/<repo>/`,
  and (b) fetches PR heads into the clone with
  `git -C <clone> fetch https://github.com/<org>/<repo>.git '+refs/pull/*/head:refs/pull/*/head'`.
  Careful: `common.DATA` is already `data/repos`, and `common.repo_dir(year, repo)` gives the clone path.
  (Do not touch the org label typo `UBCOCOSC499-S2026` in `03b_sonar_extra.py`; it is only a label there.)

## Method: `scripts/23_pr_overlap.py`

1. **Files per PR, locally from git, no extra API calls.** For each PR, take its commit oids from `prs.json`, keep non-merge
   commits, and union the files they changed (batch the git calls; use `git log --no-walk --no-merges --name-only --format=%H`
   or `diff-tree`). Record `commits_total`, `commits_listed`, `commits_missing_locally`, and `files_complete` = false when
   `commits_total` > listed (the query lists only the first 100) or any oid is missing.
2. **Validate against GitHub.** Compare your file count per PR with GitHub's `changedFiles`. Report the share that match exactly,
   within +-1, and the median ratio, by year. Union-of-commits can exceed the net diff (file touched then reverted), so a
   systematic gap is expected: quantify it, do not hide it.
3. **File hygiene.** Drop lockfiles, `node_modules`, build/dist, minified and generated files from the overlap calculation
   (reuse the exclusions in `03_sonar_scan.py` plus lockfile names). Compute two variants: `all` (after hygiene) and `code`
   (source-code extensions only, same list as `scripts/20_file_detect.py`). Primary = `code`; keep both.
4. **Overlap definition.** Consider merged PRs only, ordered by `mergedAt`. Exclude bot authors (login ends in `[bot]` or
   contains `dependabot`) and PRs with no files. For PR P merged at t, let R_W = the union of files of all OTHER merged PRs with
   `mergedAt` in (t - W days, t). For W in {14, 28}: `overlap_share_W` = |files(P) intersect R_W| / |files(P)|, and
   `overlap_any_W` = 1 if the intersection is non-empty. Also `overlap_share_prev_PR`-style variants are NOT needed.
   Record `base_branch` and whether it is the default branch; merged PRs into non-default branches are kept but flagged.
5. **Term shape (the TAs' observation).** Per repo, per ISO week since its first merged PR: PR count, mean overlap share, share of
   PRs with overlap >= 0.5. Per repo: PRs in the first half vs the second half of the term (by calendar time between first and
   last merged PR), and the ratio; mean overlap share in each half; slope of weekly PR count (simple OLS, descriptive only).
6. **Outputs** in `results/pr_overlap/` (no logins): `pr_level.csv` (year, repo, pr_number, merged_week, n_files, flags,
   overlap_share_14/28, overlap_any_14/28, for `code` and `all`), `repo_level.csv`, `weekly.csv`, `validation_changedfiles.csv`,
   `DATA_DICTIONARY.md`, and `ASSUMPTIONS.md`.
7. **Cross-year summary** `results/pr_overlap/year_summary.csv`: per year, median and mean of the repo-level numbers, n repos,
   with a plain note that 2022 is n=4 and 2026 is n=1 and that the 2022 baseline repos have few PRs (database has 1, hot-desking
   has 8): year comparisons are descriptive, no hypothesis tests unless the numbers justify them.

## `ASSUMPTIONS.md` must list, at minimum

- Overlap is a proxy: it includes normal iteration, bug fixes, refactors and review rounds, so it is an upper bound on AI redo and
  cannot separate them.
- Squash/rebase merges, renamed or moved files (no rename tracking), force-pushes, stacked PRs into non-default branches, and
  merge commits from the base branch inside a PR can distort file lists.
- 100-commit cap and missing commits; the validation numbers above.
- Windows 14 and 28 days are arbitrary; PRs merged the same day are treated as "recent" to each other.
- A baseline is needed: 2022 is tiny; 2023 may contain some AI use; say what the numbers can and cannot support.
- Which cases it cannot handle, as discussion points for the next meeting.

## Tests and process

- Add pytest tests under `tests/` with a tiny fixture git repo (follow the style of the existing tests): overlap inside and
  outside the window, bot exclusion, lockfile exclusion, truncated commit list flag. Run the full test suite.
- Test on one repo first, then run everything. Save progress/logs under `logs/pr_overlap/` (git-ignored).
- Verify: every repo present, row counts sane, no duplicate keys, no NaN where a value is defined; spot-check 3 PRs by hand with
  `git`. Write `results/pr_overlap/RUN_SUMMARY.md` (what ran, counts per year, validation result, caveats, rerun commands).
- Commit in sensible commits on `feat/pr-overlap`. Do not push. When done, print a 10-line summary as your last message and say
  that pushing / opening a PR is left to the user.
