"""Stylometric and static features of a code unit (no language model needed).

Feature-based detectors are the interpretable baseline in the literature: Idialu et al.
(MSR 2024) report F1 = 0.91 for stylometry on GPT-4 vs human CodeChef solutions, and
Suh et al. (2024) report ~76% accuracy for static metrics + gradient boosting within a
dataset. Both drop sharply on unseen datasets, so this detector must be trained on
in-domain data (see benchmark.py) and is never used on its own.

Features that a student can change with a formatter (trailing whitespace, blank-line
ratio, quote style) are marked GAMEABLE; `features(..., robust=True)` drops them, as in
Idialu et al.'s second model.
"""
import ast
import io
import keyword
import math
import re
import tokenize
from collections import Counter

GAMEABLE = {"blank_ratio", "trailing_ws_ratio", "tab_indent_ratio", "double_quote_ratio",
            "line_len_std"}
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
COMMENT_LINE = re.compile(r"^\s*(#|//|/\*|\*|<!--)")
STEP_COMMENT = re.compile(r"^\s*(#|//)\s*(step\s*\d+|\d+\.)\s", re.I)
SENTENCE_COMMENT = re.compile(r"^\s*(#|//)\s*[A-Z][^.!?]{8,}[.!?]\s*$")
NON_ASCII = re.compile(r"[^\x00-\x7f]")


def _ratio(a, b):
    return a / b if b else 0.0


def _entropy(counter):
    n = sum(counter.values())
    return -sum(c / n * math.log2(c / n) for c in counter.values()) if n else 0.0


def generic_features(text):
    lines = text.splitlines() or [""]
    n = len(lines)
    nonblank = [l for l in lines if l.strip()]
    comments = [l for l in lines if COMMENT_LINE.match(l)]
    lens = [len(l) for l in nonblank] or [0]
    mean_len = sum(lens) / len(lens)
    idents = [t for t in IDENT.findall(text) if not keyword.iskeyword(t)]
    id_counts = Counter(idents)
    snake = sum(1 for t in id_counts if "_" in t.strip("_") and t.lower() == t)
    camel = sum(1 for t in id_counts if re.search(r"[a-z][A-Z]", t))
    indents = [len(l) - len(l.lstrip()) for l in nonblank]
    quotes = Counter(c for c in text if c in "'\"")
    return {
        "loc": n,
        "blank_ratio": _ratio(n - len(nonblank), n),
        "comment_ratio": _ratio(len(comments), len(nonblank)),
        "comment_len_mean": _ratio(sum(len(c.strip()) for c in comments), len(comments)),
        "sentence_comment_ratio": _ratio(sum(1 for c in comments if SENTENCE_COMMENT.match(c)), len(comments)),
        "step_comment_ratio": _ratio(sum(1 for c in comments if STEP_COMMENT.match(c)), len(comments)),
        "line_len_mean": mean_len,
        "line_len_std": math.sqrt(sum((l - mean_len) ** 2 for l in lens) / len(lens)),
        "line_len_max": max(lens),
        "trailing_ws_ratio": _ratio(sum(1 for l in lines if l != l.rstrip()), n),
        "tab_indent_ratio": _ratio(sum(1 for l in nonblank if l.startswith("\t")), len(nonblank)),
        "indent_max": max(indents) if indents else 0,
        "ident_len_mean": _ratio(sum(map(len, idents)), len(idents)),
        "ident_unique_ratio": _ratio(len(id_counts), len(idents)),
        "ident_entropy": _entropy(id_counts),
        "single_char_ident_ratio": _ratio(sum(1 for t in idents if len(t) == 1), len(idents)),
        "snake_share": _ratio(snake, snake + camel),
        "double_quote_ratio": _ratio(quotes['"'], sum(quotes.values())),
        "non_ascii_ratio": _ratio(len(NON_ASCII.findall(text)), len(text)),
        "todo_count": len(re.findall(r"\b(TODO|FIXME|XXX|HACK)\b", text)),
        "print_debug_count": len(re.findall(r"\b(print\(|console\.log\()", text)),
    }


def python_features(text):
    out = {"py_parse_ok": 0.0, "py_docstring_ratio": 0.0, "py_type_hint_ratio": 0.0,
           "py_fstring_ratio": 0.0, "py_try_ratio": 0.0, "py_max_depth": 0.0,
           "py_return_annot_ratio": 0.0, "py_guard_clause_ratio": 0.0}
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return out
    out["py_parse_ok"] = 1.0
    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if funcs:
        out["py_docstring_ratio"] = _ratio(sum(1 for f in funcs if ast.get_docstring(f)), len(funcs))
        args = [a for f in funcs for a in f.args.args if a.arg not in ("self", "cls")]
        out["py_type_hint_ratio"] = _ratio(sum(1 for a in args if a.annotation is not None), len(args))
        out["py_return_annot_ratio"] = _ratio(sum(1 for f in funcs if f.returns is not None), len(funcs))
        first_if = sum(1 for f in funcs if f.body and isinstance(f.body[0], ast.If)
                       and f.body[0].body and isinstance(f.body[0].body[-1], (ast.Return, ast.Raise)))
        out["py_guard_clause_ratio"] = _ratio(first_if, len(funcs))
    strings = [n for n in ast.walk(tree) if isinstance(n, (ast.Constant, ast.JoinedStr))
               and (isinstance(n, ast.JoinedStr) or isinstance(getattr(n, "value", None), str))]
    out["py_fstring_ratio"] = _ratio(sum(1 for s in strings if isinstance(s, ast.JoinedStr)), len(strings))
    stmts = [n for n in ast.walk(tree) if isinstance(n, ast.stmt)]
    out["py_try_ratio"] = _ratio(sum(1 for s in stmts if isinstance(s, ast.Try)), len(stmts))

    def depth(node, d=0):
        kids = [c for c in ast.iter_child_nodes(node)
                if isinstance(c, (ast.If, ast.For, ast.While, ast.With, ast.Try, ast.AsyncFor, ast.AsyncWith))]
        return max([depth(c, d + 1) for c in kids] + [d])
    out["py_max_depth"] = float(depth(tree))
    return out


def features(text, language="", robust=False):
    f = generic_features(text)
    if language == "python":
        f.update(python_features(text))
    if robust:
        f = {k: v for k, v in f.items() if k not in GAMEABLE}
    return f


def strip_comments(text, language):
    """Remove comments (used to test whether a detector only keys on comments)."""
    if language == "python":
        try:
            toks = [t for t in tokenize.generate_tokens(io.StringIO(text).readline)
                    if t.type != tokenize.COMMENT]
            return tokenize.untokenize(toks)
        except (tokenize.TokenError, IndentationError, SyntaxError):
            pass
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(re.sub(r"(^|\s)//.*$", "", l) for l in text.splitlines())
