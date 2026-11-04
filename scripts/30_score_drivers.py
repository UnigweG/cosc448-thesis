"""What drives the two detectors' scores? Interpretable text features of the Python files against each score.

Two parts.
 1. Binoculars decomposition (exact): bino_score = perf_logppl / xppl, so
        log(bino_score) = log(perf_logppl) - log(xppl).
    The share of the variance of log(score) that comes from the numerator and from the denominator is reported
    (Cov(log score, part) / Var(log score)); the two shares sum to 1.
 2. Text features computed from the file content at the scanned commit (Python 30-300 SLOC): size, line length,
    comment and docstring share, type hints, function density, identifier length, imports, strings. Each feature is
    reported with its Spearman correlation to every score, and a standardised linear model per score (features +
    language-free, since all files are Python) gives the share of variance explained. Correlations are
    associations in this student code, not causes.

    python3 scripts/30_score_drivers.py
"""
import ast
import io
import os
import re
import subprocess
import sys
import tokenize
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, RESULTS  # noqa: E402

OUT = RESULTS / "feedback"
CLT_GIT = "/Library/Developer/CommandLineTools/usr/bin/git"
GIT = os.environ.get("GIT", CLT_GIT if Path(CLT_GIT).exists() else "git")
SCORES = ["droid_p_ai", "droid_logit_ai", "bino_score", "perf_logppl", "obs_logppl", "xppl"]


