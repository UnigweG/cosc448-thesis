"""Round 4, task 2 follow-up: same-function mixing in real human files.

Question: Part C (scripts 50-56) mixed human and AI code that had nothing to do with each other and found DroidDetect
barely reacts to added human code. Is that because the mixed-in code was unrelated? Here the code that is swapped in
is the AI version of the SAME function.

Material: benchmark v2 (data/ai/benchmark.jsonl.gz), Python only. Each human function (found in its cloned repository
at its recorded lines) has one AI counterpart written for the same function (reimplement / complete / refine, by a
small local model). Base files are the real human files in data/external/human/ that hold >= 2 usable pairs.

Rules fixed before scoring (not changed afterwards):
  - A pair is usable if the AI function parses on its own, the base file parses, and the AI function, put in place of the
    human one with the same indentation, gives a file that parses.
  - Levels 0, 25, 50, 75, 100% of the file's usable pair functions are replaced by their AI version
    (m = floor(level * k + 0.5) functions, taken in a seeded random order, nested: 25% is inside 50% ...).
  - Primary analysis: files with k >= 3 usable pairs (25% and 75% need at least 3). All files with k >= 2 are kept as a check.
  - Control: the same number of functions is replaced by AI functions of a DIFFERENT task (another pair, from another
    repository, nearest in SLOC), same level order, same seed.
  - Second material: "functions only", the k functions alone joined together (human or AI), with no surrounding file.
  - Scorer: DroidDetect-Large-Binary exactly as in 50_dc_prepare.py (DroidScorer), device MPS, matched cut 0.7731.
  - Seed 448. Unit of analysis is the file; confidence intervals resample files.

    .venv/bin/python scripts/63_samefunction_mixing.py build
    .venv/bin/python scripts/63_samefunction_mixing.py score
    .venv/bin/python scripts/63_samefunction_mixing.py analyse
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import re
import sqlite3
import sys
import textwrap
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("dc_prepare", ROOT / "scripts" / "50_dc_prepare.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

SEED = 448
THRESHOLD = P.THRESHOLD
LEVELS = [0.0, 0.25, 0.50, 0.75, 1.0]
STORE = ROOT / "data" / "droidcollection" / "sameFunction.sqlite"
OUT = ROOT / "results" / "feedback4" / "samefunc"
HUMAN = ROOT / "data" / "external" / "human"


def parses(t):
    try:
        ast.parse(t)
        return True
    except Exception:
        return False


def seed_for(s):
    return int(hashlib.sha1(f"{SEED}|{s}".encode()).hexdigest()[:8], 16)


def refit(ai_text, indent):
    ai = textwrap.dedent(ai_text).strip("\n")
    return "\n".join((indent + l) if l.strip() else l for l in ai.splitlines())


def replace(lines, repl):
    """repl: {(start, end): new_text}, 1-indexed inclusive ranges that do not overlap."""
    out = list(lines)
    for (s, e), new in sorted(repl.items(), reverse=True):
        out[s - 1:e] = new.splitlines()
    return "\n".join(out) + "\n"


def load_pairs():
    b = pd.read_json(ROOT / "data" / "ai" / "benchmark.jsonl.gz", lines=True)
    b = b[b.language == "python"]
    hum = b[b.label == 0].set_index("group")
    ai = b[b.label == 1].set_index("group")
    rows = []
    for g, h in hum.iterrows():
        a = ai.loc[g]
        f = HUMAN / h.source.replace("/", "__") / h.path
        if not f.exists():
            continue
        rows.append(dict(group=g, source=h.source, path=h.path, start=int(h.start), end=int(h.end), human=h.text,
                         ai=a.text, mode=a["mode"], generator=a.generator, split=h.split, file=str(f)))
    return pd.DataFrame(rows)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    pairs = load_pairs()
    log = {"pairs_total": len(pairs)}
    usable = []
    cache = {}
    for r in pairs.itertuples():
        if r.file not in cache:
            txt = Path(r.file).read_text(errors="replace")
            cache[r.file] = (txt.splitlines(), parses(txt))
        lines, ok = cache[r.file]
        if not ok:
            continue
        indent = re.match(r"\s*", lines[r.start - 1]).group(0)
        ai = refit(r.ai, indent)
        if not parses(textwrap.dedent(r.ai)) or not parses(replace(lines, {(r.start, r.end): ai})):
            continue
        usable.append(dict(r._asdict(), ai_fit=ai, indent=indent))
    u = pd.DataFrame(usable)
    log["pairs_usable"] = len(u)
    # drop overlapping ranges inside a file
    keep = []
    for f, g in u.groupby("file"):
        g = g.sort_values("start")
        last = 0
        for r in g.itertuples():
            if r.start > last:
                keep.append(r.Index)
                last = r.end
    u = u.loc[keep]
    log["pairs_after_overlap_filter"] = len(u)
    files = u.groupby("file").size()
    files = files[files >= 2]
    u = u[u.file.isin(files.index)]
    log["files_k_ge_2"] = int(len(files))
    log["files_k_ge_3"] = int((files >= 3).sum())
    pool = u.copy()
    db = P.open_store(STORE)
    rows, cons = [], []
    for f, g in u.groupby("file"):
        lines, _ = cache[f]
        g = g.reset_index(drop=True)
        k = len(g)
        fid = f.split("/external/human/")[1]
        rng = np.random.default_rng(seed_for(fid))
        order = rng.permutation(k)
        src = g.source.iloc[0]
        other = pool[(pool.source != src)]
        # control candidates in fixed random order per function, nearest SLOC
        ctrl_pick, used = {}, set()
        for i in order:
            h_sloc = P.sloc(g.human[i])
            cand = other[~other.group.isin(used)].copy()
            cand["d"] = (cand.ai.map(P.sloc) - h_sloc).abs()
            top = cand.nsmallest(5, "d")
            j = top.iloc[int(rng.integers(len(top)))]
            used.add(j.group)
            ctrl_pick[i] = j
        for lv in LEVELS:
            m = int(np.floor(lv * k + 0.5))
            chosen = order[:m]
            rep_m = {(int(g.start[i]), int(g.end[i])): g.ai_fit[i] for i in chosen}
            rep_c = {(int(g.start[i]), int(g.end[i])): refit(ctrl_pick[i].ai, g.indent[i]) for i in chosen}
            ai_sloc_m = sum(P.sloc(g.ai[i]) for i in chosen)
            ai_sloc_c = sum(P.sloc(ctrl_pick[i].ai) for i in chosen)
            for kind, rep, ai_sloc in (("matched", rep_m, ai_sloc_m), ("control", rep_c, ai_sloc_c)):
                text = replace(lines, rep)
                tot = P.sloc(text)
                rows.append(dict(id=f"{fid}|file|{kind}|{int(lv * 100)}", kind=f"sf_file_{kind}", base_id=fid,
                                 experiment="samefunc_file", placement=kind, level=lv, text=text,
                                 meta=dict(k=k, m=m, ai_sloc=ai_sloc, file_sloc=tot, parses=parses(text),
                                           ai_share=ai_sloc / tot)))
            # functions only
            hum_fn = [textwrap.dedent(g.human[i]).strip("\n") for i in range(k)]
            for kind, repl in (("matched", {i: textwrap.dedent(g.ai[i]).strip("\n") for i in chosen}),
                               ("control", {i: textwrap.dedent(ctrl_pick[i].ai).strip("\n") for i in chosen})):
                fns = [repl.get(i, hum_fn[i]) for i in range(k)]
                text = "\n\n\n".join(fns) + "\n"
                ai_s = sum(P.sloc(repl[i]) for i in chosen)
                rows.append(dict(id=f"{fid}|fn|{kind}|{int(lv * 100)}", kind=f"sf_fn_{kind}", base_id=fid,
                                 experiment="samefunc_fn", placement=kind, level=lv, text=text,
                                 meta=dict(k=k, m=m, ai_sloc=ai_s, file_sloc=P.sloc(text), parses=parses(text),
                                           ai_share=ai_s / max(1, P.sloc(text)))))
        cons.append(dict(file=fid, source=src, k=k, modes=",".join(sorted(g["mode"].unique())),
                         generators=",".join(sorted(set(x.split("/")[-1] for x in g.generator))),
                         file_sloc=P.sloc("\n".join(lines)), pair_sloc_human=int(sum(P.sloc(x) for x in g.human))))
    P.put_texts(db, rows)
    cons = pd.DataFrame(cons)
    cons.to_csv(OUT / "files.csv", index=False)
    meta = pd.DataFrame([dict(id=r["id"], kind=r["kind"], base_id=r["base_id"], level=r["level"], **r["meta"]) for r in rows])
    meta.to_csv(OUT / "variants.csv", index=False)
    log["texts"] = len(rows)
    log["variants_not_parsing"] = int((~meta.parses).sum())
    json.dump(log, open(OUT / "build_log.json", "w"), indent=1)
    print(json.dumps(log, indent=1))
    print(cons.describe().round(1).to_string())


def score():
    db = P.open_store(STORE)
    todo = db.execute("SELECT t.text_hash, MIN(t.text) FROM texts t LEFT JOIN scores s ON s.text_hash=t.text_hash "
                      "LEFT JOIN failures f ON f.text_hash=t.text_hash WHERE s.text_hash IS NULL AND f.text_hash IS NULL "
                      "GROUP BY t.text_hash ORDER BY MIN(t.id)").fetchall()
    print(len(todo), "texts to score", flush=True)
    if not todo:
        return
    sc = P.DroidScorer()
    t0 = time.time()
    for n, (h, text) in enumerate(todo, 1):
        try:
            row, chunks = sc.score(text)
        except Exception as e:
            db.execute("INSERT OR REPLACE INTO failures VALUES (?,?,?)", (h, f"{type(e).__name__}: {e}"[:500], P.now()))
            db.commit()
            print("FAILED", h, e, flush=True)
            continue
        with db:
            db.executemany("INSERT OR REPLACE INTO chunks VALUES (?,?,?,?,?,?,?,?)",
                           [(h, c["chunk"], c["start_char"], c["end_char"], c["n_tokens"], c["logit_human"],
                             c["logit_ai"], c["p_ai"]) for c in chunks])
            cols = ["text_hash"] + list(row)
            db.execute(f"INSERT OR REPLACE INTO scores ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                       [h, *row.values()])
        if n % 50 == 0 or n == len(todo):
            el = time.time() - t0
            print(f"{n}/{len(todo)} {el / 60:.1f} min, eta {(len(todo) - n) * el / n / 60:.1f} min", flush=True)


def boot_ci(vals_by_file, fn, n=2000, seed=SEED):
    rng = np.random.default_rng(seed)
    arr = list(vals_by_file)
    stat = [fn([arr[i] for i in rng.integers(0, len(arr), len(arr))]) for _ in range(n)]
    return np.percentile(stat, [2.5, 97.5])


def analyse():
    db = P.open_store(STORE)
    t = pd.read_sql("SELECT t.id, t.kind, t.base_id, t.placement, t.level, t.meta, s.droid_p_ai FROM texts t "
                    "LEFT JOIN scores s ON s.text_hash=t.text_hash", db)
    meta = pd.DataFrame([json.loads(m) for m in t.meta])
    t = pd.concat([t.drop(columns="meta"), meta], axis=1)
    if t.droid_p_ai.isna().any():
        raise SystemExit(f"{t.droid_p_ai.isna().sum()} unscored texts")
    t = t[t.parses]
    t["material"] = np.where(t.kind.str.startswith("sf_file"), "whole file", "functions only")
    t.to_csv(OUT / "scores.csv", index=False)
    rows, paired = [], []
    for scope, kmin in (("primary (k>=3)", 3), ("all (k>=2)", 2)):
        for mat in ("whole file", "functions only"):
            x = t[(t.material == mat) & (t.k >= kmin)]
            files_ok = x.groupby("base_id").size()
            files_ok = files_ok[files_ok == 2 * len(LEVELS)].index  # every variant parsed
            x = x[x.base_id.isin(files_ok)]
            for pl in ("matched", "control"):
                for lv in LEVELS:
                    g = x[(x.placement == pl) & (x.level == lv)].set_index("base_id")
                    v = g.droid_p_ai
                    ci = boot_ci(v.values, np.mean)
                    fl = (v > THRESHOLD)
                    cif = boot_ci(fl.values.astype(float), np.mean)
                    rows.append(dict(scope=scope, material=mat, placement=pl, level=lv, files=len(g),
                                     mean_ai_share=g.ai_share.mean(), mean_p_ai=v.mean(), ci_lo=ci[0], ci_hi=ci[1],
                                     median_p_ai=v.median(), flagged_0_773=fl.mean(), flag_lo=cif[0], flag_hi=cif[1],
                                     flagged_0_5=(v > .5).mean()))
            for lv in LEVELS:
                a = x[(x.placement == "matched") & (x.level == lv)].set_index("base_id").droid_p_ai
                c = x[(x.placement == "control") & (x.level == lv)].set_index("base_id").droid_p_ai
                d = (a - c.reindex(a.index))
                try:
                    p = stats.wilcoxon(d).pvalue if (d != 0).any() else 1.0
                except ValueError:
                    p = 1.0
                paired.append(dict(scope=scope, material=mat, level=lv, files=len(d), mean_diff_matched_minus_control=d.mean(),
                                   median_diff=d.median(), p_wilcoxon=p))
            # within-file monotonic response of matched mixes: P(AI) at 100% minus at 0%
            a0 = x[(x.placement == "matched") & (x.level == 0)].set_index("base_id").droid_p_ai
            a1 = x[(x.placement == "matched") & (x.level == 1)].set_index("base_id").droid_p_ai
            c1 = x[(x.placement == "control") & (x.level == 1)].set_index("base_id").droid_p_ai
            rows.append(dict(scope=scope, material=mat, placement="summary", level=np.nan, files=len(a0),
                             mean_p_ai=(a1 - a0).mean(), median_p_ai=(a1 - a0).median(),
                             flagged_0_773=float(((a1 - a0) > 0).mean()), flagged_0_5=float(((c1 - a0) > 0).mean())))
    curve = pd.DataFrame(rows)
    curve.to_csv(OUT / "curve.csv", index=False)
    pd.DataFrame(paired).to_csv(OUT / "matched_vs_control.csv", index=False)
    # human material alone: how often are the unmixed human files flagged?
    h = t[(t.level == 0) & (t.placement == "matched")]
    h.groupby("material").droid_p_ai.agg(["count", "mean", "median", lambda s: (s > THRESHOLD).mean()]).rename(
        columns={"<lambda_0>": "flagged_0_773"}).to_csv(OUT / "human_baseline.csv")
    figure(curve)
    pd.set_option("display.width", 200, "display.max_columns", 30)
    print(curve.round(3).to_string(index=False))
    print(pd.DataFrame(paired).round(3).to_string(index=False))
    print(pd.read_csv(OUT / "human_baseline.csv"))


def figure(curve):
    pc = pd.read_csv(ROOT / "results" / "feedback3" / "partC" / "code_mix_wholefile_curve.csv")
    pc = pc[pc.placement == "append"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, mat in zip(axes, ("whole file", "functions only")):
        for pl, col in (("matched", "#1F5AA6"), ("control", "#D9701A")):
            g = curve[(curve.scope == "primary (k>=3)") & (curve.material == mat) & (curve.placement == pl)]
            ax.plot(g.mean_ai_share * 100, g.mean_p_ai, "-o", color=col, label=f"same function (AI) swapped in" if pl == "matched" else "different task (AI) swapped in")
            ax.fill_between(g.mean_ai_share * 100, g.ci_lo, g.ci_hi, color=col, alpha=.15)
        if mat == "whole file":
            ax.plot((1 - pc.mean_actual_share) * 100, pc["mean"], "--s", color="#777", label="Part C: human code added to AI files")
        ax.axhline(THRESHOLD, color="k", lw=.8, ls=":")
        ax.text(1, THRESHOLD + .01, "cut 0.773", fontsize=8)
        ax.set_title(f"{mat} (n={int(g.files.iloc[0])} human files, k>=3)", fontsize=10)
        ax.set_xlabel("AI share of the text (% of non-blank lines)")
        ax.set_ylabel("DroidDetect P(AI), mean over files")
        ax.set_ylim(0, 1.02)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    (OUT / "figs").mkdir(exist_ok=True)
    fig.savefig(OUT / "figs" / "samefunction_curve.png", dpi=200)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["build", "score", "analyse"])
    {"build": build, "score": score, "analyse": analyse}[ap.parse_args().step]()
