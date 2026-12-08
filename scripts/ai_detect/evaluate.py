"""How good is a detector, and do the detectors agree with each other?

Accuracy is reported the way the detection literature does, so our numbers can be put
next to published baselines:
  AUROC            threshold-free ranking quality (DetectCodeGPT, Binoculars papers)
  TPR @ 1% / 5% FPR how much AI code is caught when at most 1% / 5% of human code is
                   wrongly flagged (Binoculars reports TPR @ 0.01% FPR)
  F1, balanced accuracy at a chosen threshold (Suh et al., DroidDetect report F1)
Every figure gets a 95% bootstrap confidence interval, resampling *groups* (a human unit
and its AI counterparts, or a repository) so near-duplicates do not shrink the interval.

Cross-referencing detectors (agreement):
  Spearman rho between score vectors (do they rank units the same way?)
  Cohen's kappa between flag decisions at each detector's own 5%-FPR threshold
  Error overlap: share of a detector's misses that another detector catches
"""
import numpy as np
import pandas as pd
from scipy import stats


def roc_auc(y, s):
    y = np.asarray(y, int)
    s = np.asarray(s, float)
    pos, neg = s[y == 1], s[y == 0]
    if not len(pos) or not len(neg):
        return np.nan
    r = stats.rankdata(np.concatenate([pos, neg]))
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def threshold_at_fpr(y, s, fpr):
    """Smallest threshold whose false-positive rate on the human units is <= fpr."""
    neg = np.sort(np.asarray(s, float)[np.asarray(y, int) == 0])
    if not len(neg):
        return np.nan
    k = int(np.floor(fpr * len(neg)))  # number of humans allowed above the threshold
    return float(np.nextafter(neg[len(neg) - k - 1], np.inf)) if k < len(neg) else -np.inf


def rates(y, s, thr):
    y = np.asarray(y, int)
    flag = np.asarray(s, float) >= thr
    tp, fn = int((flag & (y == 1)).sum()), int((~flag & (y == 1)).sum())
    fp, tn = int((flag & (y == 0)).sum()), int((~flag & (y == 0)).sum())
    tpr = tp / (tp + fn) if tp + fn else np.nan
    fpr = fp / (fp + tn) if fp + tn else np.nan
    prec = tp / (tp + fp) if tp + fp else np.nan
    f1 = 2 * prec * tpr / (prec + tpr) if prec and tpr and not np.isnan(prec) else 0.0
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn, "tpr": tpr, "fpr": fpr,
            "precision": prec, "f1": f1, "balanced_acc": (tpr + (1 - fpr)) / 2}


def summary(y, s, thr=None):
    y = np.asarray(y, int)
    s = np.asarray(s, float)
    ok = ~np.isnan(s)
    y, s = y[ok], s[ok]
    out = {"n": len(y), "n_ai": int(y.sum()), "auroc": roc_auc(y, s)}
    for f in (0.01, 0.05):
        t = threshold_at_fpr(y, s, f)
        out[f"tpr_at_{int(f * 100)}pct_fpr"] = rates(y, s, t)["tpr"]
    if thr is not None:
        out.update({f"thr_{k}": v for k, v in rates(y, s, thr).items()})
    return out


def bootstrap(y, s, groups=None, n_boot=1000, seed=0, thr=None):
    """Point estimates and 95% CIs for summary(), resampling groups with replacement."""
    y = np.asarray(y, int)
    s = np.asarray(s, float)
    groups = np.arange(len(y)) if groups is None else np.asarray(groups)
    uniq = np.unique(groups)
    members = {g: np.where(groups == g)[0] for g in uniq}
    rng = np.random.default_rng(seed)
    point = summary(y, s, thr)
    keys = [k for k, v in point.items() if isinstance(v, float)]
    draws = {k: [] for k in keys}
    for _ in range(n_boot):
        idx = np.concatenate([members[g] for g in rng.choice(uniq, len(uniq))])
        b = summary(y[idx], s[idx], thr)
        for k in keys:
            draws[k].append(b[k])
    for k in keys:
        v = np.array(draws[k], float)
        point[f"{k}_lo"], point[f"{k}_hi"] = np.nanquantile(v, [0.025, 0.975])
    return point