class Blobs:
    def __init__(self, repo_dir):
        self.p = subprocess.Popen([GIT, "-C", str(repo_dir), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def read(self, h):
        self.p.stdin.write(h.encode() + b"\n")
        self.p.stdin.flush()
        header = self.p.stdout.readline().split()
        data = self.p.stdout.read(int(header[2]))
        self.p.stdout.read(1)
        return data.decode("utf-8", "replace")

    def close(self):
        self.p.stdin.close()
        self.p.wait()


def features(text):
    lines = text.splitlines()
    nonblank = [l for l in lines if l.strip()]
    n = max(len(nonblank), 1)
    lens = [len(l) for l in nonblank] or [0]
    indent = [len(l) - len(l.lstrip()) for l in nonblank] or [0]
    comment_lines = 0
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT and not tok.line[:tok.start[1]].strip():
                comment_lines += 1
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    f = {"sloc_total": len(nonblank), "mean_line_len": float(np.mean(lens)), "max_line_len": max(lens),
         "mean_indent": float(np.mean(indent)), "blank_line_share": 1 - len(nonblank) / max(len(lines), 1),
         "comment_line_share": comment_lines / n, "import_line_share": sum(bool(re.match(r"\s*(import|from)\s", l)) for l in nonblank) / n,
         "todo_count": len(re.findall(r"TODO|FIXME|XXX", text))}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return f
    docchars, funcs, annotated, names, strs, tries, classes, fstr = 0, 0, 0, [], 0, 0, 0, 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) and isinstance(first.value.value, str):
                docchars += len(first.value.value)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs += 1
            names.append(node.name)
            if node.returns is not None or any(a.annotation is not None for a in node.args.args):
                annotated += 1
        elif isinstance(node, ast.ClassDef):
            classes += 1
            names.append(node.name)
        elif isinstance(node, ast.Name):
            names.append(node.id)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            strs += 1
        elif isinstance(node, ast.Try):
            tries += 1
        elif isinstance(node, ast.JoinedStr):
            fstr += 1
    f.update(docstring_char_share=docchars / max(len(text), 1), functions_per_100_sloc=100 * funcs / n,
             classes_per_100_sloc=100 * classes / n, annotated_function_share=annotated / funcs if funcs else np.nan,
             mean_identifier_len=float(np.mean([len(x) for x in names])) if names else np.nan,
             string_literals_per_100_sloc=100 * strs / n, try_blocks_per_100_sloc=100 * tries / n, fstrings_per_100_sloc=100 * fstr / n)
    return f


def main():
    fl = pd.read_csv(RESULTS / "detect" / "file_level.csv", low_memory=False)
    fl = fl[(fl.language == "python") & fl.sloc.between(30, 300)].copy()

    # ---- 1. Binoculars decomposition --------------------------------------------------------------------------------
    rows = []
    # The file value is a token-weighted mean of per-chunk ratios, so the identity below is exact only for files with a
    # single Binoculars chunk (<= 512 tokens). Those files are used here.
    one = fl[fl.bino_chunks == 1]
    for scope, g in [("single-chunk band files", one)] + [(str(y), one[one.year == y]) for y in sorted(one.year.unique())]:
        ls = np.log(g.bino_score)
        lp, lx = np.log(g.perf_logppl), np.log(g.xppl)
        v = ls.var()
        rows.append({"scope": scope, "files": len(g), "var_log_score": v,
                     "share_from_numerator_perf_logppl": ls.cov(lp) / v, "share_from_minus_denominator_xppl": ls.cov(-lx) / v,
                     "spearman_score_vs_perf_logppl": st.spearmanr(g.bino_score, g.perf_logppl)[0],
                     "spearman_score_vs_xppl": st.spearmanr(g.bino_score, g.xppl)[0],
                     "spearman_perf_vs_xppl": st.spearmanr(g.perf_logppl, g.xppl)[0],
                     "check_log_identity_max_abs_err": float((ls - (lp - lx)).abs().max())})
    pd.DataFrame(rows).to_csv(OUT / "drivers_binoculars_decomposition.csv", index=False)

    # ---- 2. text features ----------------------------------------------------------------------------------------------
    recs = []
    for (year, repo), g in fl.groupby(["year", "repo"]):
        b = Blobs(DATA / str(year) / repo)
        for r in g.itertuples():
            recs.append({"year": year, "repo": repo, "path": r.path, **features(b.read(r.content_hash))})
        b.close()
    feat = pd.DataFrame(recs)
    d = fl.merge(feat, on=["year", "repo", "path"])
    d.to_csv(OUT / "drivers_python_band_features.csv", index=False)
    fcols = [c for c in feat.columns if c not in ("year", "repo", "path")]

    rows = []
    for c in fcols:
        row = {"feature": c, "files": int(d[c].notna().sum()), "mean": d[c].mean(), "median": d[c].median(), "std": d[c].std()}
        for s in SCORES:
            x = d[[c, s]].dropna()
            row[f"spearman_{s}"] = st.spearmanr(x[c], x[s])[0] if x[c].nunique() > 1 else np.nan
        rows.append(row)
    cor = pd.DataFrame(rows)
    cor.to_csv(OUT / "drivers_feature_correlations.csv", index=False)

    # standardised linear model per score; year dummies are NOT included so the features alone are compared
    rows = []
    X = d[fcols].copy()
    X = X.fillna(X.median())
    Z = (X - X.mean()) / X.std(ddof=0).replace(0, 1)
    for s in SCORES:
        y = d[s]
        yz = (y - y.mean()) / y.std(ddof=0)
        A = np.column_stack([np.ones(len(Z)), Z.values])
        beta, *_ = np.linalg.lstsq(A, yz.values, rcond=None)
        pred = A @ beta
        r2 = 1 - ((yz.values - pred) ** 2).sum() / ((yz.values - yz.mean()) ** 2).sum()
        for c, b in zip(fcols, beta[1:]):
            rows.append({"score": s, "feature": c, "standardised_coefficient": b, "model_r2": r2, "files": len(d)})
    pd.DataFrame(rows).to_csv(OUT / "drivers_linear_models.csv", index=False)

    # leave-year-out check of the linear model for the two headline scores (does it generalise across cohorts?)
    rows = []
    for s in ("droid_p_ai", "bino_score"):
        for y in sorted(d.year.unique()):
            tr, te = d.year != y, d.year == y
            if te.sum() < 20:
                continue
            A = np.column_stack([np.ones(len(Z)), Z.values])
            beta, *_ = np.linalg.lstsq(A[tr.values], d.loc[tr, s].values, rcond=None)
            p = A[te.values] @ beta
            rows.append({"score": s, "held_out_year": y, "files": int(te.sum()), "spearman_pred_vs_actual": st.spearmanr(p, d.loc[te, s])[0]})
    pd.DataFrame(rows).to_csv(OUT / "drivers_leave_year_out.csv", index=False)
    pd.set_option("display.width", 220)
    print(pd.read_csv(OUT / "drivers_binoculars_decomposition.csv").round(3).to_string())
    print(cor[["feature", "spearman_droid_p_ai", "spearman_bino_score", "spearman_perf_logppl", "spearman_xppl"]].round(2).to_string())
    m = pd.read_csv(OUT / "drivers_linear_models.csv").groupby("score").model_r2.first()
    print(m.round(3))
    print(pd.read_csv(OUT / "drivers_leave_year_out.csv").round(3))


if __name__ == "__main__":
    main()
