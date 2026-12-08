"""Estimate the share of AI-generated code per repository and per year.

Stages (run in order; each reads the previous stage's files under data/ai/):

  units      split each selected repository's snapshot into units
             -> data/ai/units/<year>__<repo>.jsonl.gz
  benchmark  build the in-domain benchmark from pre-Copilot COSC 499 repositories and
             LLM-written counterparts            -> data/ai/benchmark.jsonl.gz
  traced     label units of the selected repositories with their share of lines from
             AI-traced commits                    -> data/ai/traced_units.csv
  score      run detectors on the benchmark and on the units
                                                  -> data/ai/scores/<detector>__<set>.csv
  validate   accuracy of each detector and of the ensemble on the benchmark test split,
             in-repo check on traced units, cross-detector agreement
             -> results/ai_detector_accuracy.csv, results/ai_detector_agreement.csv,
                data/ai/ensemble.pkl (+ .json with threshold, TPR, FPR)
  estimate   apply the ensemble to every unit; corrected AI share per repo and year
             -> results/ai_share_by_repo.csv, results/ai_share_by_year.csv,
                results/ai_share_tests.csv

Examples
  python scripts/10_ai_detect.py units
  python scripts/10_ai_detect.py benchmark --human-repos config/ai_human_repos.txt \\
         --generator anthropic:claude-sonnet-4-5 --generator openai:gpt-4.1-mini \\
         --modes reimplement,complete,refine --max-human 1500
  python scripts/10_ai_detect.py traced
  python scripts/10_ai_detect.py score --detectors stylometric,zeroshot,droid,finetuned
  python scripts/10_ai_detect.py validate
  python scripts/10_ai_detect.py estimate

Heavy detectors need a GPU and `pip install -r requirements-ai.txt`. The stylometric
detector and the statistics run on a laptop CPU.
"""
import argparse
import random
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ai_detect import benchmark as bm
from ai_detect import evaluate as ev
from ai_detect import prevalence as pv
from ai_detect.ensemble import Ensemble
from ai_detect.provenance import label_units, traced_commits
from ai_detect.units import Unit, repo_units
from common import DATA, RESULTS, ROOT, read_selection, repo_dir, select
import stats as st

AI = ROOT / "data" / "ai"
UNITS = AI / "units"
SCORES = AI / "scores"
FEATURES = AI / "features"
BENCH = AI / "benchmark.jsonl.gz"
DETECTORS = ["stylometric", "loglik", "logrank", "entropy", "fast_detectgpt", "binoculars",
             "detectcodegpt", "droid", "finetuned", "avg_bino_droid", "binodroid"]
OURS = ("binodroid", "avg_bino_droid")   # not inputs of the v1 stack, which stays "the ensemble of the existing detectors"
CANDIDATE = "binodroid"                  # the single detector named for the year estimates
YEARS = [2023, 2024, 2025]


def inventory():
    inv = pd.read_csv(RESULTS / "repo_inventory.csv")
    return dict(zip(zip(inv.org, inv.repo), inv.head_sha))


def unit_file(year, repo):
    return UNITS / f"{year}__{repo}.jsonl.gz"


def load_units(sampled=True):
    """All units of the selected repositories; with sampled=True only those in data/ai/sample.csv
    (run `sample` first), with the columns in_random and traced_share added."""
    rows = []
    for f in sorted(UNITS.glob("*.jsonl.gz")):
        year, repo = f.name[:-len(".jsonl.gz")].split("__", 1)
        for r in bm.read_jsonl(f):
            rows.append({**r, "cohort_year": int(year), "repo": repo})
    df = pd.DataFrame(rows)
    sample = AI / "sample.csv"
    if sampled and sample.exists():
        df = df.merge(pd.read_csv(sample)[["unit_id", "repo", "in_random", "traced_share"]],
                      on=["unit_id", "repo"], how="inner")
    return df


# ---------------------------------------------------------------- units
def cmd_units(args):
    UNITS.mkdir(parents=True, exist_ok=True)
    shas = inventory()
    items = select(read_selection(), args.only) if args.only else read_selection()
    for org, repo, year in items:
        path = repo_dir(year, repo)
        if not path.exists():
            print(f"skip {repo}: not cloned")
            continue
        us = repo_units(path, shas[(org, repo)])
        bm.write_jsonl([u.as_row() for u in us], unit_file(year, repo))
        print(f"{year} {repo}: {len(us)} units, {sum(u.sloc for u in us)} SLOC", flush=True)


# ---------------------------------------------------------------- benchmark
EXTERNAL = ROOT / "data" / "external" / "human"


def human_repo_path(year, org, repo):
    """External clones live in data/external/human/<owner>__<repo>; COSC 499 clones in data/repos."""
    ext = EXTERNAL / f"{org}__{repo}"
    return ext if ext.exists() else DATA / str(year) / repo


def collect_human_units(spec_file):
    """Pre-Copilot units per repository (every line authored before 2022-06-21), cached."""
    cache = AI / "human_units.jsonl.gz"
    if cache.exists():
        by_repo = {}
        for r in bm.read_jsonl(cache):
            by_repo.setdefault(r.pop("source"), []).append(Unit(**r))
        return by_repo
    by_repo = {}
    for line in Path(spec_file).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        year, spec = line.split()  # "<year> <org>/<repo>"
        org, repo = spec.split("/", 1)
        path = human_repo_path(year, org, repo)
        if not path.exists():
            print(f"skip {spec}: not cloned")
            continue
        sha = bm._git(path, "rev-parse", "HEAD").strip()
        us = bm.pre_ai_units(path, sha, repo_units(path, sha))
        by_repo[spec] = us
        print(f"{spec}: {len(us)} pre-Copilot units", flush=True)
    AI.mkdir(parents=True, exist_ok=True)
    bm.write_jsonl([{**u.as_row(), "source": s} for s, us in by_repo.items() for u in us], cache)
    return by_repo


