"""Score the comment variants of every Python file with DroidDetect ONLY (no Binoculars, no Qwen scoring models).

Variants (see comment_variants.py): all_comments (as committed), inline_only (docstrings, header and big comment
blocks removed; small and inline comments kept), no_comments (everything that is not code removed).

all_comments is NOT rescored: it is read from results/detect/file_level.csv (the earlier scoring of the committed
files). Only inline_only and no_comments are scored here.

Binoculars was dropped on purpose: it is a text detector (see results/feedback2/README.md). This script reuses the
chunking, DroidDetect wrapper, store schema and failure bookkeeping of scripts/20_file_detect.py unchanged. Only the
Qwen tokenizer is loaded (to apply the same MIN_TOKENS rule as the earlier rounds); the Qwen language models are not.

    .venv/bin/python scripts/32_score_variants.py --limit 10      # smoke test (writes data/detect/smoke_variants_*.sqlite)
    .venv/bin/python scripts/32_score_variants.py                 # band scope, resumable
    .venv/bin/python scripts/32_score_variants.py --check-all     # compare stored all_comments scores to the band files
    .venv/bin/python scripts/32_score_variants.py --export        # write results/feedback2/file_level_variants.csv
    add --scope all to use every scored .py file instead of the 30-300 SLOC band

Stores (resumable, git-ignored): data/detect/variants_<variant>.sqlite
"""
import argparse
import importlib.util
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from common import DATA, RESULTS  # noqa: E402
from comment_variants import VARIANTS, make_variant, sloc  # noqa: E402

STORE = ROOT / "data" / "detect"
OUT = RESULTS / "feedback2"
LO, HI = 30, 300
KEY = ["year", "repo", "path", "content_hash"]
SCORED = ["inline_only", "no_comments"]


def load_fd():
    spec = importlib.util.spec_from_file_location("file_detect", ROOT / "scripts" / "20_file_detect.py")
    fd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fd)
    return fd


def targets(scope):
    f = pd.read_csv(RESULTS / "detect" / "file_level.csv", low_memory=False)
    f = f[f.language == "python"]
    if scope == "band":
        f = f[f.sloc.between(LO, HI)]
    return f


def make_scorer(fd):
    """A DroidDetect-only Scorer: the Qwen tokenizer (for MIN_TOKENS) and DroidDetect; no Qwen language models."""
    from transformers import AutoTokenizer
    from ai_detect.device import pick_device, pick_dtype
    from ai_detect.supervised import DroidDetect
    import torch

    class DroidOnlyScorer(fd.Scorer):
        def __init__(self):
            self.torch = torch
            self.device = pick_device(torch)
            self.dtype = str(pick_dtype(torch, self.device)).replace("torch.", "")
            self.qtok = AutoTokenizer.from_pretrained(fd.OBSERVER)
            self.qtok.model_max_length = 10 ** 9
            self.droid = DroidDetect(fd.DROID, device=self.device)
            self.droid.tok.model_max_length = 10 ** 9

    return DroidOnlyScorer()


