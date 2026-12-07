"""Recompute headline numbers from raw sources, not from the pipeline's result files.

The number checker (12_check_report_numbers.py) compares the Word report with results/*.csv, which the same pipeline wrote, so
it cannot catch a wrong CSV. This script recomputes numbers a second way and compares them with results/*.csv:

  - from the live SonarQube server (measures and issue facets read again over the API): lines of code, bugs, vulnerabilities and dead
    code per year, and the pre-2022 repositories' size
  - from the saved GitHub data (data/github/*/*/prs.json) with separate code: pull requests and the median time to merge per year
  - from the git clones with `git log`: commits with an AI co-author trailer
  - from the raw detector score files with scikit-learn: benchmark test AUROC, false-positive rate on the control, positives counts

    python scripts/18_independent_check.py        -> results/independent_check.csv, exit 1 if any check fails
"""
import json
import re
import statistics
import subprocess
import sys
from datetime import datetime

import numpy as np
import pandas as pd

from common import RESULTS, ROOT, project_key, read_selection, repo_dir, sonar_get, sonar_session

YEARS = (2023, 2024, 2025)
rows = []


def check(what, mine, theirs, tol=0.0):
    ok = bool(np.isclose(mine, theirs, rtol=tol, atol=1e-9 if tol == 0 else 0))
    rows.append({"check": what, "independent": float(mine), "pipeline": float(theirs), "ok": ok})


def sonar_checks():
    s = sonar_session()
    part = pd.read_csv(ROOT / "config" / "partial_analysis.csv")
    skip = set(zip(part.org, part.repo))
    per = {y: {"ncloc": [], "bugs_kloc": [], "vulns_kloc": [], "dead": 0} for y in YEARS}
    dead_rules = pd.read_csv(ROOT / "config" / "dead_code_rules.csv", dtype=str)
    headline = dead_rules[dead_rules.headline.str.lower() == "yes"].rule_key.tolist()
    for org, repo, year in read_selection():
        if (org, repo) in skip:
            continue
        key = project_key(year, repo)
        comp = sonar_get(s, "/api/measures/component", component=key, metricKeys="ncloc,bugs,vulnerabilities")["component"]
        m = {x["metric"]: float(x["value"]) for x in comp["measures"]}
        per[year]["ncloc"].append(m["ncloc"])
        per[year]["bugs_kloc"].append(m["bugs"] / (m["ncloc"] / 1000))
        per[year]["vulns_kloc"].append(m["vulnerabilities"] / (m["ncloc"] / 1000))
        f = sonar_get(s, "/api/issues/search", componentKeys=key, ps=1, issueStatuses="OPEN,CONFIRMED", rules=",".join(headline),
                      facets="rules")
        # the rules facet ignores the rules filter, so keep only the headline dead-code rules
        per[year]["dead"] += sum(v["count"] for x in f.get("facets", []) if x["property"] == "rules" for v in x["values"]
                                 if v["val"] in set(headline))
    summ = pd.read_csv(RESULTS / "cohort_summary.csv")
    tests = pd.read_csv(RESULTS / "cohort_tests.csv").set_index("metric")
    totals = pd.read_csv(RESULTS / "cohort_rate_models.csv").set_index("metric")
    for y in YEARS:
        row = lambda m: summ[(summ.metric == m) & (summ.year == y)].iloc[0]
        check(f"median ncloc {y} (server vs cohort_summary)", statistics.median(per[y]["ncloc"]), row("sq_ncloc")["median"])
        check(f"total ncloc {y}", sum(per[y]["ncloc"]), row("sq_ncloc")["total"])
        check(f"median bugs per KLOC {y}", statistics.median(per[y]["bugs_kloc"]), tests.loc["bugs_per_kloc", f"median_{y}"], 1e-4)
        check(f"median vulnerabilities per KLOC {y}", statistics.median(per[y]["vulns_kloc"]), tests.loc["vulns_per_kloc", f"median_{y}"], 1e-4)
        check(f"dead-code issues {y} (server vs dead_code.csv)", per[y]["dead"], totals.loc["dead_total", f"total_{y}"])
    # pre-2022 repositories: size from the server
    pre = pd.read_csv(RESULTS / "preai_baseline.csv")
    pre = pre[pre.scan_ok]
    sizes = []
    for k in pre.project_key:
        comp = sonar_get(s, "/api/measures/component", component=k, metricKeys="ncloc")["component"]
        sizes.append(float(comp["measures"][0]["value"]))
    lang = pd.read_csv(RESULTS / "preai_languages.csv").set_index("group")
    check("pre-2022 median ncloc (server vs preai_languages)", statistics.median(sizes), lang.loc["pre-2022 public", "median_ncloc"])
    check("pre-2022 repositories scanned", len(sizes), lang.loc["pre-2022 public", "repositories"])


