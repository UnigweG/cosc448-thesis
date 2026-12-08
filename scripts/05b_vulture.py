"""Dead code in Python files with vulture (Python-only add-on to 04c).

vulture parses each tracked Python file (nothing is executed) and reports unused imports,
variables, functions, classes, methods, attributes and unreachable code. The files are
scanned together as one project, so a name used in another file is not reported. Items
with confidence >= 60 are counted (vulture's own default threshold).

    results/vulture.csv   one row per repository with Python: vulture_items and one column
                          per item type; Python SLOC is in results.csv (py_sloc)

Uses the same file selection as 05_custom_metrics.py (git-tracked *.py minus the shared
exclusions). Reported per Python KLOC, only for repositories with >= 500 Python SLOC.
"""
import argparse
import importlib.util
from pathlib import Path

import pandas as pd
import vulture

from common import RESULTS, read_selection, repo_dir, select

MIN_CONFIDENCE = 60

_spec = importlib.util.spec_from_file_location("custom_metrics", Path(__file__).parent / "05_custom_metrics.py")
_cm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cm)


def scan(sources, min_confidence=MIN_CONFIDENCE):
    """{file name: source text} -> {item type: count} of unused code, plus 'vulture_items'."""
    v = vulture.Vulture()
    for name, text in sources.items():
        v.scan(text, filename=name)
    counts = {}
    for item in v.get_unused_code(min_confidence=min_confidence):
        col = "vulture_" + item.typ.replace(" ", "_")
        counts[col] = counts.get(col, 0) + 1
    counts["vulture_items"] = sum(counts.values())
    return counts


def measure(org, repo, year):
    path = repo_dir(year, repo)
    files, _ = _cm.python_files(path)
    sources = {f: (path / f).read_text(encoding="utf-8", errors="replace") for f in files}
    return {"cohort_year": year, "org": org, "repo": repo, "py_files": len(sources),
            **scan(sources)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", help="repo name or org/repo")
    args = ap.parse_args()
    items = read_selection()
    if args.only:
        items = select(items, args.only)
    res = pd.read_csv(RESULTS / "results.csv")
    py = set(res[res.py_sloc >= 500].repo)
    rows = []
    for org, repo, year in items:
        if repo not in py:
            continue
        rows.append(measure(org, repo, year))
        print(f"vulture {year}/{repo}: {rows[-1]['vulture_items']} items", flush=True)
    df = pd.DataFrame(rows)
    count_cols = [c for c in df.columns if c.startswith("vulture_")]
    df[count_cols] = df[count_cols].fillna(0).astype(int)
    df.to_csv(RESULTS / "vulture.csv", index=False)
    print(f"wrote results/vulture.csv ({len(df)} repos)")


if __name__ == "__main__":
    main()