def choose_units(by_repo, cache, caps, seed=0):
    """Human units of benchmark v2: whole functions only, at most caps[language] per repository.

    Functions that already have a generated counterpart come first, then the seeded random order, so earlier
    generations are reused. Returns [(repo, unit)] in a stable order."""
    rng = np.random.default_rng(seed)
    have = cache.unit_ids()
    out = []
    for repo in sorted(by_repo):
        for lang, cap in sorted(caps.items()):
            fns = [u for u in by_repo[repo] if u.language == lang and u.kind == "function"]
            order = [fns[i] for i in rng.permutation(len(fns))]
            order.sort(key=lambda u: u.unit_id not in have)  # stable: cached first, then the seeded random order
            out += [(repo, u) for u in order[:cap]]
    return out


def cmd_benchmark(args):
    """Benchmark v2: human units from --human-repos, LLM counterparts from local models, split by repository,
    non-function windows cut to the human window's length, then the shape-only leak check."""
    from concurrent.futures import ThreadPoolExecutor
    by_repo = collect_human_units(args.human_repos)
    by_repo = {r: [u for u in us if not u.is_test and 5 <= u.sloc <= args.max_sloc]
               for r, us in by_repo.items()}
    cache = bm.GenerationCache(AI / "generations.jsonl")
    chosen = choose_units(by_repo, cache, {"python": args.cap_python, "javascript": args.cap_js, "typescript": args.cap_js},
                          seed=args.seed)
    gens = [g.split(":", 1) for g in args.generator]
    modes = args.modes.split(",")
    jobs, fresh = [], 0  # one per human unit: (spec, unit, provider, model, mode)
    for spec, u in chosen:
        old = cache.find(u.unit_id)
        if old:
            provider, model = old[1].split(":", 1)
            jobs.append((spec, u, provider, model, old[0]))
        else:
            provider, model = gens[fresh % len(gens)] if gens else (None, None)
            jobs.append((spec, u, provider, model, bm.pick_mode(u, fresh, modes)))
            fresh += 1

    def generate_one(job):
        spec, u, provider, model, mode = job
        if provider is None:
            return None
        name = f"{provider}:{bm.split_model_url(model)[0]}"
        code = cache.get(u.unit_id, mode, name)
        if code is None:
            try:
                code = bm.extract_code(bm.generate(bm.prompt_for(u, mode), provider, model,
                                                   temperature=args.temperature, max_tokens=args.max_tokens))
            except Exception as e:  # keep going; the failure is logged
                print(f"generation failed for {u.unit_id}: {e}", file=sys.stderr, flush=True)
                return None
            cache.put(u.unit_id, mode, name, code)
        return code

    print(f"{len(jobs)} human units, {fresh} need a new counterpart", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        codes = []
        for n, code in enumerate(pool.map(generate_one, jobs), 1):
            codes.append(code)
            if n % 25 == 0:
                print(f"generated {n}/{len(jobs)}", flush=True)

    rows = []
    for (spec, u, provider, model, mode), code in zip(jobs, codes):
        rows.append({**u.as_row(), "label": 0, "source": spec, "group": u.unit_id,
                     "generator": "human", "mode": "human"})
        if not code or not code.strip():
            continue
        if u.kind != "function":  # (no windows are chosen any more; kept so a window run stays comparable)
            code = bm.match_window(code, u.text)
        rows.append({"unit_id": u.unit_id + f"_{mode}", "path": u.path, "language": u.language,
                     "kind": u.kind, "start": 0, "end": 0,
                     "sloc": sum(1 for l in code.splitlines() if l.strip()),
                     "is_test": u.is_test, "text": code, "label": 1, "source": spec,
                     "group": u.unit_id, "generator": f"{provider}:{bm.split_model_url(model)[0]}", "mode": mode})
    # shape matching, then the split by repository: a repository's style never sits on both sides; counterparts follow
    # their source unit. The leak check is run before and after matching and both numbers are kept.
    def split_and_check(kept):
        weight, py = {}, {}
        for r in kept:
            if r["label"] == 0:
                weight[r["source"]] = weight.get(r["source"], 0) + 1
                py[r["source"]] = py.get(r["source"], 0) + (r["language"] == "python")
        which = bm.split_repos(weight, seed=args.seed, first=py)
        kept = [{**r, "split": which[r["source"]]} for r in kept]
        return kept, which, bm.leak_check(kept, limit=args.leak_limit, seed=args.seed)

    # the caliper grid: what the leak check gives at several calipers (the choice of 0.3 was made after seeing it)
    grid = []
    for cal in (1.0, 0.5, 0.4, 0.3, 0.2):
        kept_c, info = bm.shape_match(rows, caliper=cal, seed=args.seed)
        chk = split_and_check(kept_c)[2]
        grid.append({"caliper": cal, "pairs": info["pairs_after"], "test_auroc": chk["test_auroc"], "n_test": chk["n_test"]})
    pd.DataFrame(grid).to_csv(RESULTS / "ai_leak_calipers.csv", index=False, float_format="%.4f")
    if args.leak_grid_only:
        print(pd.DataFrame(grid).to_string(index=False))
        return
    probe = bm.split_repos({r["source"]: 1 for r in rows}, seed=args.seed)
    before = bm.leak_check([{**r, "split": probe[r["source"]]} for r in rows], limit=args.leak_limit, seed=args.seed)
    rows, match = bm.shape_match(rows, caliper=args.caliper, seed=args.seed)
    rows, which, check = split_and_check(rows)
    print("leak check before matching (probe split):", before, flush=True)
    print("shape matching:", match, flush=True)
    print("leak check after matching (shape-only classifier, test AUROC):", check, flush=True)
    AI.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{**before, "stage": "whole functions, before shape matching"},
                  {**check, "stage": "after shape matching (the benchmark used)", **match}]).to_csv(RESULTS / "ai_leak_check.csv", index=False)
    if not check["ok"] and not args.allow_leak:
        raise SystemExit("leak check failed: a shape-only classifier separates the labels; benchmark not written")
    bm.write_jsonl(rows, BENCH)
    print(f"wrote {BENCH} ({sum(r['label'] for r in rows)} AI, "
          f"{sum(1 - r['label'] for r in rows)} human; repos per split "
          f"{ {k: sum(1 for v in which.values() if v == k) for k in ('train', 'val', 'test')} })")


