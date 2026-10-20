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
BENCH = AI / "benchmark.jsonl.gz"
DETECTORS = ["stylometric", "loglik", "logrank", "entropy", "fast_detectgpt", "binoculars",
             "detectcodegpt", "droid", "finetuned"]
YEARS = [2023, 2024, 2025]


def inventory():
    inv = pd.read_csv(RESULTS / "repo_inventory.csv")
    return dict(zip(zip(inv.org, inv.repo), inv.head_sha))


def unit_file(year, repo):
    return UNITS / f"{year}__{repo}.jsonl.gz"


def load_units():
    rows = []
    for f in sorted(UNITS.glob("*.jsonl.gz")):
        year, repo = f.name[:-len(".jsonl.gz")].split("__", 1)
        for r in bm.read_jsonl(f):
            rows.append({**r, "cohort_year": int(year), "repo": repo})
    return pd.DataFrame(rows)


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


def cmd_benchmark(args):
    """Human units from the repositories listed in --human-repos, then LLM counterparts."""
    from concurrent.futures import ThreadPoolExecutor
    by_repo = collect_human_units(args.human_repos)
    by_repo = {r: [u for u in us if not u.is_test and 5 <= u.sloc <= args.max_sloc]
               for r, us in by_repo.items()}
    chosen = bm.sample_units(by_repo, args.max_per_repo, args.max_human, seed=args.seed)
    gens = [g.split(":", 1) for g in args.generator]
    modes = args.modes.split(",")
    cache = bm.GenerationCache(AI / "generations.jsonl")
    jobs = []  # one per human unit: (index, spec, unit, provider, model, mode)
    for i, (spec, u) in enumerate(chosen):
        provider, model = gens[i % len(gens)] if gens else (None, None)
        jobs.append((i, spec, u, provider, model, bm.pick_mode(u, i, modes)))

    def generate_one(job):
        i, spec, u, provider, model, mode = job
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

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        codes = []
        for n, code in enumerate(pool.map(generate_one, jobs), 1):
            codes.append(code)
            if n % 50 == 0:
                print(f"generated {n}/{len(jobs)}", flush=True)

    rows = []
    for (i, spec, u, provider, model, mode), code in zip(jobs, codes):
        rows.append({**u.as_row(), "label": 0, "source": spec, "group": u.unit_id,
                     "generator": "human", "mode": "human"})
        if not code or not code.strip():
            continue
        rows.append({"unit_id": u.unit_id + f"_{mode}", "path": u.path, "language": u.language,
                     "kind": u.kind, "start": 0, "end": 0,
                     "sloc": sum(1 for l in code.splitlines() if l.strip()),
                     "is_test": u.is_test, "text": code, "label": 1, "source": spec,
                     "group": u.unit_id, "generator": f"{provider}:{bm.split_model_url(model)[0]}", "mode": mode})
    splits = bm.split_groups([r["group"] for r in rows], seed=args.seed)
    for r, s in zip(rows, splits):
        r["split"] = s
    AI.mkdir(parents=True, exist_ok=True)
    bm.write_jsonl(rows, BENCH)
    print(f"wrote {BENCH} ({sum(r['label'] for r in rows)} AI, "
          f"{sum(1 - r['label'] for r in rows)} human)")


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
def _score_frame(name, df, args, cache={}):
    texts, langs = df.text.tolist(), df.language.tolist()
    if name == "stylometric":
        import pickle
        model = AI / "stylometric.pkl"
        if not model.exists():
            from ai_detect.stylometric import StylometricDetector
            b = pd.DataFrame(bm.read_jsonl(BENCH))
            tr = b[b.split == "train"]
            det = StylometricDetector().fit(tr.text.tolist(), tr.language.tolist(), tr.label.to_numpy())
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
        return pd.DataFrame({"droid": cache["droid"].score(texts, batch_size=1)})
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
                    tr.text.tolist(), tr.label.to_numpy(), epochs=args.epochs)
                cache["ft"].save(mdir)
        return pd.DataFrame({"finetuned": cache["ft"].score(texts)})
    raise ValueError(name)


