"""Dead-code issues per repository from SonarQube, split by concept.

The rule list is config/dead_code_rules.csv (definition and reasons in docs/dead_code.md).
Rules marked headline=yes are active in the default quality profile of every language the
corpus uses (Python, JavaScript, TypeScript, Java), so the count does not favour a language.
Commented-out code and unused parameters are counted separately, because the JavaScript
and TypeScript default profiles leave them off.

    results/dead_code.csv         one row per repository: dead_total (headline concepts) and
                                  dead_<concept>, plus supp_commented_out and supp_unused_params
    results/dead_code_rules.csv   each configured rule key: does it exist on this server, and
                                  is it active in the default quality profile of its language

Only open and confirmed issues are counted, as in 04. Run after 03_sonar_scan.py.
"""
import re

import pandas as pd

from common import (RESULTS, ROOT, project_key, read_selection, sonar_get, sonar_session)

STATUSES = "OPEN,CONFIRMED"
SUPPLEMENTARY = {"commented-out code": "supp_commented_out", "unused parameters": "supp_unused_params"}


def load_rules(path=ROOT / "config" / "dead_code_rules.csv"):
    rules = pd.read_csv(path, dtype=str).fillna("")
    rules["headline"] = rules.headline.str.lower().eq("yes")
    return rules


def column_for(concept, headline):
    if headline:
        return "dead_" + re.sub(r"[^a-z]+", "_", concept.lower()).strip("_")
    return SUPPLEMENTARY[concept]


def tally(rule_counts, rules):
    """{rule key: issue count} -> one wide row: a column per concept and dead_total.

    Headline concepts feed dead_total; the supplementary ones never do."""
    by_key = {r.rule_key: r for r in rules.itertuples()}
    row = {}
    for r in rules.itertuples():
        row.setdefault(column_for(r.concept, r.headline), 0)
    for key, n in rule_counts.items():
        r = by_key.get(key)
        if r is not None:
            row[column_for(r.concept, r.headline)] += n
    row["dead_total"] = sum(v for k, v in row.items() if k.startswith("dead_"))
    return row


def check_rules(session, rules):
    """Does each key exist, and is it active in its language's default quality profile?"""
    defaults = {p["key"] for p in sonar_get(session, "/api/qualityprofiles/search")["profiles"]
                if p.get("isDefault")}
    out = []
    for r in rules.itertuples():
        resp = session.get(f"{session.base_url}/api/rules/show",
                           params={"key": r.rule_key, "actives": "true"})
        if not resp.ok:
            out.append({**r._asdict(), "exists": False, "active_default": False, "name": ""})
            continue
        j = resp.json()
        active = any(a["qProfile"] in defaults for a in j.get("actives", []))
        out.append({**r._asdict(), "exists": True, "active_default": active,
                    "name": j["rule"]["name"], "type": j["rule"]["type"]})
    return pd.DataFrame(out).drop(columns=["Index"], errors="ignore")


def repo_rule_counts(session, key, rule_keys):
    data = sonar_get(session, "/api/issues/search", componentKeys=key, ps=1,
                     issueStatuses=STATUSES, rules=",".join(rule_keys), facets="rules")
    for f in data.get("facets", []):
        if f["property"] == "rules":
            return {v["val"]: v["count"] for v in f["values"]}
    return {}


def main():
    rules = load_rules()
    session = sonar_session()
    checked = check_rules(session, rules)
    checked.to_csv(RESULTS / "dead_code_rules.csv", index=False)
    missing = checked[~checked.exists]
    if len(missing):
        print("rule keys missing on this server:", ", ".join(missing.rule_key))
    status = pd.read_csv(RESULTS / "sonar_scan_status.csv", dtype=str)
    ok = set(status[status.status == "ok"].project_key)
    live = rules[rules.rule_key.isin(checked[checked.exists].rule_key)]
    rows = []
    for org, repo, year in read_selection():
        key = project_key(year, repo)
        if key not in ok:
            continue
        counts = repo_rule_counts(session, key, list(live.rule_key))
        rows.append({"cohort_year": year, "org": org, "repo": repo, **tally(counts, rules)})
        print(f"dead code {key}", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "dead_code.csv", index=False)
    print(f"wrote results/dead_code.csv ({len(df)} repos), results/dead_code_rules.csv")


if __name__ == "__main__":
    main()
