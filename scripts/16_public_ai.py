"""Public repositories whose AI-assisted commits declare themselves: a labelled positive set that is not from our course.

Positive = a whole function (Python, JavaScript, TypeScript) at least half of whose lines were last changed by a commit
that carries an explicit trace (co-author trailer naming an AI tool, agent account, or "generated with ..." line;
scripts/ai_detect/provenance.py), in a public repository found by searching commit messages. Lines without a trace are
never labelled, whatever the date: the absence of a trailer is not evidence of human authorship.

  search   GitHub commit search (read only) for AI co-author trailers in 2025, then filter repositories by language, size,
           fork status -> config/public_ai_repos.txt  (public repository names may appear in outputs)
  clone    clone those repositories with full history under data/external/public_ai/<owner>__<repo>
  units    extract the traced functions -> data/ai/public_ai.jsonl.gz (label 1), and write results/public_ai_selection.csv
  thin     keep at most --cap functions per repository, drop functions whose text repeats across repositories (many of
           the repositories are copies of the same vendor sample code), and keep repositories with >= --min functions
           -> data/ai/public_ai.jsonl.gz (the full set is kept as public_ai_all.jsonl.gz)
  oos-search, oos-clone, oos-units
           new pre-2022 public student-style repositories that the benchmark never used (same recipe as
           config/ai_human_repos.txt, another seed) -> config/oos_human_repos.txt, data/external/oos_human/,
           data/ai/oos_human.jsonl.gz (label 0, functions whose every line predates 2022-06-21): out-of-sample
           false-positive check for SC3

org:COSC-499-* is excluded from every search. Nothing is uploaded anywhere.

    python scripts/16_public_ai.py search --repos 60
    python scripts/16_public_ai.py clone
    python scripts/16_public_ai.py units
"""
import argparse
import json
import subprocess
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from ai_detect import benchmark as bm
from ai_detect.provenance import label_units, traced_commits
from ai_detect.units import repo_units
from common import RESULTS, ROOT

LIST = ROOT / "config" / "public_ai_repos.txt"
CLONES = ROOT / "data" / "external" / "public_ai"
OUT = ROOT / "data" / "ai" / "public_ai.jsonl.gz"
QUERIES = ["Co-Authored-By: Claude noreply@anthropic.com", "Generated with Claude Code",
           "Co-authored-by: Copilot", "Co-authored-by: Cursor Agent"]
WINDOWS = [("2025-03-01", "2025-04-15"), ("2025-04-16", "2025-05-31"), ("2025-06-01", "2025-07-15"),
           ("2025-07-16", "2025-08-31"), ("2025-09-01", "2025-10-15")]
LANGS = {"Python", "JavaScript", "TypeScript"}
EXCLUDE_OWNER_PREFIX = "COSC-499"
NOT_COURSE = ["-org:COSC-499-W2023", "-org:COSC-499-W2024", "-org:COSC-499-W2025"]  # never search the course organisations


