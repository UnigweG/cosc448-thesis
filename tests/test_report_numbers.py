"""The report builder and its number checker (scripts/13_build_report.py, scripts/12_check_report_numbers.py)."""
import importlib
import sys

import docx
import pytest

from report.numbers import num, pval

BASE = importlib.import_module("13_build_report").BASE
needs_inputs = pytest.mark.skipif(not BASE.exists(), reason="D1 revision base document not on this machine")


def test_number_formats():
    assert num(10952.0) == "10,952" and num(0.5279) == "0.53" and num(23.28) == "23.3" and num(-0.67) == "−0.67"
    assert pval(0.0004) == "< 0.001" and pval(0.0415) == "0.042" and pval(0.2387) == "0.24"


@needs_inputs
def test_checker_accepts_the_built_report_and_catches_a_changed_number(tmp_path, monkeypatch):
    build = importlib.import_module("13_build_report")
    check = importlib.import_module("12_check_report_numbers")
    out = tmp_path / "r.docx"
    monkeypatch.setattr(sys, "argv", ["13_build_report.py", "--out", str(out)])
    build.main()
    assert check.check(out) == []
    d = docx.Document(out)
    hit = 0
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        if "10,952" in r.text and not hit:
                            r.text = r.text.replace("10,952", "10,953")
                            hit = 1
    assert hit
    d.save(tmp_path / "wrong.docx")
    assert any("sq_ncloc" in x for x in check.check(tmp_path / "wrong.docx"))
