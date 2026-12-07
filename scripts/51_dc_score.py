"""Round 3, Part C: score every unscored text in data/droidcollection/partC.sqlite with DroidDetect.

Same model, chunking and aggregation as the student files (see DroidScorer in 50_dc_prepare.py). Scores are keyed by
the SHA-1 of the text, so identical texts (e.g. every 0% mixing level, which is the unchanged base file) are scored
once, and a rerun resumes where it stopped: every text is committed on its own.

    .venv/bin/python scripts/51_dc_score.py                    # all unscored texts
    .venv/bin/python scripts/51_dc_score.py --kind candidate   # only one kind
    .venv/bin/python scripts/51_dc_score.py --check-students 20  # rescore 20 random student files, compare to detect.sqlite
"""
import argparse
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("dc_prepare", Path(__file__).resolve().parent / "50_dc_prepare.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)


def check_students(n, seed=448):
    """The scorer must reproduce the stored student scores: rescore n random Python files."""
    from common import DATA
    blobs_mod = P.load_script("score_drivers", "30_score_drivers.py")
    with sqlite3.connect(P.ROOT / "data" / "detect" / "detect.sqlite") as con:
        f = pd.read_sql("SELECT year, repo, path, content_hash, droid_p_ai, droid_chunks FROM files "
                        "WHERE language='python' AND droid_p_ai IS NOT NULL", con)
    f = f.sample(n, random_state=seed)
    sc = P.DroidScorer()
    rows = []
    for r in f.itertuples():
        b = blobs_mod.Blobs(DATA / str(r.year) / r.repo)
        text = b.read(r.content_hash)
        b.close()
        row, _ = sc.score(text)
        rows.append({"year": r.year, "repo": r.repo, "path": r.path, "stored_p_ai": r.droid_p_ai,
                     "rescored_p_ai": row["droid_p_ai"], "stored_chunks": r.droid_chunks,
                     "rescored_chunks": row["droid_chunks"]})
    d = pd.DataFrame(rows)
    d["abs_diff"] = (d.stored_p_ai - d.rescored_p_ai).abs()
    P.OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(P.OUT / "check_scorer_vs_student_scores.csv", index=False)
    print(d.to_string(index=False))
    print("max |diff|:", d.abs_diff.max(), "| chunk counts equal:", (d.stored_chunks == d.rescored_chunks).all())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--check-students", type=int)
    a = ap.parse_args()
    if a.check_students:
        return check_students(a.check_students)
    db = P.open_store()
    q = ("SELECT t.text_hash, MIN(t.text) FROM texts t LEFT JOIN scores s ON s.text_hash = t.text_hash "
         "LEFT JOIN failures f ON f.text_hash = t.text_hash WHERE s.text_hash IS NULL AND f.text_hash IS NULL")
    q += " AND t.kind = ?" if a.kind else ""
    q += " GROUP BY t.text_hash ORDER BY MIN(t.id)"
    todo = db.execute(q, (a.kind,) if a.kind else ()).fetchall()
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(todo)} texts to score", flush=True)
    if not todo:
        return
    sc = P.DroidScorer()
    t0 = time.time()
    for n, (h, text) in enumerate(todo, 1):
        try:
            row, chunks = sc.score(text)
        except Exception as e:  # recorded, never dropped
            db.execute("INSERT OR REPLACE INTO failures VALUES (?,?,?)", (h, f"{type(e).__name__}: {e}"[:500], P.now()))
            db.commit()
            print("FAILED", h, type(e).__name__, e, flush=True)
            continue
        with db:
            db.executemany("INSERT OR REPLACE INTO chunks VALUES (?,?,?,?,?,?,?,?)",
                           [(h, c["chunk"], c["start_char"], c["end_char"], c["n_tokens"], c["logit_human"],
                             c["logit_ai"], c["p_ai"]) for c in chunks])
            cols = ["text_hash"] + list(row)
            db.execute(f"INSERT OR REPLACE INTO scores ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                       [h, *row.values()])
        if n % 200 == 0 or n == len(todo):
            el = time.time() - t0
            print(f"{n}/{len(todo)} scored, {el / 60:.1f} min, eta {(len(todo) - n) * el / n / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
