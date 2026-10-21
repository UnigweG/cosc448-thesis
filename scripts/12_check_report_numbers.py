"""Read the finished Word report back and compare its numbers with results/*.csv.

    python scripts/12_check_report_numbers.py [REPORT.docx]

Checks, using the same formatting code as the builder (report/numbers.py):
  - every headline metric's median (IQR) cell, Holm p and Cliff's delta in the two headline tables;
  - the AI facts (gate not passed, estimates labelled unvalidated, traced-commit total, repository count);
  - no placeholder text, no "nan", and no stale D1 number (56 traced commits).
Exits non-zero and lists every mismatch, so it can run before the PDF is made.
"""
import re
import sys
from pathlib import Path

import docx

from report.numbers import HEADLINE, SHORT, YEARS, Numbers, delta, headline_checks, num, pval

DEFAULT = Path.home() / "Desktop" / "COSC448_D2_OUTPUT" / "COSC-448-D2-report.docx"


def read(path):
    d = docx.Document(path)
    paras = [p.text for p in d.paragraphs]
    tables = [[[c.text for c in row.cells] for row in t.rows] for t in d.tables]
    return paras, tables


def check(path):
    N = Numbers()
    paras, tables = read(path)
    text = "\n".join(paras) + "\n" + "\n".join(c for t in tables for row in t for c in row)
    problems = []
    rows = {row[0].removesuffix(" *"): row for t in tables for row in t if row}
    for m in HEADLINE:
        row = rows.get(SHORT[m])
        if row is None:
            problems.append(f"{m}: no table row labelled {SHORT[m]!r}")
            continue
    # table 'Headline Metrics: Median ...' rows carry three year cells; the tests table carries p and delta
    by_label = {}
    for t in tables:
        for row in t:
            key = row[0].removesuffix(" *") if row else ""
            if key in SHORT.values():
                by_label.setdefault(key, []).append(row)
    for m in HEADLINE:
        found = by_label.get(SHORT[m], [])
        if len(found) < 2:
            problems.append(f"{m}: expected a row in both headline tables, found {len(found)}")
            continue
        r1 = next((r for r in found if len(r) == 4), None)
        r2 = next((r for r in found if len(r) == 6), None)
        if r1 is None or r2 is None:
            problems.append(f"{m}: headline table rows not recognised")
            continue
        for y, cell in zip(YEARS, r1[1:]):
            want = N.med_iqr(m, y)
            if not cell.startswith(want):
                problems.append(f"{m} {y}: report {cell.splitlines()[0]!r}, csv {want!r}")
        if r2[1] != pval(N.t(m, "kw_p_holm")):
            problems.append(f"{m}: Holm p report {r2[1]!r}, csv {pval(N.t(m, 'kw_p_holm'))!r}")
        if not r2[3].startswith(delta(N.t(m, "delta_2025_vs_2023"))):
            problems.append(f"{m}: delta report {r2[3]!r}, csv {delta(N.t(m, 'delta_2025_vs_2023'))!r}")
    for what, s in headline_checks(N):
        if s not in text:
            problems.append(f"missing in report: {what} ({s!r})")
    prose = text.split("Appendix D: BinoDroid")[0]            # the code listing legitimately contains braces
    for bad in ("TODO", "XXX", "nan", "NaN", "{", "}", "56 traced", "PLACEHOLDER"):
        if re.search(rf"(?<![A-Za-z]){re.escape(bad)}(?![A-Za-z])", prose):
            problems.append(f"unwanted text {bad!r}")
    passed = bool(N.cand["passed_gate"])
    if not passed and ("does not pass the gate" not in text or "Unvalidated" not in text):
        problems.append("the gate failed but the AI estimates are not labelled unvalidated")
    if passed and "Unvalidated" in text:
        problems.append("the gate passed but some text still says Unvalidated")
    return problems


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    problems = check(path)
    if problems:
        print(f"{len(problems)} problem(s) in {path.name}:")
        print("\n".join("  - " + p for p in problems))
        sys.exit(1)
    print(f"{path.name}: all headline numbers match results/*.csv")


if __name__ == "__main__":
    main()