def cmd_score(args):
    SCORES.mkdir(parents=True, exist_ok=True)
    sets = {"benchmark": pd.DataFrame(bm.read_jsonl(BENCH))} if BENCH.exists() else {}
    if not args.benchmark_only:
        sets["repos"] = load_units()
    for name in args.detectors.split(","):
        for set_name, df in sets.items():
            if df.empty:
                continue
            out = SCORES / f"{name}__{set_name}.csv"
            if out.exists() and not args.force:
                print(f"{out.name} exists, skipping (use --force)")
                continue
            s = _score_frame(name, df, args)
            s.insert(0, "unit_id", df.unit_id.to_numpy())
            s.to_csv(out, index=False)
            print(f"wrote {out.name} ({len(s)} units)", flush=True)


def merged_scores(set_name):
    frames = [pd.read_csv(f) for f in sorted(SCORES.glob(f"*__{set_name}.csv"))]
    if not frames:
        raise SystemExit(f"no scores for {set_name}; run `score` first")
    out = frames[0]
    for f in frames[1:]:
        out = out.merge(f, on="unit_id", how="outer")
    return out


# ---------------------------------------------------------------- validate
def cmd_validate(args):
    b = pd.DataFrame(bm.read_jsonl(BENCH)).merge(merged_scores("benchmark"), on="unit_id")
    dets = [d for d in DETECTORS if d in b.columns]
    fit = b[b.split.isin(["train", "val"])] if args.fit_on_train else b[b.split == "val"]
    test = b[b.split == "test"]
    # stylometric and finetuned were trained on "train"; the ensemble is fitted on "val"
    ens = Ensemble(dets, target_fpr=args.target_fpr).fit(fit, fit.label.to_numpy(), groups=fit.group.to_numpy())
    test = test.assign(ensemble=ens.predict_proba(test))
    rows = []
    for d in dets + ["ensemble"]:
        thr = ens.threshold if d == "ensemble" else ev.threshold_at_fpr(fit.label, fit[d], args.target_fpr)
        for subset, part in [("all", test)] + [(f"mode={m}", test[(test["mode"] == m) | (test.label == 0)])
                                                for m in sorted(test["mode"].unique()) if m != "human"] \
                + [(f"lang={l}", test[test.language == l]) for l in sorted(test.language.unique())]:
            if part.label.nunique() < 2:
                continue
            r = ev.bootstrap(part.label, part[d], groups=part.group, thr=thr, n_boot=args.n_boot)
            rows.append({"detector": d, "subset": subset, **r})
    acc = pd.DataFrame(rows)

    # in-repo check: traced units should score higher than the other units of the same repos
    traced = AI / "traced_units.csv"
    if traced.exists():
        u = load_units().merge(merged_scores("repos"), on="unit_id")
        u = u.merge(pd.read_csv(traced)[["unit_id", "traced_share"]], on="unit_id", how="inner")
        u["label"] = (u.traced_share >= 0.5).astype(int)
        u["ensemble"] = ens.predict_proba(u)
        for d in dets + ["ensemble"]:
            if u.label.nunique() == 2:
                rows_ = ev.bootstrap(u.label, u[d], groups=u.repo, n_boot=args.n_boot)
                acc = pd.concat([acc, pd.DataFrame([{"detector": d, "subset": "in-repo traced vs rest", **rows_}])])
    acc.to_csv(RESULTS / "ai_detector_accuracy.csv", index=False, float_format="%.4f")
    ev.agreement(test[dets + ["ensemble"]], y=test.label.to_numpy(), fpr=args.target_fpr) \
      .to_csv(RESULTS / "ai_detector_agreement.csv", index=False, float_format="%.3f")
    ens.weights().to_csv(RESULTS / "ai_ensemble_weights.csv", header=["coefficient"])
    ens.save(AI / "ensemble.pkl")
    print(acc[acc.subset == "all"][["detector", "auroc", "auroc_lo", "auroc_hi", "tpr_at_5pct_fpr",
                                     "thr_f1"]].to_string(index=False))
    print(f"ensemble threshold {ens.threshold:.3f}: TPR {ens.tpr:.3f}, FPR {ens.fpr:.3f}")


