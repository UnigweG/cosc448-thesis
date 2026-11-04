"""Per-file and per-commit git history features (the "git blame / history of the file from conception" item).
Python only: every scored Python file, and only commits' changes to .py files (outside vendored directories).

For every scored Python file (results/detect/file_level.csv) and every repo's commit log:

  file level   commits touching the file, distinct authors, lines added and deleted over its life, churn ratio
               ((added + deleted) / final lines), age in days (first commit to last commit), and from `git blame` the
               number of distinct authors of the surviving lines, the largest author's share, and the median age of
               the surviving lines relative to the end of the repo's history.
  commit level files touched per commit, how many of them were new versus already existing, lines added/deleted.
  repo level   the commit-level numbers summarised per repo, joined with file-level means.

Caveats: the 2022 repos span only 30-85 days of history against about 200 for 2023-25, so absolute ages are not
comparable across years (use the *_share_of_history column); history is followed by current path only (--no-renames), so a renamed file starts a new history at the
rename; merge commits are skipped; author names are as committed (one student with two git identities counts as two).

    python3 scripts/26_history.py
"""
import os
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, RESULTS  # noqa: E402

OUT = RESULTS / "feedback"
OUT.mkdir(parents=True, exist_ok=True)
CLT_GIT = "/Library/Developer/CommandLineTools/usr/bin/git"
GIT = os.environ.get("GIT", CLT_GIT if Path(CLT_GIT).exists() else "git")
SRC_EXT = {".py"}  # Python only: commit-level numbers count changes to .py files, not to other languages
SKIP_DIRS = {"node_modules", "venv", "site-packages", "dist", "build", "vendor", "bower_components", "third_party", ".venv"}
DAY = 86400


