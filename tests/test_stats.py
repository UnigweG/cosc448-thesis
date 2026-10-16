"""Cohort statistics against hand-checked values and scipy/statsmodels references."""
import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps

import stats as st


def test_cliffs_delta_extremes_and_symmetry():
    assert st.cliffs_delta([5, 6, 7], [1, 2, 3]) == 1.0
    assert st.cliffs_delta([1, 2, 3], [5, 6, 7]) == -1.0
    assert st.cliffs_delta([1, 2], [1, 2]) == 0.0
    x, y = [1, 4, 6, 8], [2, 3, 5, 9, 9]
    assert st.cliffs_delta(x, y) == pytest.approx(-st.cliffs_delta(y, x))


def test_cliffs_delta_matches_mann_whitney():
    rng = np.random.default_rng(1)
    x, y = rng.normal(1, 1, 30), rng.normal(0, 1, 25)
    u = sps.mannwhitneyu(x, y).statistic
    assert st.cliffs_delta(x, y) == pytest.approx(2 * u / (len(x) * len(y)) - 1)


def test_magnitude_labels():
    assert st.cliffs_magnitude(0.5) == "large"
    assert st.cliffs_magnitude(-0.4) == "medium"
    assert st.cliffs_magnitude(0.2) == "small"
    assert st.cliffs_magnitude(0.1) == "negligible"


def test_holm_known_values():
    assert st.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    out = st.holm([0.01, np.nan, 0.02])
    assert np.isnan(out[1]) and out[0] == pytest.approx(0.02) and out[2] == pytest.approx(0.02)


def test_jonckheere_detects_trend_and_its_absence():
    rng = np.random.default_rng(0)
    up = [rng.normal(m, 1, 20) for m in (0, 1, 2)]
    _, z, p, d = st.jonckheere(up, n_perm=2000)
    assert d == "increasing" and p < 0.01 and z > 3
    flat = [rng.normal(0, 1, 20) for _ in range(3)]
    assert st.jonckheere(flat, n_perm=2000)[2] > 0.05
    _, _, _, d = st.jonckheere(up[::-1], n_perm=500)
    assert d == "decreasing"


def test_jonckheere_statistic_hand_example():
    # pairs (a<b): g1 vs g2: 2<3,2<4,1<3,1<4 -> 4; g1 vs g3: 4; g2 vs g3: 3<5,3<6,4<5,4<6 -> 4
    assert st._jt_statistic([np.array([1, 2.]), np.array([3, 4.]), np.array([5, 6.])]) == 12


def test_dunn_orders_pairs_and_adjusts():
    g = {2023: [1, 2, 3, 4, 5], 2024: [2, 3, 4, 5, 6], 2025: [10, 11, 12, 13, 14]}
    res = st.dunn(g)
    assert [(a, b) for a, b, *_ in res] == [(2023, 2024), (2023, 2025), (2024, 2025)]
    by = {(a, b): (z, p, padj) for a, b, z, p, padj in res}
    assert by[(2023, 2025)][0] > 0 and by[(2023, 2025)][2] < 0.05
    assert by[(2023, 2024)][2] > 0.05
    assert all(padj >= p for _, _, _, p, padj in res)


def test_kruskal_and_epsilon():
    g = {1: [1, 2, 3], 2: [4, 5, 6], 3: [7, 8, 9]}
    h, p = st.kruskal_wallis(g)
    assert h == pytest.approx(sps.kruskal(*g.values()).statistic)
    assert st.epsilon_squared(h, 9) == pytest.approx(h / 8)
    assert st.kruskal_wallis({1: [1, 1], 2: [1, 1]}) == (0.0, 1.0)


def test_cochran_armitage_direction():
    z, p = st.cochran_armitage([0, 2, 13], [22, 26, 20])
    assert z > 4 and p < 1e-4
    z, _ = st.cochran_armitage([10, 5, 1], [20, 20, 20])
    assert z < 0


def test_nb_rate_ratio_recovers_simulated_effect():
    rng = np.random.default_rng(3)
    rows = []
    for year, rate in ((2023, 2.0), (2024, 2.0), (2025, 0.5)):
        for _ in range(40):
            kloc = rng.uniform(5, 50)
            mu = rate * kloc * rng.gamma(5, 1 / 5)
            rows.append({"cohort_year": year, "kloc": kloc, "bugs": rng.poisson(mu)})
    r = st.nb_rate_ratios(pd.DataFrame(rows), "bugs")
    assert r["rr_2025"] == pytest.approx(0.25, rel=0.3)
    assert r["rr_2025_lo"] < r["rr_2025"] < r["rr_2025_hi"]
    assert r["lr_p"] < 0.001
    assert 0.6 < r["rr_2024"] < 1.6