# ---------------------------------------------------------------- wild
AIDEV = ROOT / "data" / "external" / "aidev"


def cmd_wild(args):
    """Real AI-written units from the AIDev dataset (see ai_detect/wild.py) -> data/ai/wild.jsonl.gz."""
    import pyarrow.parquet as pq
    from ai_detect import wild as wd
    pr = pd.read_parquet(AIDEV / "pull_request.parquet", columns=["id", "agent", "repo_id"])
    repo = pd.read_parquet(AIDEV / "repository.parquet", columns=["id", "license", "full_name"])
    pr = pr[pr.agent.isin(wd.AGENT_AUTHORS)].merge(repo, left_on="repo_id", right_on="id", suffixes=("", "_r"))
    pr = pr[pr.license.isin(wd.PERMISSIVE)]
    cm = pd.read_parquet(AIDEV / "pr_commits.parquet", columns=["sha", "pr_id", "author"])
    cm = cm.merge(pr[["id", "agent", "repo_id", "full_name"]], left_on="pr_id", right_on="id")
    cm = cm[cm.author == cm.agent.map(wd.AGENT_AUTHORS)].drop_duplicates("sha")
    cm = cm.sample(frac=1.0, random_state=args.seed)
    # at most 8 commits per repository, then a pool of commits per agent
    cm = cm.groupby("repo_id").head(8).groupby("agent").head(args.commits_per_agent)
    meta = cm.set_index("sha")[["pr_id", "agent", "full_name"]].to_dict("index")
    print(f"{len(meta)} candidate commits", cm.agent.value_counts().to_dict(), flush=True)

    units = {}  # sha -> [Unit]
    pf = pq.ParquetFile(AIDEV / "pr_commit_details.parquet")
    for batch in pf.iter_batches(batch_size=20000, columns=["sha", "filename", "patch"]):
        df = batch.to_pandas()
        df = df[df.sha.isin(meta)]
        for sha, fn, patch in zip(df.sha, df.filename, df.patch):
            units.setdefault(sha, []).extend(wd.patch_units(fn, patch))
    rows = []
    for agent in wd.AGENT_AUTHORS:
        by_commit = {s: us for s, us in units.items() if us and meta[s]["agent"] == agent}
        for sha, u in wd.sample_per_group(by_commit, args.per_commit, args.per_agent, seed=args.seed):
            rows.append({**u.as_row(), "label": 1, "source": f"aidev:{agent}", "group": f"pr{meta[sha]['pr_id']}",
                         "generator": agent, "mode": "wild"})
    splits = bm.split_groups([r["group"] for r in rows], seed=args.seed)
    for r, s in zip(rows, splits):
        r["split"] = s
    AI.mkdir(parents=True, exist_ok=True)
    bm.write_jsonl(rows, AI / "wild.jsonl.gz")
    w = pd.DataFrame(rows)
    summary = w.groupby(["generator", "language"]).agg(units=("unit_id", "size"), prs=("group", "nunique"),
                                                      sloc=("sloc", "sum")).reset_index()
    summary.to_csv(RESULTS / "ai_wild_selection.csv", index=False)
    print(summary.to_string(index=False))


# ---------------------------------------------------------------- sample
def draw_sample(units, traced, cap, seed=0):
    """Which student units get scored: up to `cap` random non-test units per repository
    (in_random=True; these alone feed the share estimates), plus every traced unit that the
    random draw missed (in_random=False; used only to check detectors on known positives).

    units: DataFrame with unit_id, repo, is_test; traced: {unit_id: traced_share}."""
    rng = np.random.default_rng(seed)
    out = []
    for repo, g in units[~units.is_test].groupby("repo"):
        ids = g.unit_id.to_numpy()
        pick = set(rng.permutation(ids)[:cap])
        for uid in ids:
            share = traced.get(uid, 0.0)
            if uid in pick or share >= 0.5:
                out.append({"unit_id": uid, "repo": repo, "in_random": uid in pick, "traced_share": share})
    return pd.DataFrame(out)


def draw_control(by_repo, bench_rows, per_repo, total, seed=0):
    """Held-out external human units for the false-positive control: never a unit (or a text) that is in the
    benchmark, whichever split it fell into. by_repo: {source: [Unit]}; bench_rows: the benchmark rows."""
    human = [r for r in bench_rows if r["label"] == 0]
    ids = {r["unit_id"] for r in human} | {r["group"] for r in bench_rows}
    texts = {bm.normalize_text(r["text"]) for r in human}
    pool = {r: [u for u in us if not u.is_test and u.sloc >= 5 and u.kind == "function" and u.unit_id not in ids
                and bm.normalize_text(u.text) not in texts] for r, us in by_repo.items()}
    return bm.sample_units(pool, per_repo, total, seed=seed)


