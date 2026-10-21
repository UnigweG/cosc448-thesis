"""Scan the pre-2022 public repositories with SonarQube, with the same settings as the 2023 to 2025 cohorts.

The repositories are the ones in config/ai_human_repos.txt (public student-style projects, last pushed before June 2022,
so no coding assistant could have touched them). Each is scanned at the head of its clone with the same exclusions, the same
server (26.9) and the same default quality profile as scripts/03_sonar_scan.py, and the same measures are read as in
scripts/04_sonar_export.py and 04c_dead_code.py. Public repository names may appear in the output; student repositories never.

    results/preai_baseline.csv   one row per repository: sq_* measures, issue severity counts, dead-code counts

    python scripts/14_preai_baseline.py [--only owner/repo] [--parallel 3]

The comparison with the cohorts is in scripts/14b_preai_compare.py.
"""
import argparse
import importlib.util
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from common import LOGS, RESULTS, ROOT, git, sonar_get, sonar_session

EXTERNAL = ROOT / "data" / "external" / "human"
SPEC = ROOT / "config" / "ai_human_repos.txt"


def _load(name):
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), Path(__file__).parent / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_specs():
    out = []
    for line in SPEC.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            year, spec = line.split()
            out.append((year, spec))
    return out


def key_for(spec):
    return "cosc448_preai_" + "".join(c if c.isalnum() or c in "-_.:" else "_" for c in spec.replace("/", "__"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", help="owner/repo")
    ap.add_argument("--parallel", type=int, default=3)
    args = ap.parse_args()
    scan, exp, dead = _load("03_sonar_scan.py"), _load("04_sonar_export.py"), _load("04c_dead_code.py")
    session = sonar_session()
    log_dir = LOGS / "sonar_preai"
    log_dir.mkdir(parents=True, exist_ok=True)
    scan.EMPTY_SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    scan.EMPTY_SETTINGS.write_text("")
    items = [(y, s) for y, s in read_specs() if not args.only or s == args.only]
    items = [(y, s) for y, s in items if (EXTERNAL / s.replace("/", "__")).exists()]

    def one(item):
        year, spec = item
        path = EXTERNAL / spec.replace("/", "__")
        key = key_for(spec)
        t0 = time.time()
        rc = scan.run_scanner(path, key, f"preai/{spec}", log_dir / f"{key}.log")
        print(f"{'ok' if rc == 0 else 'failed':6} {spec} ({time.time() - t0:.0f}s)", flush=True)
        return {"created_year": year, "spec": spec, "project_key": key, "scan_ok": rc == 0,
                "head_sha": git(path, "rev-parse", "HEAD")}

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        rows = list(pool.map(one, items))
    print("waiting for SonarQube background tasks...", flush=True)
    scan.wait_for_queue(session)

    avail = exp.available_keys()
    keys = [k for k in exp.KEYS if k in avail]
    rules = dead.load_rules()
    live = rules[rules.rule_key.isin(dead.check_rules(session, rules).query("exists").rule_key)]
    for r in rows:
        if not r["scan_ok"]:
            continue
        key = r["project_key"]
        task = sonar_get(session, "/api/ce/activity", component=key, ps=1)["tasks"]
        if task and task[0]["status"] != "SUCCESS":
            r["scan_ok"] = False
            continue
        comp = sonar_get(session, "/api/measures/component", component=key, metricKeys=",".join(keys))["component"]
        got = {m["metric"]: m.get("value") for m in comp["measures"]}
        r.update({f"sq_{k}": got.get(k) for k in keys})
        r.update(exp.python_totals(exp.file_measures(session, key)))
        facets = exp.issue_facets(session, key)
        r.update(facets)
        r.update(dead.tally(dead.repo_rule_counts(session, key, list(live.rule_key)), rules))
    df = pd.DataFrame(rows)
    sev = [c for c in df.columns if c.startswith("sq_issues_")]
    df.loc[df.scan_ok, sev] = df.loc[df.scan_ok, sev].fillna(0)
    out = RESULTS / "preai_baseline.csv"
    if args.only and out.exists():
        old = pd.read_csv(out)
        df = pd.concat([old[old.spec != args.only], df])
    df.to_csv(out, index=False)
    print(f"wrote {out} ({int(df.scan_ok.sum())}/{len(df)} scanned and exported)")


if __name__ == "__main__":
    main()
