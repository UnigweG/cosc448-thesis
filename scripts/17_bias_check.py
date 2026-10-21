"""Is the candidate detector biased towards (or against) our repositories?

BinoDroid is built and thresholded on public pre-2022 code, never on COSC 499 code. If it also flags student code from 2023
(a year with little agent use) far more often than public human code of the same language, part of what it flags in later years
would be course style, not AI. This script compares, per language, the share of units above the benchmark-validation threshold
and the median score between groups of code:

  public pre-2022, in-distribution   benchmark human units (the benchmark's own repositories) and the disjoint control set
  public pre-2022, out-of-sample     repositories the benchmark never used (data/ai/oos_human.jsonl.gz, if present)
  student cohorts 2023, 2024, 2025   random non-test function units
  public trace-labelled AI           functions from public repositories whose commits declare AI authorship (positives)

Intervals resample repositories. Differences are descriptive; the 2023 cohort is not a clean human baseline (it began in
September 2023, after ChatGPT), so a higher flagged share there is a bias indicator, not proof of bias.

    results/ai_bias_check.csv
    python scripts/17_bias_check.py [--detector binodroid]
"""
import argparse
import json

import numpy as np
import pandas as pd
from scipy import stats

import importlib.util
from pathlib import Path

from ai_detect import benchmark as bm
from ai_detect import evaluate as ev
from common import RESULTS, ROOT

AI = ROOT / "data" / "ai"


def _ai10():
    spec = importlib.util.spec_from_file_location("ai10", Path(__file__).parent / "10_ai_detect.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def groups(ai10, det):
    ref = pd.DataFrame(bm.read_jsonl(ai10.BENCH)).merge(ai10.merged_scores("benchmark"), on="unit_id")
    b = ai10.add_derived(ref, ref[ref.split == "train"])
    ref = ref[ref.split == "train"]
    out = {}
    out["public pre-2022, benchmark repositories (train/val/test humans)"] = b[b.label == 0].assign(repo=b.source)
    ctrl = pd.DataFrame(bm.read_jsonl(AI / "control.jsonl.gz"))
    out["public pre-2022, control (same repositories, other functions)"] = ai10.load_scored("control", ctrl, ref).assign(repo=lambda d: d.source)
    for name, file, label in (("oos_human", "oos_human.jsonl.gz", "public pre-2022, out-of-sample repositories"),
                              ("public_ai", "public_ai.jsonl.gz", "public AI (trace-labelled, positives)")):
        if (AI / file).exists() and list((ai10.SCORES).glob(f"*__{name}.csv")):
            d = pd.DataFrame(bm.read_jsonl(AI / file))
            out[label] = ai10.load_scored(name, d, ref).assign(repo=lambda x: x.source)
    u = ai10.load_scored("repos", ai10.load_units(), ref)
    u = u[(u.kind == "function") & u.in_random & ~u.is_test]
    for y in (2023, 2024, 2025):
        out[f"student {y}"] = u[u.cohort_year == y]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--n-boot", type=int, default=1000)
    args = ap.parse_args()
    cand = json.loads((AI / "candidate.json").read_text())
    det, thr = cand["detector"], cand["threshold"]
    ai10 = _ai10()
    g = groups(ai10, det)
    rows = []
    for name, df in g.items():
        for lang in ["all"] + sorted(df.language.unique()):
            part = df if lang == "all" else df[df.language == lang]
            if len(part) < 20:
                continue
            r = ev.flag_rate(part[det], thr, groups=part.repo, n_boot=args.n_boot)
            rows.append({"group": name, "language": lang, "detector": det, "units": r["n"], "repositories": int(part.repo.nunique()),
                         "flagged_share": r["rate"], "lo": r["lo"], "hi": r["hi"], "median_score": float(part[det].median())})
    out = pd.DataFrame(rows)
    # student 2023 against out-of-sample public human code, per language: rank-based, descriptive
    oos = "public pre-2022, out-of-sample repositories"
    ref = oos if oos in g else "public pre-2022, benchmark repositories (train/val/test humans)"
    diffs = []
    for lang in ("python", "javascript", "typescript"):
        a = g["student 2023"][g["student 2023"].language == lang][det].dropna()
        b = g[ref][g[ref].language == lang][det].dropna()
        if len(a) > 20 and len(b) > 20:
            diffs.append({"group": f"student 2023 vs {ref}", "language": lang, "detector": det, "units": len(a) + len(b),
                          "cliffs_delta": 2 * stats.mannwhitneyu(a, b).statistic / (len(a) * len(b)) - 1,
                          "mannwhitney_p": stats.mannwhitneyu(a, b).pvalue})
    out = pd.concat([out, pd.DataFrame(diffs)], ignore_index=True)
    out.to_csv(RESULTS / "ai_bias_check.csv", index=False, float_format="%.4f")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