def control_overlap(control_rows, bench_rows):
    """How many control units are also benchmark human units (same id or same normalised text); must be 0."""
    human = [r for r in bench_rows if r["label"] == 0]
    ids = {r["unit_id"] for r in human}
    texts = {bm.normalize_text(r["text"]) for r in human}
    return sum(r["unit_id"] in ids or bm.normalize_text(r["text"]) in texts for r in control_rows)


def cmd_sample(args):
    if not args.control_only:
        units = load_units(sampled=False)
        units = units[units.kind == "function"]      # the detectors are built and validated on whole functions
        tf = AI / "traced_units.csv"
        traced = dict(zip(*pd.read_csv(tf)[["unit_id", "traced_share"]].T.values)) if tf.exists() else {}
        s = draw_sample(units, traced, args.cap, seed=args.seed)
        s.to_csv(AI / "sample.csv", index=False)
        print(f"sampled {int(s.in_random.sum())} random + {int((~s.in_random).sum())} traced-only units "
              f"from {s.repo.nunique()} repositories ({len(units)} units in total)")
    # held-out external human units (not in the benchmark): the false-positive control
    if not BENCH.exists():
        raise SystemExit("build the benchmark first: the control must exclude its units")
    bench_rows = bm.read_jsonl(BENCH)
    chosen = draw_control(collect_human_units(ROOT / "config" / "ai_human_repos.txt"), bench_rows,
                          args.control_per_repo, args.control_total, seed=args.seed)
    rows = [{**u.as_row(), "label": 0, "source": spec, "group": u.unit_id, "generator": "human",
             "mode": "control"} for spec, u in chosen]
    assert control_overlap(rows, bench_rows) == 0
    bm.write_jsonl(rows, AI / "control.jsonl.gz")
    print(f"control: {len(rows)} external pre-2022 human units from {len({r['source'] for r in rows})} repositories")


# ---------------------------------------------------------------- traced
def cmd_traced(args):
    shas = inventory()
    out = []
    for org, repo, year in read_selection():
        f = unit_file(year, repo)
        path = repo_dir(year, repo)
        if not f.exists() or not path.exists():
            continue
        tr = traced_commits(path, shas[(org, repo)])
        if not tr:
            continue
        us = [Unit(**{k: r[k] for k in Unit.__dataclass_fields__}) for r in bm.read_jsonl(f)]
        shares = label_units(path, shas[(org, repo)], us, tr)
        out += [{"cohort_year": year, "repo": repo, "unit_id": k, "traced_share": v}
                for k, v in shares.items()]
        print(f"{repo}: {len(tr)} traced commits, {sum(v >= 0.5 for v in shares.values())} traced units")
    pd.DataFrame(out).to_csv(AI / "traced_units.csv", index=False)


# ---------------------------------------------------------------- score
def _score_frame(name, df, args, cache={}, set_name=None):
    texts, langs = [bm.normalize_text(x) for x in df.text], df.language.tolist()
    if name == "stylometric":
        import pickle
        model = AI / "stylometric.pkl"
        if not model.exists():
            from ai_detect.stylometric import StylometricDetector
            b = pd.DataFrame(bm.read_jsonl(BENCH))
            tr = b[b.split == "train"]
            det = StylometricDetector().fit([bm.normalize_text(x) for x in tr.text], tr.language.tolist(),
                                            tr.label.to_numpy())
            model.write_bytes(pickle.dumps(det))
        det = pickle.loads(model.read_bytes())
        return pd.DataFrame({"stylometric": det.score(texts, langs)})
    if name == "zeroshot":
        from ai_detect.zero_shot import CausalLM, ZeroShotSuite
        if "zs" not in cache:
            obs = CausalLM(name=args.observer)
            perf = CausalLM(name=args.performer) if args.performer else None
            cache["zs"] = ZeroShotSuite(obs, perf, n_perturb=args.n_perturb)
        return pd.DataFrame([cache["zs"].score(t) for t in texts])
    if name == "droid":
        from ai_detect.supervised import DroidDetect
        if "droid" not in cache:
            cache["droid"] = DroidDetect(args.droid_model)
        p_ai, logit, emb = cache["droid"].features(texts, batch_size=1)
        FEATURES.mkdir(parents=True, exist_ok=True)
        np.save(FEATURES / f"droid_emb__{set_name}.npy", emb.astype(np.float32))  # row-aligned with the scores
        return pd.DataFrame({"droid": p_ai, "droid_logit": logit})
    if name == "finetuned":
        from ai_detect.supervised import FineTunedClassifier
        mdir = AI / "finetuned"
        if "ft" not in cache:
            if mdir.exists():
                cache["ft"] = FineTunedClassifier(base=str(mdir))
            else:
                b = pd.DataFrame(bm.read_jsonl(BENCH))
                tr = b[b.split == "train"]
                cache["ft"] = FineTunedClassifier(base=args.finetune_base).fit(
                    [bm.normalize_text(x) for x in tr.text], tr.label.to_numpy(), epochs=args.epochs)
                cache["ft"].save(mdir)
        return pd.DataFrame({"finetuned": cache["ft"].score(texts)})
    raise ValueError(name)


def score_sets(benchmark_only=False):
    sets = {}
    for name, f in (("benchmark", BENCH), ("wild", AI / "wild.jsonl.gz"), ("control", AI / "control.jsonl.gz"),
                    ("public_ai", AI / "public_ai.jsonl.gz"), ("oos_human", AI / "oos_human.jsonl.gz")):
        if f.exists():
            sets[name] = pd.DataFrame(bm.read_jsonl(f))
    if not benchmark_only:
        sets["repos"] = load_units()
    return sets


