"""Round 3, Part C step 8: DroidCollection (test split, Python only) and the shared Part C helpers.

DroidDetect was trained on DroidCollection, so only the TEST split is used (data/test-00000-of-00001.parquet,
65 MB, from the Hugging Face dataset project-droid/DroidCollection; the train/dev parquet files are not downloaded).

This script:
  1. reads the test parquet, keeps Language == "Python" and gives every row a stable id dc<row index in the parquet>;
  2. parses every Python row (structure counts with scripts/38_structure_counts.structure, same rules as Part B);
  3. writes the step-8 summaries (row counts, labels, sources, generation modes, model families, SLOC) to
     results/feedback3/partC/;
  4. puts the scoring candidates into the Part C store data/droidcollection/partC.sqlite (table `texts`):
     30-300 SLOC (the student band), parses, at least one def/class.

The helpers below (store, DroidDetect scorer with the exact student-file chunking, SLOC rule) are imported by
51-53 with importlib.

    .venv/bin/python scripts/50_dc_prepare.py
"""
import ast
import hashlib
import importlib.util
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from common import RESULTS  # noqa: E402

RAW = ROOT / "data" / "droidcollection" / "raw" / "data" / "test-00000-of-00001.parquet"
DCDIR = ROOT / "data" / "droidcollection"
PY_TABLE = DCDIR / "python_test.parquet"
STORE = DCDIR / "partC.sqlite"
OUT = RESULTS / "feedback3" / "partC"
LO, HI = 30, 300
THRESHOLD = 0.7731278451426732  # round-1 matched DroidDetect cut at 50% flagged, band scope (link_matched_thresholds.csv)
SENS_THRESHOLDS = {"matched_5pct": 0.9991428665750656, "matched_10pct": 0.996786319058074,
                   "matched_25pct": 0.9485629006641757, "matched_50pct": THRESHOLD, "droid_default_0.5": 0.5}


def load_script(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sloc(text):
    """Non-blank lines: the rule used for the student files (20_file_detect.py)."""
    return sum(1 for l in text.splitlines() if l.strip())


def text_hash(text):
    return hashlib.sha1(text.encode("utf-8", "surrogatepass")).hexdigest()


# ----------------------------------------------------------------------------- store

SCHEMA = """
CREATE TABLE IF NOT EXISTS texts (
  id TEXT PRIMARY KEY, kind TEXT, base_id TEXT, experiment TEXT, placement TEXT, level REAL,
  text TEXT, text_hash TEXT, meta TEXT);
CREATE TABLE IF NOT EXISTS scores (
  text_hash TEXT PRIMARY KEY, droid_chunks INT, droid_tokens INT, droid_logit_human REAL, droid_logit_ai REAL,
  droid_p_ai REAL, droid_ai_chunk_share REAL, device TEXT, droid_model TEXT, seconds REAL, scored_at TEXT);
CREATE TABLE IF NOT EXISTS chunks (
  text_hash TEXT, chunk INT, start_char INT, end_char INT, n_tokens INT, logit_human REAL, logit_ai REAL, p_ai REAL,
  PRIMARY KEY (text_hash, chunk));
CREATE TABLE IF NOT EXISTS failures (text_hash TEXT PRIMARY KEY, error TEXT, at TEXT);
"""


def open_store(path=STORE):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=60)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    return db


def put_texts(db, rows):
    """rows: dicts with id, kind, base_id, experiment, placement, level, text, meta (dict). Existing ids are kept."""
    db.executemany("INSERT OR IGNORE INTO texts VALUES (?,?,?,?,?,?,?,?,?)",
                   [(r["id"], r["kind"], r.get("base_id"), r.get("experiment"), r.get("placement"), r.get("level"),
                     r["text"], text_hash(r["text"]), json.dumps(r.get("meta", {}))) for r in rows])
    db.commit()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ----------------------------------------------------------------------------- scorer (identical to the student files)

