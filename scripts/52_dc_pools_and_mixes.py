"""Round 3, Part C steps 9-11: build the AI / human pools from the DroidDetect scores and write every mixed text.

Run after the candidates are scored (51_dc_score.py --kind candidate). Nothing is scored here; the new texts go into
the `texts` table of data/droidcollection/partC.sqlite and are scored by 51_dc_score.py.

Pools (chosen by DroidDetect's score, NOT the dataset label; the label is recorded):
  AI pool     candidate P(AI) >= THRESHOLD (0.773, round-1 matched cut at 50%)
  human pool  candidate P(AI) <= HUMAN_CUT (0.05)
AI base files: AI pool files with >= 2 top-level def/class (so splicing has boundaries), N_BASE = 200 sampled with a
fixed seed, spread as evenly as possible across DroidCollection sources (task domain) so step 12 has every source.

Code mixing (step 10). Human share h = human SLOC / (AI SLOC + human SLOC) of the mixed file (SLOC = non-blank lines,
comments included; the blank separator lines are not counted). For an AI file of A SLOC the human target is
H = h / (1 - h) * A. Human code comes as whole top-level units (a def or class with its decorators, 3-80 SLOC) from the
human pool, in a per-base shuffled order; units are added while they fit under H (stop within max(1, 3%) of H), and
each level keeps the units of the level below (nested). The actual share is recorded. Same units for both placements:
  append  AI file, then the human units at the end
  splice  human units inserted after the AI file's top-level def/class blocks, round-robin over those boundaries
Levels 0, 10, 25, 50, 75%. Level 0 is the unchanged base file.

Comment mixing (step 11), code fixed:
  strip        every comment and docstring removed (comment_variants.make_variant "no_comments")
  swap         every AI comment / docstring replaced in place by a human one (full-line, trailing and docstrings)
  add_human_c  stripped code + human full-line comments until comments are c of the final SLOC (c = 10, 25, 50%)
  add_ai_c     same positions and counts, but comment lines taken from other AI-pool files (contrast: content vs amount)
Comment lines are inserted above randomly chosen statement lines with that line's indentation (nested over c).

    .venv/bin/python scripts/52_dc_pools_and_mixes.py
"""
import ast
import inspect
import io
import json
import sys
import tokenize
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("dc_prepare", Path(__file__).resolve().parent / "50_dc_prepare.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
from comment_variants import _string_statements, make_variant  # noqa: E402

SEED = 448
N_BASE = 200
HUMAN_CUT = 0.05
LEVELS = [0.0, 0.10, 0.25, 0.50, 0.75]
COMMENT_LEVELS = [0.10, 0.25, 0.50]
UNIT_MIN, UNIT_MAX = 3, 80
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def seed_for(s):
    return int(P.text_hash(f"{SEED}:{s}")[:8], 16)


def load_scored():
    py = pd.read_parquet(P.PY_TABLE)
    db = P.open_store()
    s = pd.read_sql("SELECT t.id, s.* FROM texts t JOIN scores s ON s.text_hash = t.text_hash WHERE t.kind='candidate'", db)
    d = py[py.candidate].merge(s, on="id", how="left", validate="1:1")
    return d, db


# ----------------------------------------------------------------------------- pieces from the human pool

def top_units(text):
    """Top-level def/class blocks (decorators included) as text."""
    lines = text.splitlines()
    tree = ast.parse(text)
    out = []
    for n in tree.body:
        if isinstance(n, DEFS):
            start = min([n.lineno] + [d.lineno for d in n.decorator_list])
            u = "\n".join(lines[start - 1:n.end_lineno])
            out.append(u)
    return out


def looks_like_code(s):
    try:
        t = ast.parse(s)
    except (SyntaxError, ValueError):
        return False
    return not (len(t.body) == 1 and isinstance(t.body[0], ast.Expr) and isinstance(t.body[0].value, ast.Name))


def comment_lines_of(text):
    """Full-line and trailing # comment texts (without '#'), and docstrings (cleaned)."""
    full, trail, docs = [], [], []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            c = tok.string.lstrip("#").strip()
            if len(c) < 3 or c.startswith("!") or "coding" in c or "-*-" in c or looks_like_code(c):
                continue
            (trail if tok.line[:tok.start[1]].strip() else full).append(c)
    tree = ast.parse(text)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, *DEFS)):
            d = ast.get_docstring(n)
            if d and '"""' not in d and "\\" not in d and not d.endswith('"') and len(d) >= 3:
                docs.append(inspect.cleandoc(d))
    return full, trail, docs