def cmd_score(args):
    SCORES.mkdir(parents=True, exist_ok=True)
    sets = score_sets(args.benchmark_only)
    if args.sets:
        sets = {k: v for k, v in sets.items() if k in args.sets.split(",")}
    for name in args.detectors.split(","):
        for set_name, df in sets.items():
            if df.empty:
                continue
            out = SCORES / f"{name}__{set_name}.csv"
            if out.exists() and not args.force:
                print(f"{out.name} exists, skipping (use --force)")
                continue
            t0 = time.time()
            s = _score_frame(name, df, args, set_name=set_name)
            s.insert(0, "unit_id", df.unit_id.to_numpy())
            s.to_csv(out, index=False)
            print(f"wrote {out.name} ({len(s)} units, {time.time() - t0:.0f} s)", flush=True)


def merged_scores(set_name):
    # unit_id is a content hash, so repeated ids carry identical text and identical scores; keep one row
    # or the outer merge below multiplies them (2 copies in each of 3 files -> 8 rows)
    frames = [pd.read_csv(f).drop_duplicates("unit_id") for f in sorted(SCORES.glob(f"*__{set_name}.csv"))]
    if not frames:
        raise SystemExit(f"no scores for {set_name}; run `score` first")
    out = frames[0]
    for f in frames[1:]:
        out = out.merge(f, on="unit_id", how="outer")
    return out


# ---------------------------------------------------------------- validate
def add_derived(df, ref):
    """avg_bino_droid: the simple average of the z-scored Binoculars and DroidDetect scores (z-scores from `ref`, the
    benchmark training rows), the naive way to combine the two sources BinoDroid learns from."""
    df = df.copy()
    if "binoculars" in df and "droid" in df:
        z = lambda c: (df[c] - ref[c].mean()) / ref[c].std()
        df["avg_bino_droid"] = (z("binoculars") + z("droid")) / 2
    return df


def load_scored(set_name, rows, ref):
    return add_derived(rows.merge(merged_scores(set_name), on="unit_id"), ref)


def real_ai_and_control(ens, dets, test, thresholds, ref, n_boot):
    """Rows for the two extra checks: real AI (AIDev) caught at the benchmark thresholds, and the
    false-positive rate on held-out external human code."""
    rows = []
    wf, cf = AI / "wild.jsonl.gz", AI / "control.jsonl.gz"
    if wf.exists() and list(SCORES.glob("*__wild.csv")):
        w = load_scored("wild", pd.DataFrame(bm.read_jsonl(wf)), ref)
        w["ensemble"] = ens.predict_proba(w)
        humans = test[test.label == 0]
        for d in dets + ["ensemble"]:
            thr = thresholds[d]
            both = pd.concat([humans[["group", "label", d]], w[["group", "label", d]]])
            for name, part in [("real AI (AIDev) vs test human", both)] + \
                    [(f"real AI: {g}", pd.concat([humans[["group", "label", d]],
                                                  w[w.generator == g][["group", "label", d]]]))
                     for g in sorted(w.generator.unique())]:
                r = ev.bootstrap(part.label, part[d], groups=part.group, thr=thr, n_boot=n_boot)
                rows.append({"detector": d, "subset": name, **r})
    if cf.exists() and list(SCORES.glob("*__control.csv")):
        c = load_scored("control", pd.DataFrame(bm.read_jsonl(cf)), ref)
        c["ensemble"] = ens.predict_proba(c)
        for d in dets + ["ensemble"]:
            r = ev.flag_rate(c[d], thresholds[d], groups=c.source, n_boot=n_boot)
            rows.append({"detector": d, "subset": "external human control (false-positive rate)",
                         "n": r["n"], "fpr": r["rate"], "fpr_lo": r["lo"], "fpr_hi": r["hi"]})
    return rows


