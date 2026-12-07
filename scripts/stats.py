"""Statistical helpers for comparing cohorts (years).

Every test here treats a repository (one team) as the unit of observation and the
cohort year as the group. Nothing assumes normality, because almost every repository
metric is skewed (a few very large or very active teams).

    kruskal_wallis   omnibus: do the three years come from the same distribution?
    epsilon_squared  effect size for Kruskal-Wallis (share of rank variance explained by year)
    jonckheere       ordered trend: do values rise (or fall) steadily 2023 -> 2024 -> 2025?
    dunn             post-hoc pairwise comparisons after a significant Kruskal-Wallis
    skewness         spread/shape summary reported beside median, mean and SD
    cliffs_delta     effect size for two years: P(X > Y) - P(X < Y), from -1 to 1
    cochran_armitage trend test for a yes/no property (e.g. "has an AI trace") across years
    holm             family-wise correction for running many tests
    nb_rate_ratios   negative-binomial model of a count per KLOC (size-adjusted rates)
"""
from itertools import combinations

import numpy as np
from scipy import stats

# Romano et al. (2006) thresholds for |Cliff's delta|
CLIFF_THRESHOLDS = ((0.474, "large"), (0.33, "medium"), (0.147, "small"), (0.0, "negligible"))


def clean_groups(groups):
    """Drop NaNs; return {label: np.array} keeping only groups with data."""
    out = {}
    for k, v in groups.items():
        a = np.asarray(v, dtype=float)
        a = a[~np.isnan(a)]
        if len(a):
            out[k] = a
    return out


def skewness(values):
    """Sample skewness (Fisher-Pearson, bias-corrected as in Excel/SPSS); NaN for n < 3."""
    a = np.asarray(values, float)
    a = a[~np.isnan(a)]
    if len(a) < 3 or np.all(a == a[0]):
        return np.nan
    return float(stats.skew(a, bias=False))


def kruskal_wallis(groups):
    g = clean_groups(groups)
    if len(g) < 2:
        return np.nan, np.nan
    allv = np.concatenate(list(g.values()))
    if np.all(allv == allv[0]):
        return 0.0, 1.0
    h, p = stats.kruskal(*g.values())
    return float(h), float(p)


def epsilon_squared(h, n):
    """Tomczak & Tomczak (2014): E^2_R = H / ((n^2 - 1) / (n + 1)) = H / (n - 1)."""
    return float(h / (n - 1)) if n > 1 and not np.isnan(h) else np.nan