# ----------------------------------------------------------------------------- code mixing

def pick_units(units_sloc, order, target, used):
    """Add units (in `order`) that fit under target; returns the new used list (nested)."""
    cur = sum(units_sloc[i] for i in used)
    tol = max(1, 0.03 * target)
    chosen = list(used)
    taken = set(used)
    for i in order:
        if target - cur <= tol:
            break
        if i in taken:
            continue
        if cur + units_sloc[i] <= target:
            chosen.append(i)
            taken.add(i)
            cur += units_sloc[i]
    return chosen


def splice(base, units):
    lines = base.rstrip("\n").split("\n")
    tree = ast.parse(base)
    ends = [n.end_lineno for n in tree.body if isinstance(n, DEFS)]
    k = len(ends)
    slots = {e: [] for e in ends}
    for j, u in enumerate(units):
        slots[ends[j % k]].append(u)
    out = []
    for i, line in enumerate(lines, 1):
        out.append(line)
        for u in slots.get(i, []):
            out.extend(["", "", u])
        if slots.get(i) and i < len(lines):
            out.extend(["", ""])
    return "\n".join(out) + "\n"


def append(base, units):
    return base.rstrip("\n") + "\n\n\n" + "\n\n\n".join(units) + "\n" if units else base


def parses(text):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ast.parse(text)
        return True
    except (SyntaxError, ValueError):
        return False


# ----------------------------------------------------------------------------- comment mixing

def docstring_block(doc, indent):
    dl = doc.split("\n")
    if len(dl) == 1:
        return [f'{indent}"""{dl[0]}"""']
    return [f'{indent}"""{dl[0]}'] + [(indent + l) if l.strip() else "" for l in dl[1:]] + [f'{indent}"""']


def swap_comments(text, hfull, htrail, hdocs):
    """Replace every AI comment / docstring by the next human one, in place."""
    lines = text.split("\n")
    com = {}
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            com[tok.start[0]] = (tok.start[1], lines[tok.start[0] - 1][:tok.start[1]].strip() == "")
    strs = {first: (last, indent) for first, last, indent, _ in _string_statements(text, [l + "\n" for l in lines])}
    fi = ti = di = 0
    out, i, n_swapped = [], 1, {"full": 0, "trailing": 0, "docstrings": 0}
    while i <= len(lines):
        line = lines[i - 1]
        if i in strs:
            last, indent = strs[i]
            out.extend(docstring_block(hdocs[di % len(hdocs)], indent))
            di += 1
            n_swapped["docstrings"] += 1
            i = last + 1
            continue
        if i in com:
            col, full = com[i]
            if full:
                out.append(line[:col] + "# " + hfull[fi % len(hfull)])
                fi += 1
                n_swapped["full"] += 1
            else:
                out.append(line[:col].rstrip() + "  # " + htrail[ti % len(htrail)])
                ti += 1
                n_swapped["trailing"] += 1
        else:
            out.append(line)
        i += 1
    return "\n".join(out), n_swapped


def insert_comments(code, positions, comments):
    """Insert '# comment' lines above the given statement lines (1-based), keeping that line's indentation."""
    lines = code.split("\n")
    by_line = {}
    for p, c in zip(positions, comments):
        by_line.setdefault(p, []).append(c)
    out = []
    for i, line in enumerate(lines, 1):
        indent = line[:len(line) - len(line.lstrip())]
        for c in by_line.get(i, []):
            out.append(f"{indent}# {c}")
        out.append(line)
    return "\n".join(out)


