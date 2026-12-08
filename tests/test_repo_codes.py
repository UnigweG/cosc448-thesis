"""Pseudonymous repository codes and the per-repository size appendix."""
import pandas as pd
import pytest

from conftest import load

rc = load("12_repo_codes.py")

D1_LINES = """\
R23-01            2023       0   20,136          842        343      30.7           154     13       0      0.1        D          A              8.3
R23-02†           2023      95   15,531            1           –      0.1             5     10       0      0.0        C          A              1.0
R25-07‡                   2025        0        246,263        42,529        7,806       6.3          6,381      136         22        0.6         E             E           26.6
not a row
"""


def test_parse_appendix_a_reads_daggered_rows_and_missing_cognitive():
    d = rc.parse_appendix_a(D1_LINES)
    assert d.code.tolist() == ["R23-01", "R23-02", "R25-07"]
    assert d.loc[2, "ncloc"] == 246263 and d.loc[2, "smells"] == 6381 and d.loc[2, "vulns"] == 22
    assert d.loc[1, "cx"] == 1


def results_frame():
    return pd.DataFrame({
        "org": ["o"] * 3, "repo": ["a", "b", "c"], "cohort_year": [2023, 2023, 2025],
        "sq_ncloc": [20136, 15531, 246263], "sq_complexity": [842, 1, 42529],
        "sq_code_smells": [154, 5, 6381], "sq_bugs": [13, 10, 136], "sq_vulnerabilities": [0, 0, 22]})


def test_match_codes_is_one_to_one():
    m = rc.match_codes(rc.parse_appendix_a(D1_LINES), results_frame())
    assert dict(zip(m.code, m.repo)) == {"R23-01": "a", "R23-02": "b", "R25-07": "c"}


def test_match_codes_fails_loudly_when_a_code_has_no_repository():
    r = results_frame()
    r.loc[0, "sq_bugs"] = 99
    with pytest.raises(SystemExit, match="R23-01"):
        rc.match_codes(rc.parse_appendix_a(D1_LINES), r)


def test_match_codes_rejects_two_codes_for_one_repository():
    d = rc.parse_appendix_a(D1_LINES + D1_LINES.splitlines()[0].replace("R23-01", "R23-09") + "\n")
    with pytest.raises(SystemExit, match="one to one"):
        rc.match_codes(d, results_frame())


def test_primary_language_ignores_markup_and_style():
    langs = pd.DataFrame({"org": ["o"] * 3, "repo": ["a"] * 3, "language": ["HTML", "Python", "CSS"],
                          "bytes": [900, 500, 400]})
    assert rc.primary_language(langs).loc[("o", "a")] == "Python"


def test_shipped_mapping_covers_all_68_repositories_once():
    codes = pd.read_csv(rc.CODES)
    assert len(codes) == 68 and codes.code.is_unique and codes.repo.is_unique
    assert codes.groupby("cohort_year").size().to_dict() == {2023: 22, 2024: 26, 2025: 20}
    assert codes.code.str.match(r"^R(23|24|25)-\d\d$").all()
    assert codes.code.str[1:3].astype(int).add(2000).eq(codes.cohort_year).all()


def test_loc_appendix_has_codes_only():
    out = rc.loc_table(pd.read_csv(rc.CODES), pd.read_csv(rc.RESULTS / "results.csv"),
                       pd.read_csv(rc.RESULTS / "tech_stack_languages.csv"))
    assert len(out) == 68 and out.code.is_unique
    assert list(out.columns) == ["code", "cohort_year", "all_lines", "ncloc", "py_sloc", "primary_language"]
    assert (out.all_lines >= out.ncloc).all()