# ---------------------------------------------------------------- estimate
def cmd_estimate(args):
    ens = Ensemble.load(AI / "ensemble.pkl")
    u = load_units().merge(merged_scores("repos"), on="unit_id", how="left")
    if not args.include_tests:
        u = u[~u.is_test]
    u["p_ai"] = ens.predict_proba(u)
    u["flag"] = u.p_ai >= ens.threshold
    per_repo = pv.by_group(u, ["cohort_year", "repo"], ens.tpr, ens.fpr, ens.n_pos, ens.n_neg)
    per_year = pv.by_group(u, ["cohort_year"], ens.tpr, ens.fpr, ens.n_pos, ens.n_neg)
    per_lang = pv.by_group(u, ["cohort_year", "language"], ens.tpr, ens.fpr, ens.n_pos, ens.n_neg)
    per_repo.to_csv(RESULTS / "ai_share_by_repo.csv", index=False, float_format="%.4f")
    per_year.to_csv(RESULTS / "ai_share_by_year.csv", index=False, float_format="%.4f")
    per_lang.to_csv(RESULTS / "ai_share_by_year_language.csv", index=False, float_format="%.4f")
    # year comparison of repository-level shares, same tests as 09_cohort_comparison
    g = {y: per_repo.loc[per_repo.cohort_year == y, "ai_share"].to_numpy(float) for y in YEARS}
    g = {y: v for y, v in g.items() if len(v)}
    h, p = st.kruskal_wallis(g)
    _, z, jp, direction = st.jonckheere([g[y] for y in sorted(g)])
    tests = {"kw_H": h, "kw_p": p, "jt_z": z, "jt_p": jp, "jt_direction": direction}
    if 2023 in g and 2025 in g:
        tests["delta_2025_vs_2023"] = st.cliffs_delta(g[2025], g[2023])
    for a, b_, dz, _, padj in st.dunn(g):
        tests[f"dunn_{a}-{b_}_p"] = padj
    pd.DataFrame([tests]).to_csv(RESULTS / "ai_share_tests.csv", index=False, float_format="%.4g")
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
                   help="provider:model, repeatable (anthropic:..., openai:...)")
    p.add_argument("--modes", default="reimplement,complete,refine")
    p.add_argument("--max-human", type=int, default=1500)
    p.add_argument("--max-per-repo", type=int, default=40)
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
    sub.add_parser("traced")
    p = sub.add_parser("score")
    p.add_argument("--detectors", default="stylometric")
    p.add_argument("--observer", default="Qwen/Qwen2.5-Coder-1.5B")
    p.add_argument("--performer", default="Qwen/Qwen2.5-Coder-1.5B-Instruct")
    p.add_argument("--n-perturb", type=int, default=20)
    p.add_argument("--droid-model", default="project-droid/DroidDetect-Base")
    p.add_argument("--finetune-base", default="microsoft/unixcoder-base")
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--benchmark-only", action="store_true")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("validate")
    p.add_argument("--target-fpr", type=float, default=0.05)
    p.add_argument("--n-boot", type=int, default=1000)
    p.add_argument("--fit-on-train", action="store_true",
                   help="fit the ensemble on train+val (when the benchmark is small)")
    p = sub.add_parser("estimate")
    p.add_argument("--include-tests", action="store_true")
    args = ap.parse_args()
    {"units": cmd_units, "benchmark": cmd_benchmark, "wild": cmd_wild, "traced": cmd_traced, "score": cmd_score,
     "validate": cmd_validate, "estimate": cmd_estimate}[args.cmd](args)


if __name__ == "__main__":
    main()
