"""Dead-code counting (04c) and the vulture add-on (05b)."""
import pandas as pd

from conftest import load

dc = load("04c_dead_code.py")
vu = load("05b_vulture.py")


def rules():
    return pd.DataFrame({
        "rule_key": ["python:S1481", "java:S1481", "python:S1854", "python:S125", "python:S1172"],
        "concept": ["unused local variables"] * 2 + ["unused assignments (dead stores)",
                    "commented-out code", "unused parameters"],
        "headline": [True, True, True, False, False], "note": [""] * 5})


def test_tally_sums_headline_concepts_and_keeps_supplementary_apart():
    row = dc.tally({"python:S1481": 4, "java:S1481": 2, "python:S1854": 3,
                    "python:S125": 10, "python:S1172": 7, "python:S9999": 5}, rules())
    assert row["dead_unused_local_variables"] == 6
    assert row["dead_unused_assignments_dead_stores"] == 3
    assert row["dead_total"] == 9                       # S125 and S1172 are not in the total
    assert row["supp_commented_out"] == 10 and row["supp_unused_params"] == 7


def test_tally_gives_zero_columns_for_repos_without_issues():
    row = dc.tally({}, rules())
    assert row["dead_total"] == 0 and row["supp_commented_out"] == 0


def test_shipped_rule_list_is_well_formed():
    r = dc.load_rules()
    assert r.rule_key.is_unique
    assert r[r.headline].rule_key.str.match(r"^(python|java|javascript|typescript|csharpsquid):S\d+$").all()
    # commented-out code and unused parameters stay out of the language-neutral headline
    assert set(r[~r.headline].concept) == {"commented-out code", "unused parameters"}
    assert not r[~r.headline].rule_key.isin(r[r.headline].rule_key).any()


def test_vulture_scan_counts_unused_code_across_files():
    src = {"a.py": "import os\n\ndef used():\n    return 1\n\ndef unused_fn():\n    x = 1\n    return 2\n    print('never')\n",
           "b.py": "from a import used\n\nused()\n"}
    c = vu.scan(src)
    assert c["vulture_items"] == sum(v for k, v in c.items() if k != "vulture_items")
    assert c["vulture_import"] == 1                     # os
    assert c["vulture_function"] == 1                   # unused_fn; used() is used from b.py
    assert c["vulture_unreachable_code"] == 1