def cliffs_delta(x, y):
    """Cliff's delta for x relative to y (positive = x tends to be larger)."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    x, y = x[~np.isnan(x)], y[~np.isnan(y)]
    if not len(x) or not len(y):
        return np.nan
    diff = x[:, None] - y[None, :]
    return float((np.sign(diff)).mean())


def cliffs_magnitude(d):
    if np.isnan(d):
        return ""
    for t, name in CLIFF_THRESHOLDS:
        if abs(d) >= t:
            return name
    return "negligible"


def cliffs_delta_ci(x, y, n_boot=2000, alpha=0.05, seed=0):
    """Percentile bootstrap CI, resampling within each year."""
    rng = np.random.default_rng(seed)
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    x, y = x[~np.isnan(x)], y[~np.isnan(y)]
    if len(x) < 2 or len(y) < 2:
        return np.nan, np.nan
    ds = np.empty(n_boot)
    for i in range(n_boot):
        ds[i] = cliffs_delta(rng.choice(x, len(x)), rng.choice(y, len(y)))
    return float(np.quantile(ds, alpha / 2)), float(np.quantile(ds, 1 - alpha / 2))


def _jt_statistic(arrays):
    j = 0.0
    for a, b in combinations(arrays, 2):  # a is the earlier year, b the later one
        diff = b[None, :] - a[:, None]
        j += (diff > 0).sum() + 0.5 * (diff == 0).sum()
    return j


def jonckheere(groups_in_order, n_perm=20000, seed=0):
    """Jonckheere-Terpstra test for an ordered trend across years.

    groups_in_order: list of arrays, earliest year first. Returns (J, z, p_two_sided,
    direction) where direction is "increasing" or "decreasing". The p-value comes from a
    permutation of year labels, so ties and small groups are handled exactly.
    """
    arrays = [a for a in (np.asarray(g, float) for g in groups_in_order)]
    arrays = [a[~np.isnan(a)] for a in arrays]
    arrays = [a for a in arrays if len(a)]
    if len(arrays) < 2:
        return np.nan, np.nan, np.nan, ""
    j_obs = _jt_statistic(arrays)
    sizes = [len(a) for a in arrays]
    n = sum(sizes)
    mean = (n ** 2 - sum(s ** 2 for s in sizes)) / 4
    rng = np.random.default_rng(seed)
    pooled = np.concatenate(arrays)
    cuts = np.cumsum(sizes)[:-1]
    perm = np.empty(n_perm)
    for i in range(n_perm):
        perm[i] = _jt_statistic(np.split(rng.permutation(pooled), cuts))
    sd = perm.std(ddof=1)
    z = (j_obs - mean) / sd if sd > 0 else 0.0
    p = (np.sum(np.abs(perm - mean) >= abs(j_obs - mean) - 1e-9) + 1) / (n_perm + 1)
    return float(j_obs), float(z), float(p), ("increasing" if z > 0 else "decreasing")


def dunn(groups, adjust="holm"):
    """Dunn (1964) pairwise z-tests on pooled ranks, with tie correction.

    Returns a list of (a, b, z, p_raw, p_adj); z > 0 means b ranks higher than a.
    """
    g = clean_groups(groups)
    labels = list(g)
    pooled = np.concatenate([g[k] for k in labels])
    ranks = stats.rankdata(pooled)
    n = len(pooled)
    _, counts = np.unique(pooled, return_counts=True)
    tie = (counts ** 3 - counts).sum() / (12 * (n - 1))
    mean_rank, start = {}, 0
    for k in labels:
        mean_rank[k] = ranks[start:start + len(g[k])].mean()
        start += len(g[k])
    rows = []
    for a, b in combinations(labels, 2):
        se = np.sqrt((n * (n + 1) / 12 - tie) * (1 / len(g[a]) + 1 / len(g[b])))
        z = (mean_rank[b] - mean_rank[a]) / se if se > 0 else 0.0
        rows.append([a, b, float(z), float(2 * stats.norm.sf(abs(z)))])
    adj = holm([r[3] for r in rows]) if adjust == "holm" else [r[3] for r in rows]
    return [tuple(r + [pa]) for r, pa in zip(rows, adj)]


def holm(pvals):
    """Holm (1979) step-down adjustment; NaNs are left as NaN and not counted."""
    p = np.asarray(pvals, float)
    out = np.full_like(p, np.nan)
    idx = np.where(~np.isnan(p))[0]
    m = len(idx)
    order = idx[np.argsort(p[idx])]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        out[i] = running
    return out.tolist()


def cochran_armitage(successes, totals, scores=None):
    """Cochran-Armitage test for a linear trend in proportions across ordered years.

    Returns (z, p_two_sided)."""
    x = np.asarray(successes, float)
    n = np.asarray(totals, float)
    s = np.arange(len(x), dtype=float) if scores is None else np.asarray(scores, float)
    p_bar = x.sum() / n.sum()
    if p_bar in (0.0, 1.0):
        return 0.0, 1.0
    t = np.sum(s * (x - n * p_bar))
    var = p_bar * (1 - p_bar) * (np.sum(n * s ** 2) - np.sum(n * s) ** 2 / n.sum())
    z = t / np.sqrt(var)
    return float(z), float(2 * stats.norm.sf(abs(z)))


def nb_rate_ratios(df, count_col, kloc_col="kloc", year_col="cohort_year", base=2023):
    """Negative-binomial regression count ~ year + offset(log KLOC).

    The offset turns the model into one about rates per thousand lines, so a larger
    codebase is not counted as worse just for having more lines. Returns a dict with the
    rate ratio (and 95% CI) of each later year against `base`, and a likelihood-ratio
    p-value for "year has no effect".
    """
    import statsmodels.api as sm

    d = df[[count_col, kloc_col, year_col]].dropna()
    d = d[d[kloc_col] > 0]
    years = sorted(d[year_col].unique())
    others = [y for y in years if y != base]
    X = np.column_stack([np.ones(len(d))] + [(d[year_col] == y).astype(float) for y in others])
    y = d[count_col].astype(float).to_numpy()
    off = np.log(d[kloc_col].to_numpy(float))
    full = sm.NegativeBinomial(y, X, offset=off).fit(disp=0, maxiter=500)
    null = sm.NegativeBinomial(y, X[:, :1], offset=off).fit(disp=0, maxiter=500)
    lr = 2 * (full.llf - null.llf)
    out = {"n": len(d), "lr_p": float(stats.chi2.sf(lr, len(others)))}
    ci = full.conf_int()
    for i, yr in enumerate(others, start=1):
        out[f"rr_{yr}"] = float(np.exp(full.params[i]))
        out[f"rr_{yr}_lo"] = float(np.exp(ci[i][0]))
        out[f"rr_{yr}_hi"] = float(np.exp(ci[i][1]))
    out["base_rate_per_kloc"] = float(np.exp(full.params[0]))
    return out
