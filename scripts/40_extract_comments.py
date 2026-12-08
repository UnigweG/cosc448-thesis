"""Round 3, Part D steps 14-15: comment-only texts for GPTZero / ZeroGPT, plus the tracking CSV.

For each of the 3,901 Python files already scored by DroidDetect (data/detect/detect.sqlite) the committed blob is
read and every comment and docstring is pulled out, in file order:
  - every `#` comment (full-line and trailing), with the leading `#` characters and one space removed
  - every docstring and every other bare string statement (string literal on its own line), quotes removed,
    common indentation removed (inspect.cleandoc)
Dropped as not prose: shebang lines (#!), encoding lines (# -*- coding ... / # coding:), `# type:` / `# noqa` /
`# pylint:` / `# fmt:` pragmas, and comments that are only punctuation (e.g. `# ------`).
Licence headers are dropped too: any run of consecutive `#` lines, or any docstring, containing licence wording
(copyright, "licensed under", SPDX, "WITHOUT WARRANTIES", "permission is hereby granted").
Commented-out code is dropped line by line (is_code below): a line that parses as a Python statement, other than a
bare word or a `Name: text` annotation, is code, not prose. Blank lines are dropped.
Names in comments are kept (agreed).

Selection (step 15):
  - texts shorter than MIN_CHARS are dropped (GPTZero's minimum input; too short to judge)
  - texts longer than MAX_CHARS are cut at the last line break before MAX_CHARS (GPTZero free per-scan limit)
  - duplicates (same comment text, e.g. a licence header copied into many files) keep one file only
  - per year, rank by comment characters (before truncation), at most PER_REPO files from one repo
    (except 2022 and 2026, which have one repo), take the top PER_YEAR
  - score_order interleaves the years round-robin (rank 1 of every year, then rank 2, ...), so stopping at any
    point leaves the years balanced.

Outputs (results/feedback3/partD/):
  comments_all_files.csv   every file: comment chars/words/lines, eligible yes/no and why not
  texts/<text_id>.txt      the comment text of each selected file, exactly what to paste
  tracking.csv             one row per selected text, empty score columns to fill from Chrome

    .venv/bin/python scripts/40_extract_comments.py
"""
import ast
import importlib.util
import inspect
import io
import re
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
Blobs = _sd.Blobs

OUT = RESULTS / "feedback3" / "partD"
DB = ROOT / "data" / "detect" / "detect.sqlite"

MIN_CHARS = 250    # GPTZero rejects shorter inputs
MAX_CHARS = 5000   # GPTZero free per-scan cap (ZeroGPT free allows 15,000, so 5,000 fits both)
PER_YEAR = 20
PER_REPO = 5
SINGLE_REPO_YEARS = {2022, 2026}

PRAGMA = re.compile(r"^(!|-\*-|\s*(coding[:=]|type:|noqa|pylint:|fmt:|pragma|isort:|mypy:))", re.I)
ONLY_PUNCT = re.compile(r"^[\W_]*$")
LICENCE = re.compile(r"copyright|licensed under|SPDX-License|WITHOUT WARRANTIES|permission is hereby granted", re.I)


def _hash_comments(text):
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            body = tok.string.lstrip("#")
            if PRAGMA.match(body) or PRAGMA.match(tok.string[1:]):
                continue
            body = body[1:] if body.startswith(" ") else body
            body = body.rstrip()
            if ONLY_PUNCT.match(body):
                continue
            out.append((tok.start[0], body))
    return out


def _string_statements(text):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(text)
    out = []
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(node, field, None)
            if not isinstance(body, list):
                continue
            for stmt in body:
                if (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
                        and isinstance(stmt.value.value, str)):
                    s = inspect.cleandoc(stmt.value.value).strip()
                    if s and not ONLY_PUNCT.match(s):
                        out.append((stmt.lineno, s))
    return out


def extract(text):
    """(comment text, method). Hash comments via tokenize; strings via ast; fall back to '#'-prefix lines."""
    try:
        parts = _hash_comments(text)
        method = "tokenize"
    except (tokenize.TokenError, IndentationError, SyntaxError):
        parts = [(i + 1, l.strip().lstrip("#").strip()) for i, l in enumerate(text.splitlines())
                 if l.strip().startswith("#") and not PRAGMA.match(l.strip()[1:])]
        method = "prefix_fallback"
    try:
        strings = _string_statements(text)
    except (SyntaxError, ValueError):
        strings = []
        method += "+no_docstrings"
    # licence headers are boilerplate, not the students' own words: drop any run of consecutive `#` comment lines,
    # or any docstring, that contains licence wording
    runs, kept = [], []
    for ln, body in sorted(parts):
        if runs and ln == runs[-1][-1][0] + 1:
            runs[-1].append((ln, body))
        else:
            runs.append([(ln, body)])
    for run in runs:
        if not LICENCE.search(" ".join(b for _, b in run)):
            kept += run
    kept += [s for s in strings if not LICENCE.search(s[1])]
    kept.sort(key=lambda p: p[0])
    lines = "\n".join(p[1] for p in kept).splitlines()
    prose = [l.strip().lstrip("#").strip() if l.strip().startswith("#") else l for l in lines if not is_code(l)]
    return "\n".join(prose), method, len(lines) - len(prose)


SIMPLE = (ast.Name, ast.Constant)
CODE_CHARS = re.compile(r"[()\[\]{}=]")
CODE_START = re.compile(r"(import|from|return|raise|assert|del|pass|break|continue|global|yield)\b")