class DroidScorer:
    """DroidDetect-Large-Binary with the chunking and aggregation of scripts/20_file_detect.py, reused unchanged:
    chunks of <= 510 content tokens cut at line ends (fd.split_tokens), every chunk scored at 512 with [CLS]/[SEP]
    (fd.Scorer.droid_chunks), file P(AI) = token-weighted mean of chunk P(AI) (fd.wmean)."""

    def __init__(self):
        import torch
        from ai_detect.device import pick_device
        from ai_detect.supervised import DroidDetect
        self.fd = load_script("file_detect", "20_file_detect.py")
        self.torch = torch
        self.device = pick_device(torch)
        self.droid = DroidDetect(self.fd.DROID, device=self.device)
        self.droid.tok.model_max_length = 10 ** 9

    def score(self, text):
        t0 = time.time()
        d = self.fd.Scorer.droid_chunks(self, text)
        p = self.fd.wmean(d, "p_ai", "n_tokens")
        row = {"droid_chunks": len(d), "droid_tokens": sum(r["n_tokens"] for r in d),
               "droid_logit_human": self.fd.wmean(d, "logit_human", "n_tokens"),
               "droid_logit_ai": self.fd.wmean(d, "logit_ai", "n_tokens"), "droid_p_ai": p,
               "droid_ai_chunk_share": float(np.mean([r["label"] == "MACHINE_GENERATED" for r in d])),
               "device": self.device, "droid_model": self.fd.DROID, "seconds": round(time.time() - t0, 3),
               "scored_at": now()}
        return row, d

    def n_tokens(self, text):
        return len(self.droid.tok(text, add_special_tokens=False)["input_ids"])


# ----------------------------------------------------------------------------- step 8

def top_level_defs(text):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    return sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for n in tree.body)


def main():
    import warnings
    OUT.mkdir(parents=True, exist_ok=True)
    sc = load_script("structure_counts", "38_structure_counts.py")
    raw = pd.read_parquet(RAW)
    print("test split rows:", len(raw))
    lang = raw.Language.value_counts().rename_axis("language").reset_index(name="rows")
    lang.to_csv(OUT / "dc_test_languages.csv", index=False)
    py = raw[raw.Language == "Python"].copy()
    py.insert(0, "id", ["dc%06d" % i for i in py.index])
    print("python rows:", len(py))
    recs = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for i, code in zip(py.id, py.Code):
            s = sc.structure(code)
            s.pop("comment_method", None)
            recs.append({"id": i, "sloc": s.pop("sloc_check"), "top_level_defs": top_level_defs(code), **s})
    st = pd.DataFrame(recs)
    py = py.merge(st, on="id", validate="1:1")
    py["in_band"] = py.sloc.between(LO, HI)
    py["candidate"] = py.in_band & (py.parse_ok == 1) & (py.defs_total.fillna(0) + py.classes.fillna(0) >= 1)
    py.to_parquet(PY_TABLE, index=False)

    # step-8 summaries
    rows = [("test split, all languages", len(raw)), ("Python", len(py)), ("Python, parses", int((py.parse_ok == 1).sum())),
            (f"Python, {LO}-{HI} SLOC", int(py.in_band.sum())),
            (f"Python, {LO}-{HI} SLOC, parses, >= 1 def or class (scoring candidates)", int(py.candidate.sum()))]
    pd.DataFrame(rows, columns=["set", "rows"]).to_csv(OUT / "dc_row_counts.csv", index=False)
    meta_cols = ["Label", "Source", "Generation_Mode", "Model_Family", "Generator"]
    parts = []
    for c in meta_cols:
        for scope, g in (("python", py), ("candidates", py[py.candidate])):
            v = g[c].fillna("NA").value_counts().rename_axis("value").reset_index(name="rows")
            parts.append(v.assign(column=c, scope=scope, share=v.rows / len(g)))
    pd.concat(parts)[["scope", "column", "value", "rows", "share"]].to_csv(OUT / "dc_metadata_counts.csv", index=False)
    pd.crosstab(py.Source, py.Label, margins=True).to_csv(OUT / "dc_source_by_label.csv")
    pd.crosstab(py[py.candidate].Source, py[py.candidate].Label, margins=True).to_csv(OUT / "dc_source_by_label_candidates.csv")
    sl = py.groupby("Label").sloc.describe()
    sl.to_csv(OUT / "dc_sloc_by_label.csv")
    print(pd.read_csv(OUT / "dc_row_counts.csv").to_string(index=False))
    print(pd.crosstab(py[py.candidate].Source, py[py.candidate].Label, margins=True))
    print(sl)

    db = open_store()
    cand = py[py.candidate]
    put_texts(db, [{"id": i, "kind": "candidate", "base_id": i, "experiment": "candidate", "level": 0.0, "text": t,
                    "meta": {}} for i, t in zip(cand.id, cand.Code)])
    print("candidates in store:", db.execute("SELECT COUNT(*) FROM texts WHERE kind='candidate'").fetchone()[0])


if __name__ == "__main__":
    main()