def gh(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(out.stderr.strip()[:300])
    return out.stdout


def search(args):
    hits = Counter()
    for q in QUERIES:
        for lo, hi in WINDOWS:
            try:
                rows = json.loads(gh("search", "commits", "--author-date", f"{lo}..{hi}", "--limit", "100",
                                     "--json", "repository", "--", q, *NOT_COURSE))
            except RuntimeError as e:
                print("search failed:", e)
                continue
            for r in rows:
                full = r["repository"]["fullName"]
                if r["repository"]["owner"]["login"].upper().startswith(EXCLUDE_OWNER_PREFIX) or r["repository"]["isFork"]:
                    continue
                hits[full] += 1
            time.sleep(8)  # search API: 30 requests a minute
        print(q, "->", len(hits), "repositories so far", flush=True)
    keep = []
    for full, n in hits.most_common():
        try:
            info = json.loads(gh("api", f"repos/{full}"))
        except RuntimeError:
            continue
        if info["fork"] or info["archived"] or info["language"] not in LANGS or info["size"] > 80_000:
            continue
        keep.append((full, n, info["language"], info["size"]))
        if len(keep) >= args.repos:
            break
    LIST.write_text("# public repositories with AI-trace commits in 2025 (found by commit search); owner/repo, search hits, language, size KB\n"
                    + "\n".join(f"{f} {n} {l} {s}" for f, n, l, s in keep) + "\n")
    print(f"wrote {LIST} ({len(keep)} repositories)")


def read_list():
    return [l.split()[0] for l in LIST.read_text().splitlines() if l.strip() and not l.startswith("#")]


def clone(args):
    CLONES.mkdir(parents=True, exist_ok=True)
    for full in read_list():
        dest = CLONES / full.replace("/", "__")
        if dest.exists():
            continue
        r = subprocess.run(["git", "clone", "--quiet", f"https://github.com/{full}.git", str(dest)],
                           capture_output=True, text=True)
        print(("cloned " if r.returncode == 0 else "FAILED ") + full, flush=True)


def units(args):
    rows, sel = [], []
    for full in read_list():
        path = CLONES / full.replace("/", "__")
        if not path.exists():
            continue
        sha = bm._git(path, "rev-parse", "HEAD").strip()
        tr = traced_commits(path, sha)
        if not tr:
            continue
        us = [u for u in repo_units(path, sha) if u.kind == "function" and not u.is_test and 5 <= u.sloc <= 120]
        shares = label_units(path, sha, us, tr)
        pos = [u for u in us if shares.get(u.unit_id, 0) >= 0.5]
        sel.append({"repo": full, "traced_commits": len(tr), "functions": len(us), "traced_functions": len(pos)})
        rows += [{**u.as_row(), "label": 1, "source": full, "group": full, "generator": "public-trace",
                  "mode": "public", "split": "public"} for u in pos]
        print(f"{full}: {len(tr)} traced commits, {len(pos)} traced functions of {len(us)}", flush=True)
    bm.write_jsonl(rows, OUT)
    pd.DataFrame(sel).to_csv(RESULTS / "public_ai_selection.csv", index=False)
    print(f"wrote {OUT}: {len(rows)} traced functions from {len({r['source'] for r in rows})} repositories")


def thin_rows(rows, cap=30, min_per_repo=5, seed=0):
    """Dedupe by normalised text across repositories (first seen wins), cap per repository, drop thin repositories."""
    rng = np.random.default_rng(seed)
    seen, by_repo = set(), {}
    for i in rng.permutation(len(rows)):
        r = rows[i]
        key = bm.normalize_text(r["text"])
        if key in seen:
            continue
        seen.add(key)
        by_repo.setdefault(r["source"], []).append(r)
    return [r for repo in sorted(by_repo) if len(by_repo[repo]) >= min_per_repo for r in by_repo[repo][:cap]]


def thin(args):
    full = ROOT / "data" / "ai" / "public_ai_all.jsonl.gz"
    if not full.exists():
        OUT.rename(full)
    rows = thin_rows(bm.read_jsonl(full), args.cap, args.min, seed=0)
    bm.write_jsonl(rows, OUT)
    print(f"wrote {OUT}: {len(rows)} functions from {len({r['source'] for r in rows})} repositories")


OOS_LIST = ROOT / "config" / "oos_human_repos.txt"
OOS_CLONES = ROOT / "data" / "external" / "oos_human"
OOS_OUT = ROOT / "data" / "ai" / "oos_human.jsonl.gz"
TOPICS = ["capstone", "senior-design", "course-project", "university-project", "final-year-project", "student-project",
          "web-app", "fullstack"]


def oos_search(args):
    import random
    known = {l.split()[1].lower() for l in (ROOT / "config" / "ai_human_repos.txt").read_text().splitlines()
             if l.strip() and not l.startswith("#")}
    pool = {}
    for lang in ("Python", "JavaScript", "TypeScript"):
        for topic in TOPICS:
            try:
                rows = json.loads(gh("search", "repos", "--topic", topic, "--language", lang, "--created", "2018-01-01..2021-12-31",
                                     "--updated", "<2022-06-01", "--stars", "1..60", "--size", "1000..50000",
                                     "--include-forks=false", "--limit", "30", "--json", "fullName,language,owner",
                                     "--", *NOT_COURSE))
            except RuntimeError as e:
                print("search failed:", str(e)[:100])
                rows = []
            for r in rows:
                if r["owner"]["login"].upper().startswith(EXCLUDE_OWNER_PREFIX) or r["fullName"].lower() in known:
                    continue
                pool[r["fullName"]] = r["language"]
            time.sleep(8)
        print(lang, len(pool), "candidates so far", flush=True)
    rng = random.Random(449)
    pick = []
    for lang in ("Python", "JavaScript", "TypeScript"):
        names = sorted(n for n, l in pool.items() if l == lang)
        rng.shuffle(names)
        pick += [(n, lang) for n in names[:args.per_language]]
    OOS_LIST.write_text("# new pre-2022 public repositories, never used by the benchmark; owner/repo language (random.Random(449))\n"
                        + "\n".join(f"{n} {l}" for n, l in pick) + "\n")
    print(f"wrote {OOS_LIST} ({len(pick)} repositories)")


def oos_clone(args):
    OOS_CLONES.mkdir(parents=True, exist_ok=True)
    for l in OOS_LIST.read_text().splitlines():
        if not l.strip() or l.startswith("#"):
            continue
        full = l.split()[0]
        dest = OOS_CLONES / full.replace("/", "__")
        if not dest.exists():
            r = subprocess.run(["git", "clone", "--quiet", f"https://github.com/{full}.git", str(dest)], capture_output=True, text=True)
            print(("cloned " if r.returncode == 0 else "FAILED ") + full, flush=True)


def oos_units(args):
    rows = []
    for l in OOS_LIST.read_text().splitlines():
        if not l.strip() or l.startswith("#"):
            continue
        full = l.split()[0]
        path = OOS_CLONES / full.replace("/", "__")
        if not path.exists():
            continue
        sha = bm._git(path, "rev-parse", "HEAD").strip()
        us = [u for u in bm.pre_ai_units(path, sha, repo_units(path, sha)) if u.kind == "function" and not u.is_test and 5 <= u.sloc <= 120]
        rng = np.random.default_rng(0)
        us = [us[i] for i in rng.permutation(len(us))[:args.cap]]
        rows += [{**u.as_row(), "label": 0, "source": full, "group": full, "generator": "human", "mode": "oos", "split": "oos"} for u in us]
        print(f"{full}: {len(us)} pre-Copilot functions", flush=True)
    bm.write_jsonl(rows, OOS_OUT)
    print(f"wrote {OOS_OUT}: {len(rows)} functions from {len({r['source'] for r in rows})} repositories")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("search")
    p.add_argument("--repos", type=int, default=60)
    sub.add_parser("clone")
    sub.add_parser("units")
    p = sub.add_parser("thin")
    p.add_argument("--cap", type=int, default=30)
    p.add_argument("--min", type=int, default=5)
    p = sub.add_parser("oos-search")
    p.add_argument("--per-language", type=int, default=6)
    sub.add_parser("oos-clone")
    p = sub.add_parser("oos-units")
    p.add_argument("--cap", type=int, default=40)
    args = ap.parse_args()
    {"search": search, "clone": clone, "units": units, "thin": thin, "oos-search": oos_search, "oos-clone": oos_clone,
     "oos-units": oos_units}[args.cmd](args)


if __name__ == "__main__":
    main()