def is_code(line):
    """True if the line is commented-out Python code rather than prose.
    A line counts as code if it has a bracket or `=` (or starts with import/return/...) and
    parses as a statement other than a bare word / literal or an annotation with no value
    (`Note: text` parses as an annotation, so that one is kept). Block openers (`if x:`, `def f(a):`) are tried with
    ` pass` appended. Empty lines are dropped too."""
    s = line.strip()
    if not s:
        return True
    if s.startswith("#"):  # a comment inside commented-out code: prose
        return False
    if not (CODE_CHARS.search(s) or CODE_START.match(s)):  # "Search in skills", "X-axis" parse but are prose
        return False
    for cand in (s, s + " pass") if s.endswith(":") else (s,):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                body = ast.parse(cand).body
        except (SyntaxError, ValueError):
            continue
        if len(body) == 1 and isinstance(body[0], ast.Expr) and isinstance(body[0].value, SIMPLE):
            return False
        if len(body) == 1 and isinstance(body[0], ast.AnnAssign) and body[0].value is None:
            return False
        return True
    return False


def truncate(s, limit):
    if len(s) <= limit:
        return s, False
    cut = s.rfind("\n", 0, limit)
    return (s[:cut] if cut > 0 else s[:limit]).rstrip(), True


def main():
    (OUT / "texts").mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        fl = pd.read_sql("SELECT year, repo, path, content_hash, sloc, droid_p_ai FROM files "
                         "WHERE language = 'python' AND droid_p_ai IS NOT NULL", con)
    print("files per year:", fl.groupby("year").size().to_dict(), "total", len(fl))

    recs, texts = [], {}
    for (year, repo), g in fl.groupby(["year", "repo"]):
        b = Blobs(DATA / str(year) / repo)
        for r in g.itertuples():
            c, method, code_dropped = extract(b.read(r.content_hash))
            key = (year, repo, r.path)
            texts[key] = c
            recs.append({"year": year, "repo": repo, "path": r.path, "comment_chars": len(c),
                         "comment_words": len(c.split()), "comment_lines": c.count("\n") + 1 if c else 0,
                         "code_lines_dropped": code_dropped, "extract_method": method})
        b.close()
    d = fl.merge(pd.DataFrame(recs), on=["year", "repo", "path"], validate="1:1")

    # eligibility
    d["norm"] = [re.sub(r"\s+", " ", texts[(y, r, p)]).strip().lower() for y, r, p in zip(d.year, d.repo, d.path)]
    d["reason"] = ""
    d.loc[d.comment_chars < MIN_CHARS, "reason"] = f"under_{MIN_CHARS}_chars"
    d = d.sort_values(["year", "comment_chars", "repo", "path"], ascending=[True, False, True, True])
    dup = d.duplicated("norm", keep="first") & (d.reason == "")
    d.loc[dup, "reason"] = "duplicate_text"
    d["eligible"] = d.reason == ""

    # selection: per year, top by comment chars, repo cap
    sel = []
    for year, g in d[d.eligible].groupby("year"):
        taken, per_repo = [], {}
        for r in g.itertuples():
            if year not in SINGLE_REPO_YEARS and per_repo.get(r.repo, 0) >= PER_REPO:
                continue
            per_repo[r.repo] = per_repo.get(r.repo, 0) + 1
            taken.append(r.Index)
            if len(taken) == PER_YEAR:
                break
        sel += [(i, year, k + 1) for k, i in enumerate(taken)]
    d["selected"] = False
    d.loc[[i for i, _, _ in sel], "selected"] = True
    d.loc[d.eligible & ~d.selected, "reason"] = "not_in_top_or_repo_cap"
    d.drop(columns="norm").drop(columns="eligible").rename(columns={"reason": "not_selected_reason"}) \
        .sort_values(["year", "repo", "path"]).to_csv(OUT / "comments_all_files.csv", index=False)

    rows = []
    for i, year, rank in sel:
        r = d.loc[i]
        full = texts[(r.year, r.repo, r.path)]
        t, cut = truncate(full, MAX_CHARS)
        tid = f"y{year}_r{rank:02d}"
        (OUT / "texts" / f"{tid}.txt").write_text(t + "\n", encoding="utf-8")
        rows.append({"text_id": tid, "year": year, "year_rank": rank, "repo": r.repo, "path": r.path,
                     "sloc": r.sloc, "droid_p_ai": r.droid_p_ai, "comment_chars_full": len(full),
                     "code_lines_dropped": r.code_lines_dropped,
                     "chars": len(t), "words": len(t.split()), "truncated": cut,
                     "text_file": f"results/feedback3/partD/texts/{tid}.txt",
                     "gptzero_ai_pct": "", "gptzero_label": "", "gptzero_date": "",
                     "zerogpt_ai_pct": "", "zerogpt_date": "", "scored_by": "", "notes": ""})
    t = pd.DataFrame(rows).sort_values(["year_rank", "year"]).reset_index(drop=True)
    t.insert(0, "score_order", range(1, len(t) + 1))
    t.to_csv(OUT / "tracking.csv", index=False)

    s = d.groupby("year").agg(files=("path", "size"), with_any_comment=("comment_chars", lambda x: int((x > 0).sum())),
                              over_min=("comment_chars", lambda x: int((x >= MIN_CHARS).sum())),
                              eligible=("eligible", "sum"), selected=("selected", "sum"))
    s.loc["all"] = s.sum()
    s.to_csv(OUT / "selection_summary.csv")
    print(s)
    print(t.groupby("year").agg(n=("text_id", "size"), repos=("repo", "nunique"), chars=("chars", "sum"),
                                words=("words", "sum"), truncated=("truncated", "sum")))
    print("total texts", len(t), "chars", t.chars.sum(), "words", t.words.sum())


if __name__ == "__main__":
    main()
