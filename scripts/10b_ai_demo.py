"""Demo: the estimated AI share of one repository, from the saved detector scores (a few seconds).

    python scripts/10b_ai_demo.py R25-07

The repository is named only by its pseudonymous code (config/repo_codes.csv links code and name; the
name is never printed). Same method as `10_ai_detect.py estimate`: BinoDroid flags functions above its
5%-false-positive threshold, the flagged share of lines is corrected with the Rogan-Gladen estimator, and the
interval includes the uncertainty in the detection rates. The result carries the validation-gate status, so a
failed gate is always visible.
"""
import argparse
import importlib

import pandas as pd

from ai_detect import prevalence as pv
import json
from common import RESULTS, ROOT

ai = importlib.import_module("10_ai_detect")


def repo_estimate(code, n_boot=500):
    codes = pd.read_csv(ROOT / "config" / "repo_codes.csv").set_index("code")
    if code not in codes.index:
        raise SystemExit(f"unknown repository code {code!r} (codes look like R25-07)")
    year, repo = int(codes.loc[code, "cohort_year"]), codes.loc[code, "repo"]
    cand = json.loads((ai.AI / "candidate.json").read_text())
    det = cand["detector"]
    ref = pd.DataFrame(ai.bm.read_jsonl(ai.BENCH)).merge(ai.merged_scores("benchmark"), on="unit_id")
    u = ai.load_scored("repos", ai.load_units(), ref[ref.split == "train"])
    u = u[(u.cohort_year == year) & (u.repo == repo) & u.in_random & ~u.is_test & (u.kind == "function")].copy()
    if u.empty:
        raise SystemExit(f"{code}: no sampled units")
    u["flag"] = u[det] >= cand["threshold"]
    res = pv.by_group(u, ["cohort_year"], cand["tpr"], cand["fpr"], cand["n_pos"], cand["n_neg"], n_boot=n_boot).iloc[0]
    gate = pd.read_csv(RESULTS / "ai_validation_gate.csv").set_index("detector").loc[det]
    sig = pd.read_csv(RESULTS / "ai_signals.csv")
    sig = sig[(sig.cohort_year == year) & (sig.repo == repo)].iloc[0]
    return {"code": code, "year": year, "units": int(res.units), "sloc": int(res.sloc), "flagged_share": res.flagged_share,
            "ai_share": res.ai_share, "lo": res.lo, "hi": res.hi, "traced_commits": int(sig.ai_traced_commits),
            "gate_passed": bool(gate.passed), "tpr": cand["tpr"], "fpr": cand["fpr"], "detector": det}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("code", help="repository code, for example R25-07")
    ap.add_argument("--n-boot", type=int, default=500)
    a = ap.parse_args()
    r = repo_estimate(a.code, a.n_boot)
    status = "validated" if r["gate_passed"] else "UNVALIDATED (the validation gate failed)"
    print(f"{r['code']} ({r['year']}): {r['units']} sampled units, {r['sloc']:,} lines")
    print(f"  flagged by {r['detector']}:  {100 * r['flagged_share']:.1f}% of lines")
    print(f"  corrected for TPR {r['tpr']:.2f} / FPR {r['fpr']:.2f}: {100 * r['ai_share']:.1f}% "
          f"(95% interval {100 * r['lo']:.1f}% to {100 * r['hi']:.1f}%)")
    print(f"  AI-traced commits in the repository: {r['traced_commits']}")
    print(f"  status: {status}")


if __name__ == "__main__":
    main()
