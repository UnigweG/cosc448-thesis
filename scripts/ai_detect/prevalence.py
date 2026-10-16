"""From flagged units to "what share of this repository (or year) is AI-generated?".

The share of units a detector flags is biased: it includes false positives and misses
false negatives. With the detector's sensitivity (TPR) and specificity (1 - FPR) measured
on the validation benchmark, the Rogan-Gladen estimator corrects it:

    true share = (flagged share + specificity - 1) / (sensitivity + specificity - 1)

clipped to [0, 1]. Uncertainty comes from both sources at once: units are resampled
(bootstrap), and TPR/FPR are redrawn from Beta posteriors given the validation counts.
Shares are weighted by SLOC so the answer is "share of lines", not "share of functions".
"""
import numpy as np
import pandas as pd


def rogan_gladen(p_obs, tpr, fpr):
    denom = tpr - fpr
    if denom <= 0:
        return np.nan  # detector no better than chance: prevalence not identifiable
    return float(np.clip((p_obs - fpr) / denom, 0.0, 1.0))


def estimate(flags, weights, tpr, fpr, n_pos, n_neg, n_boot=2000, seed=0):
    """Corrected AI share with a 95% interval.

    flags: bool per unit; weights: SLOC per unit; n_pos/n_neg: validation set sizes
    behind tpr/fpr."""
    flags = np.asarray(flags, bool)
    w = np.asarray(weights, float)
    if not len(flags) or w.sum() == 0:
        return {"units": 0, "flagged_share": np.nan, "ai_share": np.nan, "lo": np.nan, "hi": np.nan}
    obs = float((w * flags).sum() / w.sum())
    rng = np.random.default_rng(seed)
    tp, fp = tpr * n_pos, fpr * n_neg
    draws = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, len(flags), len(flags))
        p = (w[idx] * flags[idx]).sum() / max(w[idx].sum(), 1e-9)
        t = rng.beta(tp + 1, n_pos - tp + 1)
        f = rng.beta(fp + 1, n_neg - fp + 1)
        draws[i] = rogan_gladen(p, t, f)
    lo, hi = np.nanquantile(draws, [0.025, 0.975])
    return {"units": int(len(flags)), "sloc": float(w.sum()), "flagged_share": obs,
            "ai_share": rogan_gladen(obs, tpr, fpr), "lo": float(lo), "hi": float(hi)}


def by_group(df, group_cols, tpr, fpr, n_pos, n_neg, flag_col="flag", weight_col="sloc", **kw):
    rows = []
    for key, g in df.groupby(group_cols):
        key = key if isinstance(key, tuple) else (key,)
        rows.append({**dict(zip(group_cols, key)),
                     **estimate(g[flag_col], g[weight_col], tpr, fpr, n_pos, n_neg, **kw)})
    return pd.DataFrame(rows)
