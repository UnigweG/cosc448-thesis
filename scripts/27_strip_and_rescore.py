"""Second dataset for the two-line plots: the same Python files with every comment and docstring removed, rescored.

Feedback item: "1 data set with code and comments and 1 data set with just strict code and no comments".
The first dataset is results/detect/file_level.csv (code + comments, as committed). This script builds the second.

  - scope: Python files with 30-300 non-blank lines in the ORIGINAL file (the analysis set of 24_descriptive.py),
    taken from the same commit blobs the first run scored
  - stripping: `#` comments (tokenize) and docstrings (ast; a string expression that is the first statement of a
    module, class or function). Lines that become empty because of the removal are dropped. Code lines are untouched
  - both detectors (Binoculars on the Qwen pair, DroidDetect) use the unchanged scoring code of 20_file_detect.py
  - output: data/detect/detect_nocomments.sqlite (resumable; git-ignored) and results/feedback/file_level_nocomments.csv

    python3 scripts/27_strip_and_rescore.py --strip-only    # build and summarise the stripped texts, no scoring
    python3 scripts/27_strip_and_rescore.py --limit 20      # smoke test
    python3 scripts/27_strip_and_rescore.py                 # score everything left (resumable)
    python3 scripts/27_strip_and_rescore.py --export        # write the CSV from the store
"""
import argparse
import ast
import importlib.util
import io
import os
import sys
import time
import tokenize
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from common import DATA, RESULTS  # noqa: E402

spec = importlib.util.spec_from_file_location("file_detect", ROOT / "scripts" / "20_file_detect.py")
fd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fd)

DB = ROOT / "data" / "detect" / "detect_nocomments.sqlite"
OUT = RESULTS / "feedback"
LO, HI = 30, 300


def strip_python(text):
    """(stripped text, ok). Removes # comments and docstrings. ok is False when the file would not tokenize."""
    drop_lines = set()
    try:
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) \
                        and isinstance(first.value.value, str):
                    drop_lines.update(range(first.lineno, first.end_lineno + 1))
    except SyntaxError:
        pass  # still strip # comments below
    lines = text.splitlines(keepends=True)
    comments = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                comments[tok.start[0]] = tok.start[1]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return text, False
    out = []
    for i, line in enumerate(lines, 1):
        if i in drop_lines:
            continue
        if i in comments:
            code = line[:comments[i]].rstrip()
            if not code.strip():
                continue
            line = code + "\n"
        out.append(line)
    return "".join(out), True


def targets():
    f = pd.read_csv(RESULTS / "detect" / "file_level.csv", low_memory=False)
    f = f[(f.language == "python") & f.sloc.between(LO, HI)]
    return f


def build_rows(limit=None):
    f = targets()
    rows = []
    for (year, repo), g in f.groupby(["year", "repo"]):
        reader = fd.BlobReader(DATA / str(year) / repo)
        for r in g.itertuples():
            text = reader.read(r.content_hash)
            stripped, ok = strip_python(text)
            rows.append({"meta": r, "text": stripped, "ok": ok, "orig_text_len": len(text)})
            if limit and len(rows) >= limit:
                reader.close()
                return rows
        reader.close()
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strip-only", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--db", default=str(DB))
    a = ap.parse_args()
    db = fd.open_db(Path(a.db))

    if a.export:
        df = pd.read_sql("SELECT * FROM files", db)
        OUT.mkdir(parents=True, exist_ok=True)
        orig = pd.read_csv(RESULTS / "detect" / "file_level.csv", low_memory=False)
        cols = ["year", "repo", "path", "content_hash", "sloc", "lines", "bytes", "qwen_tokens", "is_test"]
        o = orig[cols].rename(columns={c: f"orig_{c}" for c in cols if c not in ("year", "repo", "path", "content_hash")})
        df.merge(o, on=["year", "repo", "path", "content_hash"], how="left").to_csv(OUT / "file_level_nocomments.csv", index=False)
        print("exported", len(df), "files")
        return

    rows = build_rows(a.limit)
    bad = [r for r in rows if not r["ok"]]
    print(f"{len(rows)} files, {len(bad)} would not tokenize (kept unstripped for the comment lines only)")
    if a.strip_only:
        removed = [(r["orig_text_len"] - len(r["text"])) / max(r["orig_text_len"], 1) for r in rows]
        print("median share of characters removed:", sorted(removed)[len(removed) // 2])
        return

    scorer = fd.Scorer()
    done = {tuple(x) for x in db.execute("SELECT year, repo, path, content_hash FROM files")}
    t0, n = time.time(), 0
    for r in rows:
        m = r["meta"]
        key = (m.year, m.repo, m.path, m.content_hash)
        if key in done:
            continue
        text = r["text"]
        if not r["ok"]:
            fd.record_failure(db, key, "strip", "file did not tokenize; skipped")
            continue
        lines = text.splitlines()
        ntok = len(scorer.qtok(text, add_special_tokens=False)["input_ids"])
        if ntok < fd.MIN_TOKENS:
            fd.record_failure(db, key, "strip", f"fewer than {fd.MIN_TOKENS} tokens after stripping")
            continue
        meta = {"year": m.year, "repo": m.repo, "path": m.path, "content_hash": m.content_hash, "sha": m.sha,
                "language": m.language, "ext": m.ext, "bytes": len(text.encode()), "lines": len(lines),
                "sloc": sum(1 for l in lines if l.strip()), "is_test": bool(m.is_test),
                "detector_language_supported": m.detector_language_supported, "qwen_tokens": ntok}
        try:
            score_file(scorer, db, meta, text)
        except Exception as e:
            fd.record_failure(db, key, "score", f"{type(e).__name__}: {e}")
            scorer.empty_cache()
            continue
        n += 1
        if n % 25 == 0:
            print(f"{n} scored, {(time.time() - t0) / 60:.1f} min elapsed, last {m.year}/{m.repo}", flush=True)
    print("finished", n, "files")


def score_file(scorer, db, meta, text):
    return fd.score_file(scorer, db, meta, text)


if __name__ == "__main__":
    main()
