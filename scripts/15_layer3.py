"""Layer 3 of the AI evidence: process and code descriptives that sit next to the traces and the detector.

Not detector inputs and not proof of anything. They describe how pull requests that carry an AI trace differ from the
other pull requests of the same repositories, and how plain code descriptives move by year.

  results/layer3_traced_prs.csv     per metric: traced vs untraced pull requests inside the repositories that have a
                                    trace (n, medians, Mann-Whitney p, and a within-repository comparison)
  results/layer3_traced_commits.csv traced vs untraced commits inside the repositories that have a trace: lines changed,
                                    files changed and message length per commit
  results/layer3_commits_by_year.csv per year: median over repositories of each repository's median lines changed,
                                    files changed and message length per commit (human, non-merge commits)
  results/layer3_code_by_year.csv   per year: median over repositories of each repository's median function length,
                                    docstring length (Python), cyclomatic complexity per Python function

Traced pull request = a human-authored pull request with at least one commit that carries a trace (co-author trailer,
agent account, explicit attribution; scripts/ai_detect/provenance.py). Everything is aggregate; no names appear.

    python scripts/15_layer3.py
"""
import ast
import warnings
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from ai_detect import benchmark as bm
from ai_detect.provenance import traced_commits
from common import RESULTS, ROOT, read_selection, repo_dir

GITHUB = ROOT / "data" / "github"
warnings.filterwarnings("ignore", category=SyntaxWarning)  # student code is parsed, not run
UNITS = ROOT / "data" / "ai" / "units"
HOUR = 3600