def run(repo_dir, *args):
    return subprocess.run([GIT, "-C", str(repo_dir), *args], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def is_source(path):
    if any(p in SKIP_DIRS for p in path.split("/")[:-1]) or path.endswith(".min.js"):
        return False
    return "." in path.rsplit("/", 1)[-1] and "." + path.rsplit(".", 1)[-1].lower() in SRC_EXT


def parse_log(repo_dir):
    """Commits oldest first: [(sha, author, ts, [(path, added, deleted)])] restricted to source paths."""
    out = run(repo_dir, "log", "--no-merges", "--numstat", "--no-renames", "--format=C|%H|%an|%at")
    commits, cur = [], None
    for line in out.splitlines():
        if line.startswith("C|"):
            _, sha, author, ts = line.split("|", 3)
            cur = (sha, author, int(ts), [])
            commits.append(cur)
        elif line and cur is not None:
            a, d, p = line.split("\t", 2)
            if a != "-" and is_source(p):
                cur[3].append((p, int(a), int(d)))
    commits.reverse()
    return commits


def blame(repo_dir, path):
    try:
        out = run(repo_dir, "blame", "--line-porcelain", "-w", "HEAD", "--", path)
    except subprocess.CalledProcessError:
        return None
    authors, times = [], []
    for line in out.splitlines():
        if line.startswith("author "):
            authors.append(line[7:])
        elif line.startswith("author-time "):
            times.append(int(line[12:]))
    return authors, times


def main():
    f = pd.read_csv(RESULTS / "detect" / "file_level.csv", usecols=["year", "repo", "path", "sloc", "lines", "language"], low_memory=False)
    f = f[f.language == "python"]
    file_rows, commit_rows = [], []
    for (year, repo), files in f.groupby(["year", "repo"]):
        rd = DATA / str(year) / repo
        commits = parse_log(rd)
        if not commits:
            continue
        end_ts = commits[-1][2]
        start_ts = commits[0][2]
        seen = set()
        per = defaultdict(lambda: {"commits": 0, "authors": set(), "added": 0, "deleted": 0, "first": None, "last": None})
        for sha, author, ts, changes in commits:
            if not changes:  # commit changed no Python file: not part of Python history
                continue
            new = sum(1 for p, _, _ in changes if p not in seen)
            seen.update(p for p, _, _ in changes)
            commit_rows.append({"year": year, "repo": repo, "commit": sha, "ts": ts, "author": author,
                                "week_of_term": (ts - start_ts) / (7 * DAY), "files_touched": len(changes), "files_new": new,
                                "files_existing": len(changes) - new, "lines_added": sum(a for _, a, _ in changes),
                                "lines_deleted": sum(d for _, _, d in changes)})
            for p, a, d in changes:
                s = per[p]
                s["commits"] += 1
                s["authors"].add(author)
                s["added"] += a
                s["deleted"] += d
                s["first"] = ts if s["first"] is None else s["first"]
                s["last"] = ts

        paths = list(files.path)
        with ThreadPoolExecutor(max_workers=6) as ex:
            blames = list(ex.map(lambda p: blame(rd, p), paths))
        for (_, r), b in zip(files.iterrows(), blames):
            s = per.get(r.path)
            row = {"year": year, "repo": repo, "path": r.path, "language": r.language, "sloc": r.sloc,
                   "repo_history_days": (end_ts - start_ts) / DAY}
            if s:
                row.update(commits=s["commits"], authors=len(s["authors"]), lines_added_life=s["added"],
                           lines_deleted_life=s["deleted"], churn_ratio=(s["added"] + s["deleted"]) / max(r.lines, 1),
                           deleted_share_of_added=s["deleted"] / s["added"] if s["added"] else np.nan,
                           age_days=(s["last"] - s["first"]) / DAY, first_commit_week=(s["first"] - start_ts) / (7 * DAY),
                           created_after_share_of_term=(s["first"] - start_ts) / max(end_ts - start_ts, 1))
            if b and b[0]:
                au, ti = b
                vc = pd.Series(au).value_counts()
                row.update(blame_lines=len(au), blame_authors=len(vc), blame_top_author_share=vc.iloc[0] / len(au),
                           blame_median_line_age_days=float(np.median([(end_ts - t) / DAY for t in ti])),
                           blame_share_lines_last_14d=float(np.mean([(end_ts - t) <= 14 * DAY for t in ti])),
                           blame_median_line_age_share_of_history=float(np.median([(end_ts - t) / max(end_ts - start_ts, 1) for t in ti])))
            file_rows.append(row)
        print(year, repo, len(commits), "commits", len(paths), "files", flush=True)

    fl = pd.DataFrame(file_rows)
    cl = pd.DataFrame(commit_rows)
    fl.to_csv(OUT / "history_file_level.csv", index=False)
    cl.to_csv(OUT / "history_commit_level.csv", index=False)

    rl = cl.groupby(["year", "repo"]).agg(
        commits=("commit", "size"), authors=("author", "nunique"), files_touched_mean=("files_touched", "mean"),
        files_touched_median=("files_touched", "median"), files_touched_std=("files_touched", "std"),
        lines_added_per_commit_mean=("lines_added", "mean"), lines_added_per_commit_median=("lines_added", "median"),
        lines_deleted_per_commit_mean=("lines_deleted", "mean"), lines_added_total=("lines_added", "sum"),
        lines_deleted_total=("lines_deleted", "sum"), file_touches=("files_touched", "sum"), new_touches=("files_new", "sum"),
        existing_touches=("files_existing", "sum")).reset_index()
    rl["share_touches_on_existing_files"] = rl.existing_touches / rl.file_touches
    rl["deleted_over_added"] = rl.lines_deleted_total / rl.lines_added_total
    fr = fl.groupby(["year", "repo"]).agg(
        scored_files=("path", "size"), file_commits_mean=("commits", "mean"), file_commits_median=("commits", "median"),
        file_authors_mean=("authors", "mean"), file_churn_ratio_median=("churn_ratio", "median"),
        file_age_days_median=("age_days", "median"), blame_authors_mean=("blame_authors", "mean"),
        blame_top_author_share_mean=("blame_top_author_share", "mean"),
        blame_share_lines_last_14d_mean=("blame_share_lines_last_14d", "mean")).reset_index()
    rl = rl.merge(fr, on=["year", "repo"], how="left")
    pyq = pd.read_csv(RESULTS / "detect" / "file_level.csv", usecols=["year", "repo", "language", "sq_duplicated_lines_density", "sq_ncloc"],
                      low_memory=False)
    pyq = pyq[pyq.language == "python"].groupby(["year", "repo"]).agg(
        py_dup_density_file_mean=("sq_duplicated_lines_density", "mean"), py_sq_ncloc=("sq_ncloc", "sum")).reset_index()
    sq = pyq
    rl = rl.merge(sq, on=["year", "repo"], how="left")
    rl.to_csv(OUT / "history_repo_level.csv", index=False)

    # year summary of repo-level metrics: mean, median, std (repos are the unit)
    rows = []
    for c in [c for c in rl.columns if c not in ("year", "repo")]:
        for y, g in rl.groupby("year"):
            s = g[c].dropna()
            rows.append({"year": y, "metric": c, "repos": len(s), "mean": s.mean(), "median": s.median(),
                         "std": s.std(ddof=1) if len(s) > 1 else np.nan})
    pd.DataFrame(rows).to_csv(OUT / "history_year_summary.csv", index=False)

    # file-level summary per year (files are the unit; 2022 and 2026 are 1-4 repos, so read with the repo counts)
    rows = []
    for c in ["commits", "authors", "lines_added_life", "churn_ratio", "deleted_share_of_added", "age_days", "blame_authors",
              "blame_top_author_share", "blame_median_line_age_days", "blame_median_line_age_share_of_history",
              "blame_share_lines_last_14d"]:
        for y, g in fl.groupby("year"):
            s = g[c].dropna()
            rows.append({"year": y, "metric": c, "files": len(s), "repos": g.repo.nunique(), "mean": s.mean(), "median": s.median(),
                         "std": s.std(ddof=1)})
    pd.DataFrame(rows).to_csv(OUT / "history_file_year_summary.csv", index=False)
    print("done", len(fl), "files", len(cl), "commits")


if __name__ == "__main__":
    main()