def ts(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def github_checks():
    inv = pd.read_csv(RESULTS / "repo_inventory.csv").set_index("repo")
    res = pd.read_csv(RESULTS / "results.csv").set_index("repo")
    bot = re.compile(r"\[bot\]|dependabot|github-actions|github-classroom|actions-user|renovate|copilot-swe-agent|^copilot$|cursoragent|^claude$|^codex$", re.I)
    med = {y: [] for y in YEARS}
    for org, repo, year in read_selection():
        path = repo_dir(year, repo)
        snap = int(subprocess.run(["git", "-C", str(path), "show", "-s", "--format=%ct", res.loc[repo, "commit_sha"]],
                                  capture_output=True, text=True).stdout)
        created = ts(inv.loc[repo, "created_at"])
        prs = json.loads((ROOT / "data" / "github" / str(year) / repo / "prs.json").read_text())
        hours = [(ts(p["mergedAt"]) - ts(p["createdAt"])) / 3600 for p in prs
                 if p["author"] and not bot.search(p["author"]["login"]) and p["mergedAt"] and ts(p["mergedAt"]) <= snap
                 and created <= ts(p["createdAt"]) <= snap]
        if hours:
            med[year].append(statistics.median(hours))
    summ = pd.read_csv(RESULTS / "cohort_summary.csv")
    for y in YEARS:
        theirs = summ[(summ.metric == "ttm_median_h") & (summ.year == y)].iloc[0]["median"]
        check(f"median time to merge {y} (own recomputation from prs.json)", statistics.median(med[y]), theirs, 0.02)


def git_checks():
    pat = re.compile(r"^co-authored-by:.*(copilot|claude|codex|cursor|openai|chatgpt|gemini)", re.I | re.M)
    n = 0
    for org, repo, year in read_selection():
        out = subprocess.run(["git", "-C", str(repo_dir(year, repo)), "log", "--all", "--format=%H%x1f%B%x1e"],
                             capture_output=True, text=True, errors="replace").stdout
        n += sum(1 for rec in out.split("\x1e") if pat.search(rec.partition("\x1f")[2]))
    sig = pd.read_csv(RESULTS / "ai_signals.csv")
    check("commits with an AI co-author trailer (git log vs ai_signals)", n, sig.ai_coauthor_commits.sum(), 0.05)
    check("repositories in the study", len(read_selection()), len(sig))


def detector_checks():
    from sklearn.metrics import roc_auc_score, roc_curve
    sys.path.insert(0, str(ROOT / "scripts"))
    from ai_detect import benchmark as bm
    ai = ROOT / "data" / "ai"
    cand = json.loads((ai / "candidate.json").read_text())
    det = cand["detector"]
    b = pd.DataFrame(bm.read_jsonl(ai / "benchmark.jsonl.gz")).merge(pd.read_csv(ai / "scores" / f"{det}__benchmark.csv").drop_duplicates("unit_id"),
                                                                       on="unit_id")
    test, val = b[b.split == "test"], b[b.split == "val"]
    gate = pd.read_csv(RESULTS / "ai_validation_gate.csv").set_index("detector")
    check(f"{det} benchmark test AUROC (sklearn)", roc_auc_score(test.label, test[det]), gate.loc[det, "auroc"], 1e-3)
    fpr, tpr, _ = roc_curve(test.label, test[det])
    check(f"{det} TPR at 5% FPR (sklearn roc_curve, interpolated)", float(np.interp(0.05, fpr, tpr)), gate.loc[det, "tpr_at_5pct_fpr"], 0.15)
    thr = cand["threshold"]
    check(f"{det} FPR on the benchmark test humans at the frozen threshold", float((test[test.label == 0][det] >= thr).mean()), cand["fpr"], 1e-9)
    check(f"{det} TPR on the benchmark test AI at the frozen threshold", float((test[test.label == 1][det] >= thr).mean()), cand["tpr"], 1e-9)
    check("benchmark test pairs", int((test.label == 1).sum()), cand["n_pos"])
    ctrl = pd.DataFrame(bm.read_jsonl(ai / "control.jsonl.gz")).merge(
        pd.read_csv(ai / "scores" / f"{det}__control.csv").drop_duplicates("unit_id"), on="unit_id")
    acc = pd.read_csv(RESULTS / "ai_detector_accuracy.csv")
    fp = acc[(acc.detector == det) & (acc.subset == "external human control (false-positive rate)")].iloc[0].fpr
    check(f"{det} false-positive rate on the control", float((ctrl[det] >= thr).mean()), fp, 1e-3)
    bench_ids = set(b.unit_id)
    check("control units that are also benchmark units", int(ctrl.unit_id.isin(bench_ids).sum()), 0)
    pub = len(bm.read_jsonl(ai / "public_ai.jsonl.gz"))
    supp = pd.read_csv(RESULTS / "ai_supplementary.csv")
    r = supp[(supp.check == "SC2") & (supp.detector == det) & supp.subset.str.contains("public")]
    if len(r):
        check("public trace-labelled positives (jsonl vs supplementary table)", pub, r.iloc[0].n_pos)


def main():
    for f in (sonar_checks, github_checks, git_checks, detector_checks):
        try:
            f()
        except Exception as e:  # a failed recomputation is a failed check, not a crash
            rows.append({"check": f"{f.__name__} raised {type(e).__name__}: {str(e)[:120]}", "independent": np.nan, "pipeline": np.nan, "ok": False})
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS / "independent_check.csv", index=False, float_format="%.6g")
    print(out.to_string(index=False))
    n_bad = int((~out.ok).sum())
    print(f"{len(out) - n_bad}/{len(out)} checks agree")
    sys.exit(1 if n_bad else 0)


if __name__ == "__main__":
    main()
