"""Round 3, Part B step 5: structure counts for every scored Python file (no SLOC band).

For each of the 3,901 Python files already scored by DroidDetect (data/detect/detect.sqlite), the committed blob is
read from the cloned repo and parsed with Python's ast:
  classes            every ClassDef (nested ones included)
  methods            def / async def whose direct parent is a class
  functions          every other def / async def (module level, nested in functions)
  defs_total         functions + methods
  sloc               non-blank lines (same rule as scripts/20_file_detect.py; checked against the stored value)
  comment_lines      lines whose first non-blank token is a # comment (tokenize)
  inline_comments    # comments that follow code on the same line
  docstring_lines    lines covered by module / class / function docstrings (first-statement string)
  code_lines         sloc minus comment-only lines minus docstring lines (lines of executable code, approx.)
Files that do not parse are kept: comment lines still come from tokenize (or a '#'-prefix fallback) and the ast
counts are left empty; parse_ok and parse_error say why. No scoring is done here.

    .venv/bin/python scripts/38_structure_counts.py
"""
import ast
import importlib.util
import io
import sqlite3
import sys
import tokenize
import warnings
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, RESULTS, ROOT  # noqa: E402

_spec = importlib.util.spec_from_file_location("score_drivers", Path(__file__).resolve().parent / "30_score_drivers.py")
_sd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sd)
Blobs = _sd.Blobs  # git cat-file --batch reader, same as round 1

OUT = RESULTS / "feedback3" / "partB"
DB = ROOT / "data" / "detect" / "detect.sqlite"
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)


def comment_counts(text):
    """(full-line comment lines, trailing comments, how) from tokenize, or a '#'-prefix fallback."""
    full, trail = 0, 0
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                if tok.line[:tok.start[1]].strip():
                    trail += 1
                else:
                    full += 1
        return full, trail, "tokenize"
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return sum(1 for l in text.splitlines() if l.lstrip().startswith("#")), None, "prefix_fallback"


def structure(text):
    lines = text.splitlines()
    f = {"sloc_check": sum(1 for l in lines if l.strip())}
    f["comment_lines"], f["inline_comments"], f["comment_method"] = comment_counts(text)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # SyntaxWarning for invalid escapes in student code
            tree = ast.parse(text)
    except (SyntaxError, ValueError) as e:
        f.update(parse_ok=0, parse_error=f"{type(e).__name__}: {e}"[:200])
        return f
    classes = functions = methods = 0
    doc_lines = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            classes += 1
            methods += sum(isinstance(c, DEFS) for c in node.body)
        if isinstance(node, (ast.Module, ast.ClassDef, *DEFS)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                doc_lines.update(i for i in range(first.lineno, first.end_lineno + 1) if lines[i - 1].strip())
    defs_total = sum(isinstance(n, DEFS) for n in ast.walk(tree))
    functions = defs_total - methods
    f.update(parse_ok=1, parse_error="", classes=classes, functions=functions, methods=methods, defs_total=defs_total,
             docstring_lines=len(doc_lines))
    return f


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        fl = pd.read_sql("SELECT year, repo, path, content_hash, sloc, lines, is_test, droid_p_ai, droid_logit_ai, "
                         "droid_logit_human FROM files WHERE language = 'python' AND droid_p_ai IS NOT NULL", con)
    print("files per year:", fl.groupby("year").size().to_dict(), "total", len(fl))
    recs = []
    for (year, repo), g in fl.groupby(["year", "repo"]):
        b = Blobs(DATA / str(year) / repo)
        for r in g.itertuples():
            recs.append({"year": year, "repo": repo, "path": r.path, "content_hash": r.content_hash,
                         **structure(b.read(r.content_hash))})
        b.close()
    d = fl.merge(pd.DataFrame(recs), on=["year", "repo", "path", "content_hash"], validate="1:1")
    bad = (d.sloc != d.sloc_check).sum()
    print("SLOC mismatches vs stored value:", bad)
    d = d.drop(columns="sloc_check")
    d["code_lines"] = d.sloc - d.comment_lines - d.docstring_lines.fillna(0)
    for c in ["classes", "functions", "methods", "defs_total", "comment_lines", "docstring_lines"]:
        d[f"{c}_per100sloc"] = 100 * d[c] / d.sloc
    for c in ["classes", "functions", "methods", "defs_total", "docstring_lines", "inline_comments"]:
        d[c] = d[c].astype("Int64")
    d.to_csv(OUT / "structure_counts.csv", index=False)

    fails = d[d.parse_ok == 0][["year", "repo", "path", "sloc", "droid_p_ai", "comment_method", "parse_error"]]
    fails.to_csv(OUT / "parse_failures.csv", index=False)
    s = d.groupby("year").agg(files=("path", "size"), repos=("repo", "nunique"), parse_failures=("parse_ok", lambda x: int((x == 0).sum())))
    s.loc["all"] = [len(d), len(d.groupby(["year", "repo"])), int((d.parse_ok == 0).sum())]
    s.to_csv(OUT / "parse_summary.csv")
    print(s)
    print(fails.to_string())


if __name__ == "__main__":
    main()