def agreement(scores: pd.DataFrame, y=None, fpr=0.05):
    """Pairwise agreement between detectors.

    scores: one column per detector (higher = more AI). If labels y are given, each
    detector is thresholded at `fpr` on the human units; otherwise at its own 90th
    percentile (i.e. each flags the top 10% of units)."""
    names = list(scores.columns)
    flags = {}
    for n in names:
        s = scores[n].to_numpy(float)
        thr = threshold_at_fpr(y, s, fpr) if y is not None else np.nanquantile(s, 0.9)
        flags[n] = s >= thr
    rows = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ok = scores[[a, b]].notna().all(axis=1).to_numpy()
            rho = stats.spearmanr(scores[a][ok], scores[b][ok]).statistic if ok.sum() > 2 else np.nan
            fa, fb = flags[a][ok], flags[b][ok]
            po = (fa == fb).mean()
            pe = fa.mean() * fb.mean() + (1 - fa.mean()) * (1 - fb.mean())
            kappa = (po - pe) / (1 - pe) if pe < 1 else np.nan
            row = {"a": a, "b": b, "n": int(ok.sum()), "spearman": rho, "kappa": kappa,
                   "both_flag_pct": 100 * (fa & fb).mean()}
            if y is not None:
                yy = np.asarray(y, int)[ok]
                miss_a = (yy == 1) & ~fa
                miss_b = (yy == 1) & ~fb
                row["b_catches_a_misses_pct"] = 100 * (miss_a & fb).sum() / max(1, miss_a.sum())
                row["a_catches_b_misses_pct"] = 100 * (miss_b & fa).sum() / max(1, miss_b.sum())
            rows.append(row)
    return pd.DataFrame(rows)


def flag_rate(scores, thr, groups=None, n_boot=1000, seed=0):
    """Share of units scoring >= thr, with a 95% CI that resamples groups (repository or
    original unit). With only human units this is the false-positive rate; with only AI
    units it is the true-positive rate."""
    s = np.asarray(scores, float)
    ok = ~np.isnan(s)
    s = s[ok]
    groups = np.arange(len(s)) if groups is None else np.asarray(groups)[ok]
    if not len(s):
        return {"n": 0, "rate": np.nan, "lo": np.nan, "hi": np.nan}
    flags = s >= thr
    uniq = np.unique(groups)
    members = {g: np.where(groups == g)[0] for g in uniq}
    rng = np.random.default_rng(seed)
    draws = np.empty(n_boot)
    for i in range(n_boot):
        idx = np.concatenate([members[g] for g in rng.choice(uniq, len(uniq))])
        draws[i] = flags[idx].mean()
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return {"n": int(len(s)), "rate": float(flags.mean()), "lo": float(lo), "hi": float(hi)}


# Validation gate (docs/ai_detection.md): decided before any result was seen and never loosened.
GATE_AUROC_LO = 0.75      # 95% CI lower bound of AUROC on the benchmark test split
GATE_TPR_AT_5FPR = 0.5    # TPR when 5% of human units are wrongly flagged
GATE_TRACED_AUROC_LO = 0.6  # traced units ranked above the rest of their repositories


def gate(test_row, traced_row=None):
    """Does a detector pass the gate? Returns a dict of the three checks and the verdict.

    test_row / traced_row are rows of bootstrap(): the benchmark test split, and the in-repo
    traced-vs-rest comparison (None when no traced units were scored, which is a fail)."""
    checks = {
        "auroc_lo_ok": bool(test_row["auroc_lo"] > GATE_AUROC_LO),
        "tpr_ok": bool(test_row["tpr_at_5pct_fpr"] >= GATE_TPR_AT_5FPR),
        "traced_ok": bool(traced_row is not None and traced_row["auroc_lo"] > GATE_TRACED_AUROC_LO),
    }
    checks["passed"] = all(checks.values())
    return checks