def supplementary(acc, b, test, ens, dets, thresholds, ref, traced_df, n_boot):
    """Supplementary (not gating) checks SC1 to SC6 of docs/ai_detection.md. Reported next to the gate, never instead of it."""
    rows = []

    def add(check, d, subset, **kw):
        rows.append({"check": check, "detector": d, "subset": subset, **kw})

    names = dets + ["ensemble"]
    # SC1 traced vs rest, clustered by repository: units, repositories, per-repository AUROC
    if traced_df is not None:
        for d in names:
            per = {r: ev.roc_auc(g.label, g[d]) for r, g in traced_df.groupby("repo") if g.label.nunique() == 2}
            tr = acc[(acc.detector == d) & (acc.subset == "in-repo traced vs rest")].iloc[0]
            add("SC1", d, "traced vs rest, repository bootstrap", n=int(tr.n), n_pos=int(tr.n_ai),
                n_repos=int(traced_df.repo.nunique()), auroc=tr.auroc, lo=tr.auroc_lo, hi=tr.auroc_hi,
                note="per-repository AUROC: " + ", ".join(f"{v:.2f}" for v in per.values()) + "; underpowered")
    # SC2 labelled public AUROC: AIDev and trace-labelled public functions against pre-2022 control humans
    cf = AI / "control.jsonl.gz"
    if cf.exists() and list(SCORES.glob("*__control.csv")):
        c = load_scored("control", pd.DataFrame(bm.read_jsonl(cf)), ref)
        c["ensemble"] = ens.predict_proba(c)
        for set_name, file, label in (("wild", AI / "wild.jsonl.gz", "AIDev agent code"),
                                      ("public_ai", AI / "public_ai.jsonl.gz", "trace-labelled public functions")):
            if not file.exists() or not list(SCORES.glob(f"*__{set_name}.csv")):
                continue
            pos = load_scored(set_name, pd.DataFrame(bm.read_jsonl(file)), ref)
            pos["ensemble"] = ens.predict_proba(pos)
            for d in names:
                part = pd.concat([c[["source", "label", d]].rename(columns={"source": "group"}),
                                  pos[["source", "label", d]].rename(columns={"source": "group"})])
                r = ev.bootstrap(part.label, part[d], groups=part.group, thr=thresholds[d], n_boot=n_boot)
                small = len(pos) < 30
                add("SC2", d, f"{label} vs control humans", n=r["n"], n_pos=r["n_ai"], n_repos=int(pos.source.nunique()),
                    auroc=r["auroc"], lo=np.nan if small else r["auroc_lo"], hi=np.nan if small else r["auroc_hi"],
                    tpr=r["tpr_at_5pct_fpr"], tpr_lo=np.nan if small else r["tpr_at_5pct_fpr_lo"],
                    tpr_hi=np.nan if small else r["tpr_at_5pct_fpr_hi"],
                    note="point estimate only (fewer than 30 positives)" if small else "")
        # SC3 known-human false-positive rate per language and per repository. In-distribution: the benchmark used these
        # repositories (the benchmark humans of every split and the disjoint control); out-of-sample: new repositories
        oosf = AI / "oos_human.jsonl.gz"
        parts = [b[b.label == 0].assign(origin="in-distribution")[["source", "language", "origin"] + names],
                 c.assign(origin="in-distribution")[["source", "language", "origin"] + names]]
        if oosf.exists() and list(SCORES.glob("*__oos_human.csv")):
            o = load_scored("oos_human", pd.DataFrame(bm.read_jsonl(oosf)), ref)
            o["ensemble"] = ens.predict_proba(o)
            parts.append(o.assign(origin="out-of-sample")[["source", "language", "origin"] + names])
        hum = pd.concat(parts)
        for d in ("binodroid", "droid", "binoculars", "stylometric", "ensemble"):
            if d not in hum:
                continue
            for origin, og in hum.groupby("origin"):
                for lang, g in og.groupby("language"):
                    r = ev.flag_rate(g[d], thresholds[d], groups=g.source, n_boot=n_boot)
                    add("SC3", d, f"{origin}, language={lang}", n=r["n"], n_repos=int(g.source.nunique()),
                        fpr=r["rate"], lo=r["lo"], hi=r["hi"])
                r = ev.flag_rate(og[d], thresholds[d], groups=og.source, n_boot=n_boot)
                add("SC3", d, f"{origin}, all languages", n=r["n"], n_repos=int(og.source.nunique()), fpr=r["rate"], lo=r["lo"], hi=r["hi"])
                for repo, g in og.groupby("source"):
                    flag = (g[d].astype(float) >= thresholds[d]).to_numpy()
                    add("SC3", d, f"{origin}, repo={repo}", n=len(g), n_repos=1, fpr=float(flag.mean()))
        # SC4 control false-positive rate (also in ai_detector_accuracy.csv)
        for d in names:
            r = ev.flag_rate(c[d], thresholds[d], groups=c.source, n_boot=n_boot)
            add("SC4", d, "disjoint control set", n=r["n"], n_repos=int(c.source.nunique()), fpr=r["rate"], lo=r["lo"], hi=r["hi"])
    # SC5 per generator and SC6 Python-only come straight from the benchmark test table
    for d in names:
        for sub in sorted(s for s in acc.subset.unique() if s.startswith("generator=")):
            r = acc[(acc.detector == d) & (acc.subset == sub)]
            if len(r):
                r = r.iloc[0]
                add("SC5", d, sub, n=int(r.n), n_pos=int(r.n_ai), auroc=r.auroc, lo=r.auroc_lo, hi=r.auroc_hi,
                    tpr=r.tpr_at_5pct_fpr)
        r = acc[(acc.detector == d) & (acc.subset == "lang=python")]
        if len(r):
            r = r.iloc[0]
            add("SC6", d, "Python whole functions, benchmark test", n=int(r.n), n_pos=int(r.n_ai), auroc=r.auroc, lo=r.auroc_lo,
                hi=r.auroc_hi, tpr=r.tpr_at_5pct_fpr, tpr_lo=r.tpr_at_5pct_fpr_lo, tpr_hi=r.tpr_at_5pct_fpr_hi)
    return pd.DataFrame(rows)