def _pm():
    spec = importlib.util.spec_from_file_location("pm08", Path(__file__).parent / "08_process_metrics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pr_table(pm, prs, traced_shas, snap_t):
    """One row per human-authored pull request merged on or before the snapshot."""
    rows = []
    for p in prs:
        a = (p["author"] or {}).get("login", "")
        if not a or pm.is_bot("", "", a) or pm.is_agent("", "", a) or not p["mergedAt"] or pm.ts(p["mergedAt"]) > snap_t:
            continue
        a = a.lower()
        revs = [r for r in p["reviews"]["nodes"] if r["author"] and r["author"]["login"].lower() != a and r["submittedAt"]
                and not pm.is_bot("", "", r["author"]["login"]) and not pm.is_agent("", "", r["author"]["login"])]
        oids = {c["commit"]["oid"] for c in p["commits"]["nodes"]}
        rows.append({
            "traced": bool(oids & traced_shas),
            "size": p["additions"] + p["deletions"], "files": p["changedFiles"], "commits": p["commits"]["totalCount"],
            "first_review_h": (min(pm.ts(r["submittedAt"]) for r in revs) - pm.ts(p["createdAt"])) / HOUR if revs else np.nan,
            "ttm_h": (pm.ts(p["mergedAt"]) - pm.ts(p["createdAt"])) / HOUR,
            "comments": p["comments"]["totalCount"] + sum(r["comments"]["totalCount"] for r in p["reviews"]["nodes"])})
    return pd.DataFrame(rows)


def traced_vs_untraced():
    pm = _pm()
    inv = pd.read_csv(RESULTS / "repo_inventory.csv").set_index("repo")
    res = pd.read_csv(RESULTS / "results.csv").set_index("repo")
    frames = []
    for org, repo, year in read_selection():
        path = repo_dir(year, repo)
        if not path.exists():
            continue
        snap = res.loc[repo, "commit_sha"]
        tr = set(traced_commits(path, snap))
        if not tr:
            continue
        created = pm.ts(inv.loc[repo, "created_at"])
        snap_t = int(pm.git(path, "show", "-s", "--format=%ct", snap))
        prs = [p for p in json.loads((GITHUB / str(year) / repo / "prs.json").read_text())
               if created <= pm.ts(p["createdAt"]) <= snap_t]
        t = pr_table(pm, prs, tr, snap_t)
        frames.append(t.assign(repo=repo, cohort_year=year, n_traced_commits=len(tr)))
    return pd.concat(frames, ignore_index=True)


def compare(prs, metrics=("size", "files", "commits", "first_review_h", "ttm_h", "comments")):
    rows = []
    for m in metrics:
        a, b = prs[prs.traced][m].dropna(), prs[~prs.traced][m].dropna()
        # within each repository that has both kinds: difference of medians; sign test over repositories
        diffs = []
        for _, g in prs.groupby("repo"):
            x, y = g[g.traced][m].dropna(), g[~g.traced][m].dropna()
            if len(x) and len(y):
                diffs.append(x.median() - y.median())
        mw = stats.mannwhitneyu(a, b, alternative="two-sided").pvalue if len(a) and len(b) else np.nan
        rows.append({"metric": m, "n_traced": len(a), "n_untraced": len(b), "median_traced": a.median(),
                     "median_untraced": b.median(), "mannwhitney_p": mw, "repos_with_both": len(diffs),
                     "repos_traced_higher": int(sum(d > 0 for d in diffs)),
                     "median_within_repo_diff": float(np.median(diffs)) if diffs else np.nan})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- commits (git log)
# the trace itself (trailer, "generated with" footer) is not part of the message length it is compared on
TRAILER = __import__("re").compile(r"^.*(co-authored-by:|generated with|\U0001F916).*$", __import__("re").I | __import__("re").M)


def commit_table(path, snap, created, snap_t, traced_shas, pm):
    """One row per human non-merge commit in the window: lines and files changed, message length, traced or not."""
    import re
    out = pm.git(path, "log", snap, "--no-merges", "--shortstat", "--format=%x1e%H%x1f%an%x1f%ae%x1f%at%x1f%B%x1f")
    rows = []
    for rec in out.split("\x1e")[1:]:
        head, _, stat = rec.partition("\x1f")[0], None, rec.rsplit("\x1f", 1)[-1]
        sha, name, email, at, body = rec.split("\x1f", 4)[:5]
        if not (created <= int(at) <= snap_t) or pm.is_bot(name, email):
            continue
        files = re.search(r"(\d+) files? changed", stat)
        ins = re.search(r"(\d+) insertions?", stat)
        dele = re.search(r"(\d+) deletions?", stat)
        rows.append({"traced": sha in traced_shas, "files": int(files.group(1)) if files else 0,
                     "lines": (int(ins.group(1)) if ins else 0) + (int(dele.group(1)) if dele else 0),
                     "message_chars": len(TRAILER.sub("", body).strip())})
    return pd.DataFrame(rows)


def commits(pm):
    inv = pd.read_csv(RESULTS / "repo_inventory.csv").set_index("repo")
    res = pd.read_csv(RESULTS / "results.csv").set_index("repo")
    frames = []
    for org, repo, year in read_selection():
        path = repo_dir(year, repo)
        if not path.exists():
            continue
        snap = res.loc[repo, "commit_sha"]
        created = pm.ts(inv.loc[repo, "created_at"])
        snap_t = int(pm.git(path, "show", "-s", "--format=%ct", snap))
        t = commit_table(path, snap, created, snap_t, set(traced_commits(path, snap)), pm)
        frames.append(t.assign(repo=repo, cohort_year=year))
    return pd.concat(frames, ignore_index=True)


def commits_by_year(c):
    per = c.groupby(["cohort_year", "repo"])[["lines", "files", "message_chars"]].median().reset_index()
    out = []
    for m in ("lines", "files", "message_chars"):
        g = {y: per.loc[per.cohort_year == y, m].dropna() for y in (2023, 2024, 2025)}
        out.append({"metric": m + "_per_commit" if m != "message_chars" else m,
                    **{f"n_repos_{y}": len(v) for y, v in g.items()}, **{f"median_{y}": v.median() for y, v in g.items()},
                    "kruskal_p_uncorrected": stats.kruskal(*g.values()).pvalue})
    return pd.DataFrame(out)


def traced_commits_compare(c):
    tr = c[c.repo.isin(c[c.traced].repo.unique())]
    rows = []
    for m in ("lines", "files", "message_chars"):
        a, b = tr[tr.traced][m], tr[~tr.traced][m]
        diffs = [g[g.traced][m].median() - g[~g.traced][m].median() for _, g in tr.groupby("repo") if g.traced.any() and (~g.traced).any()]
        rows.append({"metric": m, "n_traced": len(a), "n_untraced": len(b), "repos": tr.repo.nunique(),
                     "median_traced": a.median(), "median_untraced": b.median(),
                     "mannwhitney_p": stats.mannwhitneyu(a, b).pvalue, "repos_traced_higher": int(sum(d > 0 for d in diffs)),
                     "repos_with_both": len(diffs)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- code descriptives by year
def docstring_len(text):
    try:
        node = ast.parse(bm.normalize_text(text)).body[0]
        return len(ast.get_docstring(node) or "")
    except (SyntaxError, IndexError, ValueError, TypeError):
        return np.nan


def python_cc(text):
    from radon.complexity import cc_visit
    try:
        blocks = cc_visit(bm.normalize_text(text))
        return blocks[0].complexity if blocks else np.nan
    except Exception:
        return np.nan


def code_by_year():
    rows = []
    for f in sorted(UNITS.glob("*.jsonl.gz")):
        year, repo = f.name[:-len(".jsonl.gz")].split("__", 1)
        u = pd.DataFrame(bm.read_jsonl(f))
        if u.empty:
            continue
        u = u[(u.kind == "function") & (~u.is_test)]
        if u.empty:
            continue
        py = u[u.language == "python"]
        rows.append({"cohort_year": int(year), "repo": repo, "functions": len(u),
                     "function_sloc": u.sloc.median(),
                     "py_functions": len(py),
                     "py_docstring_len": np.nanmedian([docstring_len(t) for t in py.text]) if len(py) >= 5 else np.nan,
                     "py_function_cc": np.nanmedian([python_cc(t) for t in py.text]) if len(py) >= 5 else np.nan})
    r = pd.DataFrame(rows)
    out = []
    for m in ("function_sloc", "py_docstring_len", "py_function_cc"):
        g = {y: r.loc[r.cohort_year == y, m].dropna() for y in (2023, 2024, 2025)}
        p = stats.kruskal(*[v for v in g.values() if len(v)]).pvalue if all(len(v) > 1 for v in g.values()) else np.nan
        out.append({"metric": m, **{f"n_repos_{y}": len(v) for y, v in g.items()},
                    **{f"median_{y}": v.median() for y, v in g.items()}, "kruskal_p_uncorrected": p})
    return pd.DataFrame(out), r


def main():
    prs = traced_vs_untraced()
    c = compare(prs)
    c.to_csv(RESULTS / "layer3_traced_prs.csv", index=False, float_format="%.4g")
    print(f"{int(prs.traced.sum())} traced and {int((~prs.traced).sum())} untraced merged PRs in {prs.repo.nunique()} repositories")
    print(c.to_string(index=False))
    c = commits(_pm())
    traced_commits_compare(c).to_csv(RESULTS / "layer3_traced_commits.csv", index=False, float_format="%.4g")
    commits_by_year(c).to_csv(RESULTS / "layer3_commits_by_year.csv", index=False, float_format="%.4g")
    print(traced_commits_compare(c).to_string(index=False))
    print(commits_by_year(c).to_string(index=False))
    by_year, per_repo = code_by_year()
    by_year.to_csv(RESULTS / "layer3_code_by_year.csv", index=False, float_format="%.4g")
    print(by_year.to_string(index=False))


if __name__ == "__main__":
    main()
