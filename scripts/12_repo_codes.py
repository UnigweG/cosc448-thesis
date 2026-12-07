"""Pseudonymous repository codes (R23-01 ...) and the per-repository size appendix.

D1 identified repositories by random codes. The mapping from code to repository is
recovered once by matching the numbers in D1's Appendix A (lines of code, cyclomatic
complexity, code smells, bugs, vulnerabilities) to the SonarQube results of the same
analysis (results/baseline_sonar269/results.csv). Every one of the 68 repositories must
match exactly one code, and every code exactly one repository.

    12_repo_codes.py --from-d1-text d1.txt   rebuild config/repo_codes.csv (pdftotext -layout of D1)
    12_repo_codes.py                          write results/loc_by_repo.csv (codes only, no names)

config/repo_codes.csv is the only file that links a code to a repository name; the report and
results/loc_by_repo.csv carry codes only.
"""
import argparse
import re

import pandas as pd

from common import RESULTS, ROOT

CODES = ROOT / "config" / "repo_codes.csv"
BASELINE = RESULTS / "baseline_sonar269" / "results.csv"
# columns of D1's Table 13 after the code: cohort, C# %, LOC, cyclomatic, cognitive, dup %,
# smells, bugs, vulnerabilities, debt %, reliability, security, issues / KLOC
ROW = re.compile(r"^(R\d\d-\d\d)[†‡§]*\s+(20\d\d)\s+(\d+)\s+([\d,]+)\s+([\d,]+)\s+([\d,–]+)\s+"
                 r"([\d.]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d.]+)\s+[A-E]\s+[A-E]\s+([\d.]+)\s*$")


def num(s):
    return None if s == "–" else int(s.replace(",", ""))


def parse_appendix_a(text):
    """Rows of D1's Table 13 -> DataFrame(code, cohort_year, ncloc, cx, smells, bugs, vulns)."""
    rows = []
    for line in text.splitlines():
        m = ROW.match(line.strip())
        if m:
            g = m.groups()
            rows.append({"code": g[0], "cohort_year": int(g[1]), "ncloc": num(g[3]), "cx": num(g[4]),
                         "smells": num(g[7]), "bugs": num(g[8]), "vulns": num(g[9])})
    return pd.DataFrame(rows)


def match_codes(d1, results):
    """One repository per code; raises if a code matches none or several repositories."""
    key = ["cohort_year", "ncloc", "cx", "smells", "bugs", "vulns"]
    res = results.rename(columns={"sq_ncloc": "ncloc", "sq_complexity": "cx", "sq_code_smells": "smells",
                                  "sq_bugs": "bugs", "sq_vulnerabilities": "vulns"})
    res = res[["org", "repo"] + key].copy()
    # D1 prints 1 for a repo with no complexity measure at all (C# repos); keep exact matches
    m = d1.merge(res, on=key, how="left")
    bad = m[m.repo.isna()]
    if len(bad):
        raise SystemExit(f"no repository for codes: {', '.join(bad.code)}")
    if m.code.duplicated().any() or m.repo.duplicated().any():
        raise SystemExit("codes and repositories do not match one to one")
    return m[["code", "cohort_year", "org", "repo"]].sort_values("code")


def primary_language(langs):
    """Largest language by GitHub bytes per repo, ignoring markup and config (HTML, CSS, ...)."""
    skip = {"HTML", "CSS", "SCSS", "Sass", "Less", "Dockerfile", "Shell", "Batchfile", "Makefile",
            "PowerShell", "Jupyter Notebook", "TeX", "Vue", "EJS", "Handlebars", "Mustache"}
    use = langs[~langs.language.isin(skip)]
    return use.sort_values("bytes", ascending=False).groupby(["org", "repo"]).language.first()


def loc_table(codes, results, langs):
    res = results.sort_values("snapshot_date").groupby(["org", "repo"]).tail(1)
    out = codes.merge(res[["org", "repo", "sq_lines", "sq_ncloc", "py_sloc"]], on=["org", "repo"])
    out["primary_language"] = [primary_language(langs).get((o, r), "") for o, r in zip(out.org, out.repo)]
    out = out.rename(columns={"sq_lines": "all_lines", "sq_ncloc": "ncloc"})
    return out[["code", "cohort_year", "all_lines", "ncloc", "py_sloc", "primary_language"]].sort_values("code")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-d1-text")
    args = ap.parse_args()
    if args.from_d1_text:
        d1 = parse_appendix_a(open(args.from_d1_text, encoding="utf-8").read())
        match_codes(d1, pd.read_csv(BASELINE)).to_csv(CODES, index=False)
        print(f"wrote {CODES} ({len(d1)} codes)")
        return
    out = loc_table(pd.read_csv(CODES), pd.read_csv(RESULTS / "results.csv"),
                    pd.read_csv(RESULTS / "tech_stack_languages.csv"))
    out.to_csv(RESULTS / "loc_by_repo.csv", index=False)
    print(f"wrote results/loc_by_repo.csv ({len(out)} repos)")


if __name__ == "__main__":
    main()
