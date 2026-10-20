"""Break SonarQube issues down into sub-categories for every scanned repository.

04_sonar_export.py stores one number per category (bugs, vulnerabilities, code smells,
issues by severity). This script splits each category further so the report can say
*what kind* of bug or smell grew or shrank between years:

  results/sonar_issue_breakdown.csv   one row per repository:
      type x severity            e.g. bug_critical, vulnerability_blocker, code_smell_minor
      quality x impact severity  e.g. reliability_high, security_medium, maintainability_low
      clean-code attribute        e.g. cca_intentional, cca_consistent, cca_adaptable, cca_responsible
      language of the issue       e.g. lang_py, lang_ts, lang_js
      hotspot category x probability (security hotspots to review)
  results/sonar_issue_rules.csv       long format: repository, group (bug / vulnerability /
                                      code_smell / reliability / security / maintainability /
                                      severe = blocker + critical issues),
                                      rule key, rule name, count
  results/sonar_issue_tags.csv        long format: repository, group, tag, count
                                      (tags such as cwe, owasp-a3, suspicious, unused, convention)

Only open and confirmed issues are counted, as in 04. Needs the same SonarQube server
and token. Run after 03_sonar_scan.py:

    .venv/bin/python scripts/04b_sonar_issue_breakdown.py [--only <repo>]
"""
import argparse

import pandas as pd

from common import RESULTS, project_key, read_selection, select, sonar_get, sonar_session

STATUSES = "OPEN,CONFIRMED"
TYPES = {"BUG": "bug", "VULNERABILITY": "vulnerability", "CODE_SMELL": "code_smell"}
QUALITIES = {"RELIABILITY": "reliability", "SECURITY": "security",
             "MAINTAINABILITY": "maintainability"}
TOP_RULES = 100  # rule facet size per group


def facets(session, key, facet_names, **filters):
    """Return {facet: [(value, count)]} and rule names, for open issues matching filters."""
    data = sonar_get(session, "/api/issues/search", componentKeys=key, ps=1,
                     issueStatuses=STATUSES, facets=",".join(facet_names),
                     additionalFields="rules", **filters)
    out = {f["property"]: [(v["val"], v["count"]) for v in f["values"]]
           for f in data.get("facets", [])}
    names = {r["key"]: r.get("name", "") for r in data.get("rules", [])}
    return out, names


def hotspots(session, key):
    rows, page = [], 1
    while True:
        data = sonar_get(session, "/api/hotspots/search", project=key, ps=500, p=page)
        rows += data.get("hotspots", [])
        total = data.get("paging", {}).get("total", 0)
        if len(rows) >= total or not data.get("hotspots"):
            return rows
        page += 1


def breakdown(session, year, org, repo):
    key = project_key(year, repo)
    base = {"cohort_year": year, "org": org, "repo": repo, "project_key": key}
    wide = dict(base)
    rules, tags = [], []

    for t, name in TYPES.items():
        f, rule_names = facets(session, key, ["severities", "rules", "tags"], types=t)
        for sev, n in f.get("severities", []):
            wide[f"{name}_{sev.lower()}"] = n
        for r, n in f.get("rules", [])[:TOP_RULES]:
            rules.append({**base, "group": name, "rule": r, "rule_name": rule_names.get(r, ""), "count": n})
        for tg, n in f.get("tags", []):
            tags.append({**base, "group": name, "tag": tg, "count": n})

    for q, name in QUALITIES.items():
        f, rule_names = facets(session, key, ["impactSeverities", "rules", "tags"],
                               impactSoftwareQualities=q)
        for sev, n in f.get("impactSeverities", []):
            wide[f"{name}_{sev.lower()}"] = n
        for r, n in f.get("rules", [])[:TOP_RULES]:
            rules.append({**base, "group": name, "rule": r, "rule_name": rule_names.get(r, ""), "count": n})
        for tg, n in f.get("tags", []):
            tags.append({**base, "group": name, "tag": tg, "count": n})

    # the rules behind the blocker + critical issues (the "severe" share in the year comparison)
    f, rule_names = facets(session, key, ["rules"], severities="BLOCKER,CRITICAL")
    for r, n in f.get("rules", [])[:TOP_RULES]:
        rules.append({**base, "group": "severe", "rule": r, "rule_name": rule_names.get(r, ""), "count": n})

    f, _ = facets(session, key, ["cleanCodeAttributeCategories", "languages"])
    for v, n in f.get("cleanCodeAttributeCategories", []):
        wide[f"cca_{v.lower()}"] = n
    for v, n in f.get("languages", []):
        wide[f"lang_{v.lower()}"] = n

    for h in hotspots(session, key):
        col = f"hotspot_{h.get('securityCategory', 'other')}_{h.get('vulnerabilityProbability', 'NA').lower()}"
        wide[col] = wide.get(col, 0) + 1
    return wide, rules, tags


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", help="repo name or org/repo")
    args = ap.parse_args()
    items = read_selection()
    if args.only:
        items = select(items, args.only)
    status = pd.read_csv(RESULTS / "sonar_scan_status.csv", dtype=str)
    ok = set(status[status.status == "ok"].project_key)

    session = sonar_session()
    wide, rules, tags = [], [], []
    for org, repo, year in items:
        if project_key(year, repo) not in ok:
            continue
        w, r, t = breakdown(session, year, org, repo)
        wide.append(w)
        rules += r
        tags += t
        print(f"broke down {w['project_key']}", flush=True)

    w = pd.DataFrame(wide)
    count_cols = [c for c in w.columns if c not in ("cohort_year", "org", "repo", "project_key")]
    w[count_cols] = w[count_cols].fillna(0).astype(int)  # an omitted facet value means 0
    w.to_csv(RESULTS / "sonar_issue_breakdown.csv", index=False)
    pd.DataFrame(rules).to_csv(RESULTS / "sonar_issue_rules.csv", index=False)
    pd.DataFrame(tags).to_csv(RESULTS / "sonar_issue_tags.csv", index=False)
    print(f"wrote sonar_issue_breakdown.csv ({len(w)} repos), "
          f"sonar_issue_rules.csv ({len(rules)} rows), sonar_issue_tags.csv ({len(tags)} rows)")


if __name__ == "__main__":
    main()