def cmd_validate(args):
    cf = AI / "control.jsonl.gz"
    if cf.exists() and control_overlap(bm.read_jsonl(cf), bm.read_jsonl(BENCH)):
        raise SystemExit("the control set overlaps the benchmark; redraw it with `sample --control-only` and rescore")
    b = pd.DataFrame(bm.read_jsonl(BENCH)).merge(merged_scores("benchmark"), on="unit_id")
    ref = b[b.split == "train"]
    b = add_derived(b, ref)
    dets = [d for d in DETECTORS if d in b.columns]
    stack = [d for d in dets if d not in OURS]
    fit = b[b.split.isin(["train", "val"])] if args.fit_on_train else b[b.split == "val"]
    test = b[b.split == "test"]
    # stylometric and BinoDroid were trained on "train"; the stack is fitted on "val"; thresholds are set on "val" humans
    ens = Ensemble(stack, target_fpr=args.target_fpr).fit(fit, fit.label.to_numpy(), groups=fit.group.to_numpy())
    test = test.assign(ensemble=ens.predict_proba(test))
    thresholds = {d: ev.threshold_at_fpr(fit.label, fit[d], args.target_fpr) for d in dets}
    thresholds["ensemble"] = ens.threshold
    rows = []
    for d in dets + ["ensemble"]:
        thr = thresholds[d]
        for subset, part in [("all", test)] + [(f"mode={m}", test[(test["mode"] == m) | (test.label == 0)])
                                                for m in sorted(test["mode"].unique()) if m != "human"] \
                + [(f"lang={l}", test[test.language == l]) for l in sorted(test.language.unique())] \
                + [(f"generator={g}", test[(test.generator == g) | (test.label == 0)])
                   for g in sorted(test.generator.unique()) if g != "human"]:
            if part.label.nunique() < 2:
                continue
            r = ev.bootstrap(part.label, part[d], groups=part.source, thr=thr, n_boot=args.n_boot)
            rows.append({"detector": d, "subset": subset, **r})
    rows += real_ai_and_control(ens, dets, test, thresholds, ref, args.n_boot)
    acc = pd.DataFrame(rows)

    # in-repo check: traced units should score higher than the other sampled units of the same repos
    traced_rows, tdf = {}, None
    u = load_scored("repos", load_units(), ref)
    u = u[u.kind == "function"] if "kind" in u else u
    with_trace = u.groupby("repo").traced_share.transform(lambda s: (s >= 0.5).any())
    u = u[with_trace]
    if len(u) and (u.traced_share >= 0.5).any() and (u.traced_share < 0.5).any():
        u = u.assign(label=(u.traced_share >= 0.5).astype(int))
        u["ensemble"] = ens.predict_proba(u)
        tdf = u
        for d in dets + ["ensemble"]:
            r = ev.bootstrap(u.label, u[d], groups=u.repo, n_boot=args.n_boot)
            traced_rows[d] = r
            acc = pd.concat([acc, pd.DataFrame([{"detector": d, "subset": "in-repo traced vs rest", **r}])])
    acc.to_csv(RESULTS / "ai_detector_accuracy.csv", index=False, float_format="%.4f")

    # validation gate: fixed in advance (docs/ai_detection.md), never loosened afterwards
    allrows = acc[acc.subset == "all"].set_index("detector")
    gate = []
    for d in dets + ["ensemble"]:
        g = ev.gate(allrows.loc[d], traced_rows.get(d))
        gate.append({"detector": d, "auroc": allrows.loc[d, "auroc"], "auroc_lo": allrows.loc[d, "auroc_lo"],
                     "tpr_at_5pct_fpr": allrows.loc[d, "tpr_at_5pct_fpr"],
                     "traced_auroc": traced_rows[d]["auroc"] if d in traced_rows else np.nan,
                     "traced_auroc_lo": traced_rows[d]["auroc_lo"] if d in traced_rows else np.nan, **g})
    gate = pd.DataFrame(gate)
    gate.to_csv(RESULTS / "ai_validation_gate.csv", index=False, float_format="%.4f")
    supplementary(acc, b.assign(ensemble=ens.predict_proba(b)), test, ens, dets, thresholds, ref, tdf, args.n_boot) \
        .to_csv(RESULTS / "ai_supplementary.csv", index=False, float_format="%.4f")
    ev.agreement(test[dets + ["ensemble"]], y=test.label.to_numpy(), fpr=args.target_fpr) \
      .to_csv(RESULTS / "ai_detector_agreement.csv", index=False, float_format="%.3f")
    ens.weights().to_csv(RESULTS / "ai_ensemble_weights.csv", header=["coefficient"])
    ens.save(AI / "ensemble.pkl")
    # rates of the single candidate at its validation threshold, measured on the untouched test split (for the estimate)
    cand = test[CANDIDATE] if CANDIDATE in test else None
    if cand is not None:
        r = ev.rates(test.label, cand, thresholds[CANDIDATE])
        import json
        (AI / "candidate.json").write_text(json.dumps({
            "detector": CANDIDATE, "threshold": thresholds[CANDIDATE], "tpr": r["tpr"], "fpr": r["fpr"],
            "n_pos": int(test.label.sum()), "n_neg": int((1 - test.label).sum()),
            "passed_gate": bool(gate.set_index("detector").loc[CANDIDATE, "passed"])}, indent=2))
    print(gate.round(3).to_string(index=False))
    print(f"stack threshold {ens.threshold:.3f}: TPR {ens.tpr:.3f}, FPR {ens.fpr:.3f}")


