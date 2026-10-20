"""Cohort comparison: real process data, headline tiers, spread statistics."""
import importlib

import numpy as np
import pandas as pd
import pytest

import stats as st
from common import PROCESS_COLUMNS, RESULTS, load_process

cc = importlib.import_module("09_cohort_comparison")


def test_skewness_matches_hand_value():
    # Fisher-Pearson bias-corrected skewness of 1,2,3,10 (hand-computed): 1.7636
    assert st.skewness([1, 2, 3, 10]) == pytest.approx(1.7636, abs=1e-3)
    assert st.skewness([1, 2, 3, 4, 5]) == pytest.approx(0.0, abs=1e-12)
    assert np.isnan(st.skewness([1, 2]))
    assert np.isnan(st.skewness([4, 4, 4, 4]))


def test_every_process_metric_key_maps_to_a_real_column():
    raw = pd.read_csv(RESULTS / "process_metrics.csv")
    for key, col in PROCESS_COLUMNS.items():
        assert col in raw.columns, (key, col)
    proc = load_process()
    assert len(proc) == 68
    process_keys = [k for k, *_ , sub, _ in cc.METRICS if sub == "process"]
    assert not set(process_keys) - set(proc.columns)


def test_real_process_medians_match_the_values_checked_against_the_d1_appendix():
    # section 3 of the D2 plan: medians of the real data agree with the rounded D1 appendix
    proc = load_process()
    med = proc.groupby("cohort_year").median(numeric_only=True)
    expect = {"prs_per_week": (5.1, 6.15, 9.45), "first_review_h": (0.75, 0.95, 1.55),
              "ttm_median_h": (1.35, 3.95, 4.5), "multi_author_prs_pct": (35, 20, 13.5)}
    for key, vals in expect.items():
        for year, v in zip((2023, 2024, 2025), vals):
            assert med.loc[year, key] == pytest.approx(v, rel=0.05), (key, year)


def test_traced_commits_total_53_and_any_trace_0_2_13():
    ai = pd.read_csv(RESULTS / "ai_signals.csv")
    assert ai.groupby("cohort_year").ai_traced_commits.sum().to_dict() == {2023: 0, 2024: 0, 2025: 53}
    assert ai[ai.ai_any_signal].groupby("cohort_year").size().reindex([2023, 2024, 2025], fill_value=0).tolist() == [0, 2, 13]


def test_thirteen_headline_tests_in_two_tiers():
    keys = {k for k, *_ in cc.METRICS}
    assert set(cc.HEADLINE) - keys == set()          # every headline metric is a METRICS row
    assert len(cc.HEADLINE) == 13
    assert sum(1 for v in cc.HEADLINE.values() if v == 1) == 10
    assert cc.tier_of("sq_ncloc") == "headline-1"
    assert cc.tier_of("cx_per_kloc") == "headline-2"
    assert cc.tier_of("gini") == "exploratory"


def test_holm_by_tier_uses_13_for_headline_and_all_for_the_rest():
    metrics = list(cc.HEADLINE) + [f"x{i}" for i in range(35)]
    p = np.full(len(metrics), 0.001)
    tests = pd.DataFrame({"metric": metrics, "kw_p": p})
    tier, all_ = cc.holm_by_tier(tests, "kw_p")
    assert tier[0] == pytest.approx(13 * 0.001)       # Holm's smallest p is multiplied by m
    assert tier[13] == pytest.approx(48 * 0.001)      # exploratory: corrected over all 48
    assert all_[0] == pytest.approx(48 * 0.001)


def test_dead_code_metric_is_a_tier1_headline_metric():
    keys = {k: (cat, sub) for k, _, cat, sub, _ in cc.METRICS}
    assert keys["dead_per_kloc"] == ("Dead code", "sonar")
    assert keys["vulture_per_kloc"] == ("Dead code", "py500")
    assert cc.HEADLINE["dead_per_kloc"] == 1
    assert "dead_total" in dict(cc.RATE_MODELS)


def test_tech_stack_reads_utf16_and_bom_manifests():
    ts = importlib.import_module("01b_tech_stack")
    text = '{"dependencies": {"react": "1"}}'
    assert ts.decode_text(text.encode("utf-16")) == text
    assert ts.decode_text(b"\xef\xbb\xbf" + text.encode()) == text
    assert ts.decode_text(b"caf\xe9") == "caf�"


def test_language_counts_and_testable_cells():
    lc = importlib.import_module("09c_language_confound")
    t = pd.DataFrame({"code": ["a", "b", "c", "d"], "cohort_year": [2023, 2023, 2025, 2025],
                      "primary_language": ["Python", "Python", "Python", "Dart"]})
    c = lc.language_counts(t, partial_codes={"d"})
    allr = c[c.subset == "all repositories"].set_index("primary_language")
    assert allr.loc["Python", 2023] == 2 and allr.loc["Python", 2024] == 0 and allr.loc["Dart", 2025] == 1
    full = c[c.subset != "all repositories"].set_index("primary_language")
    assert "Dart" not in full.index
    assert lc.testable({2023: 5, 2024: 3, 2025: 19}) == [2023, 2025]


def test_stratum_contrast_needs_five_per_cell():
    lc = importlib.import_module("09c_language_confound")
    rows = [{"primary_language": "Python", "cohort_year": 2023, "m": v} for v in (1, 2, 3, 4, 5)]
    rows += [{"primary_language": "Python", "cohort_year": 2025, "m": v} for v in (6, 7, 8, 9, 10, 11)]
    df = pd.DataFrame(rows)
    r = lc.stratum_contrast(df, "m", "Python")
    assert r["n_2023"] == 5 and r["n_2025"] == 6 and r["cliffs_delta"] == 1.0
    assert lc.stratum_contrast(df.iloc[1:], "m", "Python") is None        # 4 repositories in 2023
    assert lc.stratum_contrast(df, "m", "JavaScript") is None


def test_version_comparison_reports_unchanged_and_changed_measures():
    vc = importlib.import_module("04d_sonar_version_compare")
    rng = np.random.default_rng(0)
    n = 30
    base = pd.DataFrame({"org": "o", "repo": [f"r{i}" for i in range(n)],
                         "cohort_year": [2023] * 10 + [2024] * 10 + [2025] * 10,
                         "sq_ncloc": rng.integers(5000, 9000, n), "kloc": 1.0})
    base["sq_bugs"] = rng.integers(5, 30, n)
    old, new = base.copy(), base.copy()
    new["sq_bugs"] = new.sq_bugs * 3 + rng.integers(0, 4, n)
    out = vc.compare(old, new, keys=["sq_ncloc", "sq_bugs"], counts={"sq_bugs": "sq_bugs"}).set_index("measure")
    assert out.loc["sq_ncloc", "share_changed"] == 0 and out.loc["sq_ncloc", "spearman"] == 1.0
    assert out.loc["sq_bugs", "share_changed"] == 1.0
    assert out.loc["sq_bugs", "median_2023_new"] > 2 * out.loc["sq_bugs", "median_2023_old"]
