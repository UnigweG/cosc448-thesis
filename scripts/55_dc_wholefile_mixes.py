"""Round 3, Part C step 10 follow-up: code mixing with WHOLE human files instead of functions cut out of them.

Why: the step-10 human material (top-level def/class units cut out of human-pool files) scores 0.665 on its own
(scripts/54_dc_human_part_check.py), so it is not "human" to DroidDetect. Here the human material is whole files that
DroidDetect itself scores <= 0.05.

Whole-file human pool:
  - the step-9 human pool (30-300 SLOC candidates with P(AI) <= 0.05), plus
  - short files, needed because a 10% share of a ~46-SLOC base is ~5 lines: DroidCollection test-split Python files
    with 3-29 SLOC that parse, labelled HUMAN_GENERATED (the label is only used to choose what to score: a machine
    file this short is very unlikely to score <= 0.05), all of 3-10 SLOC and a fixed-seed sample of N_SHORT_11_29 of
    11-29 SLOC. They are scored (kind 'wf_short_candidate') and kept only if P(AI) <= 0.05.
  - files with `from __future__` are left out (they cannot sit in the middle of another file).

Matching to the target share (same definition as step 10): human share h = human SLOC / (AI SLOC + human SLOC);
target human SLOC H = round(h / (1 - h) * A). Per base file and level, independently (not nested), with a per-base
seed: walk the pool in random order and add every whole file that still fits under H; stop when the gap is within
max(1, 3% of H); if a gap is left, add the one unused file whose SLOC is closest to the gap if that brings the total
closer to H. The actual share is recorded. Same files for both placements (append, splice: functions in 52).
For every level > 0 the human part alone (the files joined as in the append text) is also stored and scored
(kind 'wf_human_alone') to check it scores <= 0.05.

    .venv/bin/python scripts/55_dc_wholefile_mixes.py --candidates   # put short human files in the store
    .venv/bin/python scripts/51_dc_score.py --kind wf_short_candidate
    .venv/bin/python scripts/55_dc_wholefile_mixes.py --mixes        # build whole-file mixes + human-alone texts
    .venv/bin/python scripts/51_dc_score.py                          # score them
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent / fn)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


P = _load("dc_prepare", "50_dc_prepare.py")
M = _load("dc_mixes", "52_dc_pools_and_mixes.py")

SEED = 448
HUMAN_CUT = 0.05
N_SHORT_11_29 = 2500
LEVELS = [0.0, 0.10, 0.25, 0.50, 0.75]


def candidates():
    py = pd.read_parquet(P.PY_TABLE)
    s = py[(py.parse_ok == 1) & py.sloc.between(3, 29) & (py.Label == "HUMAN_GENERATED")
           & ~py.Code.str.contains("from __future__", regex=False)]
    a = s[s.sloc <= 10]
    b = s[s.sloc >= 11].sample(min(N_SHORT_11_29, int((s.sloc >= 11).sum())), random_state=SEED)
    pick = pd.concat([a, b])
    db = P.open_store()
    P.put_texts(db, [{"id": f"{i}|wf_short", "kind": "wf_short_candidate", "base_id": None, "experiment": "wf_pool",
                      "placement": None, "level": None, "text": t, "meta": {"dc_id": i, "sloc": int(n)}}
                     for i, t, n in zip(pick.id, pick.Code, pick.sloc)])
    print(f"short human candidates: {len(pick)} (3-10 SLOC: {len(a)}, 11-29 SLOC sample: {len(b)})")


def pool():
    db = P.open_store()
    sc = pd.read_sql("SELECT t.id, t.kind, t.text, s.droid_p_ai FROM texts t LEFT JOIN scores s "
                     "ON s.text_hash = t.text_hash WHERE t.kind IN ('candidate', 'wf_short_candidate')", db)
    if sc.droid_p_ai.isna().any():
        raise SystemExit(f"{sc.droid_p_ai.isna().sum()} pool candidates unscored; run 51_dc_score.py")
    h = sc[(sc.droid_p_ai <= HUMAN_CUT) & ~sc.text.str.contains("from __future__", regex=False)].copy()
    h["sloc"] = [P.sloc(t) for t in h.text]
    h["parses"] = [M.parses(t) for t in h.text]
    h = h[h.parses].drop_duplicates("text").reset_index(drop=True)
    h["text"] = h.text.str.strip("\n")
    return h, db


def pick_files(sl, order, target):
    if target <= 0:
        return []
    tol = max(1, 0.03 * target)
    chosen, cur = [], 0
    for i in order:
        if target - cur <= tol:
            break
        if cur + sl[i] <= target:
            chosen.append(i)
            cur += sl[i]
    gap = target - cur
    if gap > tol:
        used = set(chosen)
        rest = np.array([i for i in order if i not in used])
        j = rest[np.argmin(np.abs(sl[rest] - gap))]
        if abs(target - (cur + sl[j])) < gap:
            chosen.append(int(j))
    return chosen


def mixes():
    h, db = pool()
    sl = h.sloc.to_numpy()
    print(f"whole-file human pool: {len(h)} files (step-9 pool: {(h.kind == 'candidate').sum()}, short: "
          f"{(h.kind == 'wf_short_candidate').sum()}), SLOC median {np.median(sl):.0f}, "
          f"3-10: {(sl <= 10).sum()}, 11-29: {((sl > 10) & (sl < 30)).sum()}, 30+: {(sl >= 30).sum()}")
    pd.DataFrame([{"files": len(h), "from_step9_pool": int((h.kind == "candidate").sum()),
                   "short_files": int((h.kind == "wf_short_candidate").sum()), "sloc_median": float(np.median(sl)),
                   "sloc_3_10": int((sl <= 10).sum()), "sloc_11_29": int(((sl > 10) & (sl < 30)).sum()),
                   "sloc_30_plus": int((sl >= 30).sum()), "p_ai_max": float(h.droid_p_ai.max())}]).to_csv(
        P.OUT / "wholefile_human_pool.csv", index=False)
    c = pd.read_csv(P.OUT / "candidates_scored.csv")
    base = pd.read_sql("SELECT base_id, text FROM texts WHERE kind='code_mix' AND placement='append' AND level=0", db)
    assert len(base) == 200 and set(base.base_id) == set(c[c.is_base].id)
    rows, log = [], []
    for b in base.itertuples():
        A = P.sloc(b.text)
        r = np.random.default_rng(M.seed_for(f"wholefile:{b.base_id}"))
        order = r.permutation(len(h))
        for lv in LEVELS:
            target = round(lv / (1 - lv) * A) if lv else 0
            idx = pick_files(sl, order, target)
            files = [h.text[i] for i in idx]
            H = int(sl[idx].sum()) if idx else 0
            human_alone = "\n\n\n".join(files) + "\n" if files else ""
            for placement, fn in (("append", M.append), ("splice", M.splice)):
                text = b.text if not files else fn(b.text, files)
                meta = {"ai_sloc": A, "human_sloc": H, "target_human_sloc": target,
                        "human_share_actual": H / (A + H), "mixed_sloc": P.sloc(text), "human_files": len(files),
                        "human_file_ids": [h.id[i] for i in idx], "parses": M.parses(text),
                        "human_alone_id": f"{b.base_id}|wf_alone|{int(lv * 100)}" if files else None}
                rows.append({"id": f"{b.base_id}|code_wf|{placement}|{int(lv * 100)}", "kind": "code_mix_wf",
                             "base_id": b.base_id, "experiment": "code_wf", "placement": placement, "level": lv,
                             "text": text, "meta": meta})
                log.append({"base_id": b.base_id, "placement": placement, "level": lv,
                            **{k: v for k, v in meta.items() if k != "human_file_ids"}})
            if files:
                rows.append({"id": f"{b.base_id}|wf_alone|{int(lv * 100)}", "kind": "wf_human_alone",
                             "base_id": b.base_id, "experiment": "wf_human_alone", "placement": None, "level": lv,
                             "text": human_alone, "meta": {"human_sloc": H, "human_files": len(files)}})
    lg = pd.DataFrame(log)
    lg.to_csv(P.OUT / "code_mix_wholefile_construction.csv", index=False)
    P.put_texts(db, rows)
    print("parse failures:", int((~lg.parses).sum()))
    print(lg[lg.placement == "append"].groupby("level").agg(share_mean=("human_share_actual", "mean"),
                                                             share_min=("human_share_actual", "min"),
                                                             share_max=("human_share_actual", "max"),
                                                             files_mean=("human_files", "mean")).round(3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--candidates", action="store_true")
    g.add_argument("--mixes", action="store_true")
    a = ap.parse_args()
    candidates() if a.candidates else mixes()