# ---------------------------------------------------------------- estimate
def cmd_estimate(args):
    import json
    cand = json.loads((AI / "candidate.json").read_text())
    det, passed = cand["detector"], bool(cand["passed_gate"])
    if not passed and not args.exploratory:
        raise SystemExit(f"{det} did not pass the validation gate (results/ai_validation_gate.csv); "
                         "run with --exploratory to write the estimates labelled as unvalidated")
    ref = pd.DataFrame(bm.read_jsonl(BENCH)).merge(merged_scores("benchmark"), on="unit_id")
    ref = ref[ref.split == "train"]
    u = load_scored("repos", load_units(), ref)
    u = u[(u.kind == "function") & u.in_random & ~u.is_test]       # traced-only extras would bias the share
    u["p_ai"] = u[det]
    u["flag"] = u.p_ai >= cand["threshold"]
    ctrl = load_scored("control", pd.DataFrame(bm.read_jsonl(AI / "control.jsonl.gz")), ref) \
        if (AI / "control.jsonl.gz").exists() else pd.DataFrame()
    if len(ctrl):
        ctrl = ctrl.assign(cohort_year="external pre-2022", repo=ctrl.source)
        ctrl["flag"] = ctrl[det] >= cand["threshold"]
    both = pd.concat([u, ctrl]) if len(ctrl) else u
    label = "validated" if passed else "unvalidated (gate failed)"
    tpr, fpr, n_pos, n_neg = cand["tpr"], cand["fpr"], cand["n_pos"], cand["n_neg"]
    kw = dict(n_boot=args.n_boot)
    per_repo = pv.by_group(both, ["cohort_year", "repo"], tpr, fpr, n_pos, n_neg, **kw)
    per_year = pv.by_group_repos(both, ["cohort_year"], tpr, fpr, n_pos, n_neg, **kw)
    per_lang = pv.by_group_repos(u, ["cohort_year", "language"], tpr, fpr, n_pos, n_neg, **kw)
    for df in (per_repo, per_year, per_lang):
        df["status"] = label
        df["detector"] = det
    per_repo.to_csv(RESULTS / "ai_share_by_repo.csv", index=False, float_format="%.4f")
    per_year.to_csv(RESULTS / "ai_share_by_year.csv", index=False, float_format="%.4f")
    per_lang.to_csv(RESULTS / "ai_share_by_year_language.csv", index=False, float_format="%.4f")
    # year comparison of repository-level shares, same tests as 09_cohort_comparison (students only)
    sr = per_repo[per_repo.cohort_year.isin(YEARS)]
    g = {y: sr.loc[sr.cohort_year == y, "ai_share"].to_numpy(float) for y in YEARS}
    g = {y: v for y, v in g.items() if len(v)}
    h, p = st.kruskal_wallis(g)
    _, z, jp, direction = st.jonckheere([g[y] for y in sorted(g)])
    tests = {"status": label, "detector": det, "kw_H": h, "kw_p": p, "jt_z": z, "jt_p": jp, "jt_direction": direction}
    if 2023 in g and 2025 in g:
        tests["delta_2025_vs_2023"] = st.cliffs_delta(g[2025], g[2023])
    for a, b_, dz, _, padj in st.dunn(g):
        tests[f"dunn_{a}-{b_}_p"] = padj
    pd.DataFrame([tests]).to_csv(RESULTS / "ai_share_tests.csv", index=False, float_format="%.4g")
    # does the estimate agree with the commit traces? (a sanity check, not circular: the detectors never saw trace labels)
    ai = pd.read_csv(RESULTS / "ai_signals.csv")[["cohort_year", "repo", "ai_any_signal", "ai_traced_commits"]]
    chk = sr.merge(ai, on=["cohort_year", "repo"])
    from scipy.stats import spearmanr
    rho = spearmanr(chk.ai_share, chk.ai_traced_commits)
    pd.DataFrame([{"n_repos": len(chk), "spearman_share_vs_traced_commits": rho.statistic, "p": rho.pvalue,
                   "status": label, "detector": det}]).to_csv(RESULTS / "ai_share_vs_traces.csv", index=False, float_format="%.4g")
    print(per_year.to_string(index=False))
    print(tests)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("units")
    p.add_argument("--only")
    p = sub.add_parser("benchmark")
    p.add_argument("--human-repos", default=str(ROOT / "config" / "ai_human_repos.txt"))
    p.add_argument("--generator", action="append", default=[],
                   help="local:model@http://127.0.0.1:PORT/v1, repeatable (loopback servers only)")
    p.add_argument("--modes", default="reimplement,complete,refine")
    p.add_argument("--cap-python", type=int, default=40, help="whole Python functions per repository")
    p.add_argument("--cap-js", type=int, default=20, help="whole JavaScript / TypeScript functions per repository")
    p.add_argument("--leak-limit", type=float, default=0.55)
    p.add_argument("--leak-grid-only", action="store_true", help="write results/ai_leak_calipers.csv and stop (no benchmark written)")
    p.add_argument("--caliper", type=float, default=0.3, help="largest shape-score gap inside a kept human/AI pair")
    p.add_argument("--allow-leak", action="store_true", help="write the benchmark although the leak check failed (never for results)")
    p.add_argument("--max-sloc", type=int, default=120, help="skip longer units (prompt and generation cost)")
    p.add_argument("--max-tokens", type=int, default=1024)
    p.add_argument("--workers", type=int, default=4, help="concurrent generation requests")
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("wild")
    p.add_argument("--commits-per-agent", type=int, default=1500)
    p.add_argument("--per-commit", type=int, default=2)
    p.add_argument("--per-agent", type=int, default=150)
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("sample")
    p.add_argument("--cap", type=int, default=120, help="random student units scored per repository")
    p.add_argument("--control-per-repo", type=int, default=25)
    p.add_argument("--control-total", type=int, default=800)
    p.add_argument("--control-only", action="store_true", help="redraw only the control set (keeps sample.csv)")
    p.add_argument("--seed", type=int, default=0)
    sub.add_parser("traced")
    p = sub.add_parser("score")
    p.add_argument("--detectors", default="stylometric")
    p.add_argument("--observer", default="Qwen/Qwen2.5-Coder-1.5B")
    p.add_argument("--performer", default="Qwen/Qwen2.5-Coder-1.5B-Instruct")
    p.add_argument("--n-perturb", type=int, default=20)
    p.add_argument("--droid-model", default="project-droid/DroidDetect-Large-Binary")
    p.add_argument("--finetune-base", default="microsoft/unixcoder-base")
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--benchmark-only", action="store_true")
    p.add_argument("--sets", help="comma list of benchmark,wild,control,repos (default: all that exist)")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("validate")
    p.add_argument("--target-fpr", type=float, default=0.05)
    p.add_argument("--n-boot", type=int, default=1000)
    p.add_argument("--fit-on-train", action="store_true",
                   help="fit the ensemble on train+val (when the benchmark is small)")
    p = sub.add_parser("estimate")
    p.add_argument("--exploratory", action="store_true",
                   help="write the estimates even though the gate failed, labelled unvalidated")
    p.add_argument("--n-boot", type=int, default=1000)
    args = ap.parse_args()
    {"units": cmd_units, "benchmark": cmd_benchmark, "wild": cmd_wild, "sample": cmd_sample, "traced": cmd_traced, "score": cmd_score,
     "validate": cmd_validate, "estimate": cmd_estimate}[args.cmd](args)


if __name__ == "__main__":
    main()