def stmt_lines(code):
    tree = ast.parse(code)
    s = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.stmt):
            s.add(min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])]))
    return sorted(s)


# ----------------------------------------------------------------------------- main

def main():
    from transformers import AutoTokenizer
    d, db = load_scored()
    print("candidates:", len(d), "| scored:", d.droid_p_ai.notna().sum())
    if d.droid_p_ai.isna().any():
        raise SystemExit("not every candidate is scored yet; run 51_dc_score.py --kind candidate")
    tok = AutoTokenizer.from_pretrained(P.load_script("file_detect", "20_file_detect.py").DROID)
    tok.model_max_length = 10 ** 9
    ntok = lambda t: len(tok(t, add_special_tokens=False)["input_ids"])  # noqa: E731

    d["pool"] = np.where(d.droid_p_ai >= P.THRESHOLD, "ai", np.where(d.droid_p_ai <= HUMAN_CUT, "human", "middle"))
    d["eligible_base"] = (d.pool == "ai") & (d.top_level_defs >= 2)
    P.OUT.mkdir(parents=True, exist_ok=True)
    keep = ["id", "Label", "Source", "Generation_Mode", "Model_Family", "Generator", "sloc", "classes", "functions",
            "methods", "defs_total", "top_level_defs", "comment_lines", "inline_comments", "docstring_lines",
            "droid_chunks", "droid_tokens", "droid_p_ai", "droid_logit_ai", "pool", "eligible_base"]

    # ---- AI base sample: water-filling over sources
    el = d[d.eligible_base]
    rng = np.random.default_rng(SEED)
    avail = el.groupby("Source").size().sort_values()
    quota, left, srcs = {}, N_BASE, list(avail.index)
    for j, s in enumerate(srcs):
        q = min(int(avail[s]), left // (len(srcs) - j))
        quota[s] = q
        left -= q
    base_ids = []
    for s, q in quota.items():
        ids = sorted(el[el.Source == s].id)
        base_ids += list(rng.choice(ids, size=q, replace=False))
    d["is_base"] = d.id.isin(base_ids)
    d[keep + ["is_base"]].to_csv(P.OUT / "candidates_scored.csv", index=False)
    print("base files:", len(base_ids), "quota per source:", quota)

    # ---- human material
    hp = d[d.pool == "human"]
    units, unit_src = [], []
    hfull, htrail, hdocs = [], [], []
    for i, t in zip(hp.id, hp.Code):
        for u in top_units(t):
            n = P.sloc(u)
            if UNIT_MIN <= n <= UNIT_MAX and parses(u):
                units.append(u)
                unit_src.append(i)
        f_, t_, d_ = comment_lines_of(t)
        hfull += f_
        htrail += t_
        hdocs += d_
    usloc = np.array([P.sloc(u) for u in units])
    afull = {}
    for i, t in zip(d[d.pool == "ai"].id, d[d.pool == "ai"].Code):
        afull[i] = comment_lines_of(t)[0]
    print(f"human units: {len(units)} from {len(set(unit_src))} files, median {np.median(usloc):.0f} SLOC | human "
          f"comments full {len(hfull)}, trailing {len(htrail)}, docstrings {len(hdocs)}")
    pd.DataFrame([{"human_pool_files": len(hp), "human_units": len(units), "files_giving_units": len(set(unit_src)),
                   "unit_sloc_median": float(np.median(usloc)), "human_full_comments": len(hfull),
                   "human_trailing_comments": len(htrail), "human_docstrings": len(hdocs),
                   "ai_pool_files_with_full_comments": sum(1 for v in afull.values() if v)}]).to_csv(
        P.OUT / "human_material.csv", index=False)

    rows, mixlog = [], []
    for b in d[d.is_base].itertuples():
        base = b.Code
        A = P.sloc(base)
        r = np.random.default_rng(seed_for(b.id))
        order = r.permutation(len(units))
        used = []
        for h in LEVELS:
            target = round(h / (1 - h) * A) if h else 0
            used = pick_units(usloc, order, target, used) if h else []
            us = [units[i] for i in used]
            H = int(sum(usloc[i] for i in used))
            for placement, fn in (("append", append), ("splice", splice)):
                text = base if not us else fn(base, us)
                hum_tok = sum(ntok(u) for u in us)
                meta = {"ai_sloc": A, "human_sloc": H, "target_human_sloc": target,
                        "human_share_actual": H / (A + H), "mixed_sloc": P.sloc(text),
                        "human_units": len(us), "human_unit_sources": sorted({unit_src[i] for i in used}),
                        "human_token_share": hum_tok / max(ntok(text), 1), "parses": parses(text)}
                rows.append({"id": f"{b.id}|code|{placement}|{int(h * 100)}", "kind": "code_mix", "base_id": b.id,
                             "experiment": "code", "placement": placement, "level": h, "text": text, "meta": meta})
                mixlog.append({"base_id": b.id, "placement": placement, "level": h, **{k: v for k, v in meta.items()
                                                                                       if k != "human_unit_sources"}})

        # ---- comment mixing
        stripped, info = make_variant(base, "no_comments")
        S = P.sloc(stripped)
        rows.append({"id": f"{b.id}|comment|strip|0", "kind": "comment_mix", "base_id": b.id, "experiment": "comment",
                     "placement": "strip", "level": 0.0, "text": stripped,
                     "meta": {"code_sloc": S, "comment_sloc": 0, "parses": parses(stripped), "strip_info": info}})
        hf = [hfull[i] for i in r.permutation(len(hfull))]
        ht = [htrail[i] for i in r.permutation(len(htrail))]
        hd = [hdocs[i] for i in r.permutation(len(hdocs))]
        sw, n_sw = swap_comments(base, hf, ht, hd)
        rows.append({"id": f"{b.id}|comment|swap|0", "kind": "comment_mix", "base_id": b.id, "experiment": "comment",
                     "placement": "swap", "level": 0.0, "text": sw,
                     "meta": {"code_sloc": S, "sloc": P.sloc(sw), "swapped": n_sw, "parses": parses(sw)}})
        cmax = round(max(COMMENT_LEVELS) / (1 - max(COMMENT_LEVELS)) * S)
        lines_ = stmt_lines(stripped)
        pos = list(r.choice(lines_, size=cmax, replace=True))
        hc = hf[:cmax] if len(hf) >= cmax else (hf * (cmax // len(hf) + 1))[:cmax]
        others = [c for k, v in afull.items() if k != b.id for c in v]
        ac = [others[i] for i in r.choice(len(others), size=cmax, replace=False)]
        for c in COMMENT_LEVELS:
            C = round(c / (1 - c) * S)
            for src, pool in (("add_human", hc), ("add_ai", ac)):
                t = insert_comments(stripped, pos[:C], pool[:C])
                rows.append({"id": f"{b.id}|comment|{src}|{int(c * 100)}", "kind": "comment_mix", "base_id": b.id,
                             "experiment": "comment", "placement": src, "level": c, "text": t,
                             "meta": {"code_sloc": S, "comment_sloc": C, "comment_share_actual": C / (S + C),
                                      "sloc": P.sloc(t), "parses": parses(t)}})

    ml = pd.DataFrame(mixlog)
    ml.to_csv(P.OUT / "code_mix_construction.csv", index=False)
    P.put_texts(db, rows)
    n = pd.read_sql("SELECT kind, placement, level, COUNT(*) n FROM texts WHERE kind!='candidate' "
                    "GROUP BY kind, placement, level", db)
    print(n.to_string(index=False))
    print("code-mix parse failures:", int((~ml.parses).sum()))
    print(ml.groupby(["placement", "level"])[["human_share_actual", "human_token_share"]].agg(["mean", "min", "max"]).round(3))
    cm = [json.loads(m) for m in pd.read_sql("SELECT meta FROM texts WHERE kind='comment_mix'", db).meta]
    print("comment-mix parse failures:", sum(1 for m in cm if not m.get("parses", True)))


if __name__ == "__main__":
    main()