def score_file_droid(fd, scorer, db, meta, text):
    """Same row and droid_chunks layout as fd.score_file; the Binoculars columns stay NULL."""
    key = (meta["year"], meta["repo"], meta["path"], meta["content_hash"])
    t0 = time.time()
    d = scorer.droid_chunks(text)
    p_ai = fd.wmean(d, "p_ai", "n_tokens")
    row = {k: meta[k] for k in ("year", "repo", "path", "content_hash", "sha", "language", "ext", "bytes", "lines",
                                "sloc", "detector_language_supported", "qwen_tokens")}
    row.update({
        "is_test": int(meta["is_test"]),
        "droid_chunks": len(d), "droid_tokens": sum(r["n_tokens"] for r in d),
        "droid_logit_human": fd.wmean(d, "logit_human", "n_tokens"),
        "droid_logit_ai": fd.wmean(d, "logit_ai", "n_tokens"), "droid_p_ai": p_ai,
        "droid_label": "MACHINE_GENERATED" if p_ai >= 0.5 else "HUMAN_GENERATED",
        "droid_ai_chunk_share": float(np.mean([r["label"] == "MACHINE_GENERATED" for r in d])),
        "device": scorer.device, "dtype": scorer.dtype, "droid_model": fd.DROID,
        "seconds": round(time.time() - t0, 2), "scored_at": fd.now()})
    with db:
        db.executemany("INSERT OR REPLACE INTO droid_chunks VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       [(*key, r["chunk"], r["start_char"], r["end_char"], r["n_tokens"], r["logit_human"],
                         r["logit_ai"], r["p_ai"], r["label"]) for r in d])
        cols = list(row)
        db.execute(f"INSERT OR REPLACE INTO files ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                   list(row.values()))
        db.execute("DELETE FROM failures WHERE year=? AND repo=? AND path=? AND content_hash=?", key)
    return row


def iter_texts(f, variants, fd, limit=None, skip=None):
    """Yield (row, variant, text, info), reading each committed blob once. skip(key, variant) -> True to skip."""
    n = 0
    for (year, repo), g in f.groupby(["year", "repo"]):
        reader = fd.BlobReader(DATA / str(year) / repo)
        for r in g.itertuples():
            key = (r.year, r.repo, r.path, r.content_hash)
            todo = [v for v in variants if not (skip and skip(key, v))]
            if todo:
                src = reader.read(r.content_hash)
                for v in todo:
                    text, info = make_variant(src, v)
                    yield r, v, text, info
            n += 1
            if limit and n >= limit:
                reader.close()
                return
        reader.close()


def run(a, f):
    fd = load_fd()
    variants = [v for v in a.variants if v != "all_comments"]
    pre = "smoke_variants_" if a.limit else "variants_"
    dbs = {v: fd.open_db(STORE / f"{pre}{v}.sqlite") for v in variants}
    done = {v: {tuple(x) for x in dbs[v].execute("SELECT year, repo, path, content_hash FROM files")} |
               {tuple(x) for x in dbs[v].execute("SELECT year, repo, path, content_hash FROM failures WHERE stage='strip'")}
            for v in variants}
    scorer = make_scorer(fd)
    t0, n = time.time(), 0
    for r, v, text, info in iter_texts(f, variants, fd, a.limit, lambda k, v: k in done[v]):
        key = (r.year, r.repo, r.path, r.content_hash)
        db = dbs[v]
        if not info["ok"]:
            fd.record_failure(db, key, "strip", "file did not tokenize; skipped")
            continue
        ntok = len(scorer.qtok(text, add_special_tokens=False)["input_ids"])
        if ntok < fd.MIN_TOKENS:
            fd.record_failure(db, key, "strip", f"fewer than {fd.MIN_TOKENS} tokens after stripping")
            continue
        lines = text.splitlines()
        meta = {"year": r.year, "repo": r.repo, "path": r.path, "content_hash": r.content_hash, "sha": r.sha,
                "language": r.language, "ext": r.ext, "bytes": len(text.encode()), "lines": len(lines),
                "sloc": sloc(text), "is_test": bool(r.is_test),
                "detector_language_supported": r.detector_language_supported, "qwen_tokens": ntok}
        try:
            score_file_droid(fd, scorer, db, meta, text)
        except Exception as e:  # keep going; the failure is recorded
            fd.record_failure(db, key, "score", f"{type(e).__name__}: {e}")
            scorer.empty_cache()
            continue
        n += 1
        if n % 25 == 0:
            print(f"{n} scored, {(time.time() - t0) / 60:.1f} min, last {v} {r.year}/{r.repo}", flush=True)
    print("finished", n, f"in {(time.time() - t0) / 60:.1f} min")


def check_all_comments(a):
    """all_comments scores must equal last round's: compare file_level.csv with the full detect.sqlite and with the
    year band files results/detect/file_level_<year>.csv."""
    import sqlite3
    f = targets(a.scope)
    db = pd.read_sql("SELECT year, repo, path, content_hash, droid_p_ai, droid_logit_ai FROM files",
                     sqlite3.connect(STORE / "detect.sqlite"))
    m = f[KEY + ["droid_p_ai", "droid_logit_ai"]].merge(db, on=KEY, how="left", suffixes=("", "_db"))
    print("band files:", len(f), "| found in detect.sqlite:", m.droid_p_ai_db.notna().sum(),
          "| max |diff| p_ai vs sqlite:", (m.droid_p_ai - m.droid_p_ai_db).abs().max())
    ys = []
    for y in sorted(f.year.unique()):
        p = RESULTS / "detect" / f"file_level_{y}.csv"
        ys.append(pd.read_csv(p, low_memory=False)[KEY + ["droid_p_ai"]])
    m2 = f[KEY + ["droid_p_ai"]].merge(pd.concat(ys), on=KEY, how="left", suffixes=("", "_yr"))
    print("found in file_level_<year>.csv:", m2.droid_p_ai_yr.notna().sum(),
          "| max |diff| vs year files:", (m2.droid_p_ai - m2.droid_p_ai_yr).abs().max())


def export(a):
    import sqlite3
    OUT.mkdir(parents=True, exist_ok=True)
    f = targets(a.scope)
    base_cols = KEY + ["is_test", "sloc", "droid_p_ai", "droid_logit_ai"]
    base = f[base_cols].rename(columns={"sloc": "orig_sloc"})
    parts = [base.assign(variant="all_comments", sloc=base.orig_sloc)]
    fails = []
    for v in SCORED:
        p = STORE / f"variants_{v}.sqlite"
        if not p.exists():
            print("missing", p, "(run the scoring first)")
            continue
        con = sqlite3.connect(p)
        d = pd.read_sql("SELECT * FROM files", con)
        keep = [c for c in KEY + ["sloc", "droid_p_ai", "droid_logit_ai"] if c in d.columns]
        d = d[keep].merge(base[KEY + ["is_test", "orig_sloc"]], on=KEY, how="inner")
        parts.append(d.assign(variant=v))
        fl = pd.read_sql("SELECT year, repo, path, content_hash, stage, error, attempts FROM failures", con)
        fails.append(fl.assign(variant=v))
    out = pd.concat(parts, ignore_index=True)
    out.to_csv(OUT / "file_level_variants.csv", index=False)
    print("wrote", OUT / "file_level_variants.csv", len(out), "rows;", out.groupby("variant").size().to_dict())
    if fails:
        fl = pd.concat(fails, ignore_index=True)
        fl.to_csv(OUT / "variant_failures.csv", index=False)
        print("wrote variant_failures.csv", len(fl), "rows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--scope", choices=["band", "all"], default="band")
    ap.add_argument("--limit", type=int, help="only the first N files (smoke test; separate smoke stores)")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--check-all", action="store_true")
    a = ap.parse_args()
    a.variants = [v for v in a.variants.split(",") if v]
    STORE.mkdir(parents=True, exist_ok=True)
    if a.export:
        return export(a)
    if a.check_all:
        return check_all_comments(a)
    f = targets(a.scope)
    print(f"{len(f)} Python files in scope '{a.scope}', variants {a.variants}")
    run(a, f)


if __name__ == "__main__":
    main()
