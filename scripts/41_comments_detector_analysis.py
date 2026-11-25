"""Round 3, Part D step 17: ZeroGPT on comment-only text vs DroidDetect on the code, same files.

Input: results/feedback3/partD/tracking.csv, filled from Chrome (orders 1-40 = the 8 most-commented files per year
scored on ZeroGPT on 2026-11-24). GPTZero is not analysed: only 2 rows ran on model 5.0b; the other 8 ran on 3.3b,
which is unreliable (same text 0% on 5.0b, 100% on 3.3b) and is reported only in the README's limitations.

Outputs (results/feedback3/partD/):
  zerogpt_by_year.csv           n, mean, median, min, max, share >= 50% of ZeroGPT AI% per year (+ DroidDetect)
  zerogpt_vs_droid_spearman.csv Spearman(droid_p_ai, zerogpt_ai_pct) overall and per year
  zerogpt_vs_droid_agreement.csv 2x2 counts: ZeroGPT >= 50 vs DroidDetect >= 0.5 (and the round-1 50% matched cut 0.773)
  zerogpt_vs_droid_files.csv    the 40 scored files with both scores and the disagreement flag
  figs/zerogpt_vs_droid_by_year.png

    .venv/bin/python scripts/41_comments_detector_analysis.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS  # noqa: E402

OUT = RESULTS / "feedback3" / "partD"
DROID_CUTS = {"0.5": 0.5, "matched_50pct_round1": 0.773}  # link_matched_thresholds.csv, 50% row
ZG_CUT = 50.0
INK, MUTED, GRID = "#1f2328", "#6e7781", "#d0d7de"
POINT, MEDIAN = "#2f6fb5", "#1f2328"


def spearman(a, b):
    if len(a) < 3 or a.nunique() < 2 or b.nunique() < 2:
        return np.nan, np.nan
    r = spearmanr(a, b)
    return r.statistic, r.pvalue


def main():
    t = pd.read_csv(OUT / "tracking.csv")
    d = t[t.zerogpt_ai_pct.notna()].copy()
    assert len(d) == 40 and sorted(d.score_order) == list(range(1, 41)), "expected orders 1-40 scored"
    assert d.groupby("year").size().eq(8).all()

    by = d.groupby("year").agg(n=("text_id", "size"), zerogpt_mean=("zerogpt_ai_pct", "mean"),
                               zerogpt_median=("zerogpt_ai_pct", "median"), zerogpt_min=("zerogpt_ai_pct", "min"),
                               zerogpt_max=("zerogpt_ai_pct", "max"),
                               zerogpt_n_ge50=("zerogpt_ai_pct", lambda x: int((x >= ZG_CUT).sum())),
                               droid_mean=("droid_p_ai", "mean"), droid_median=("droid_p_ai", "median"),
                               droid_n_ge05=("droid_p_ai", lambda x: int((x >= 0.5).sum())),
                               truncated=("truncated", "sum"), chars_median=("chars", "median"))
    by["zerogpt_share_ge50"] = by.zerogpt_n_ge50 / by.n
    allrow = {"n": len(d), "zerogpt_mean": d.zerogpt_ai_pct.mean(), "zerogpt_median": d.zerogpt_ai_pct.median(),
              "zerogpt_min": d.zerogpt_ai_pct.min(), "zerogpt_max": d.zerogpt_ai_pct.max(),
              "zerogpt_n_ge50": int((d.zerogpt_ai_pct >= ZG_CUT).sum()), "droid_mean": d.droid_p_ai.mean(),
              "droid_median": d.droid_p_ai.median(), "droid_n_ge05": int((d.droid_p_ai >= 0.5).sum()),
              "truncated": int(d.truncated.sum()), "chars_median": d.chars.median()}
    allrow["zerogpt_share_ge50"] = allrow["zerogpt_n_ge50"] / len(d)
    by.loc["all"] = allrow
    by.round(3).to_csv(OUT / "zerogpt_by_year.csv")
    print(by.round(2).to_string())

    rows = []
    for scope, g in [("all", d), *[(str(y), g) for y, g in d.groupby("year")]]:
        rho, p = spearman(g.droid_p_ai, g.zerogpt_ai_pct)
        rows.append({"scope": scope, "n": len(g), "spearman_rho": rho, "p_value": p,
                     "note": "ZeroGPT constant (all 0%); undefined" if g.zerogpt_ai_pct.nunique() < 2 else ""})
    # within-year view: rank both scores inside each year, then correlate (removes the year-level shift)
    w = d.assign(rz=d.groupby("year").zerogpt_ai_pct.rank(pct=True), rd=d.groupby("year").droid_p_ai.rank(pct=True))
    w = w[w.year != 2022]  # 2022 ZeroGPT is constant
    rho, p = spearman(w.rd, w.rz)
    rows.append({"scope": "within-year ranks (2023-2026)", "n": len(w), "spearman_rho": rho, "p_value": p,
                 "note": "both scores ranked inside each year; 2022 left out (ZeroGPT constant)"})
    sp = pd.DataFrame(rows)
    sp.round(4).to_csv(OUT / "zerogpt_vs_droid_spearman.csv", index=False)
    print(sp.round(3).to_string())

    ag = []
    for name, cut in DROID_CUTS.items():
        da, za = d.droid_p_ai >= cut, d.zerogpt_ai_pct >= ZG_CUT
        ag.append({"droid_cut": name, "droid_threshold": cut, "both_ai": int((da & za).sum()),
                   "droid_ai_zerogpt_human": int((da & ~za).sum()), "droid_human_zerogpt_ai": int((~da & za).sum()),
                   "both_human": int((~da & ~za).sum()), "agreement": float((da == za).mean())})
    ag = pd.DataFrame(ag)
    ag.round(3).to_csv(OUT / "zerogpt_vs_droid_agreement.csv", index=False)
    print(ag.to_string())

    d["zerogpt_ai"] = d.zerogpt_ai_pct >= ZG_CUT
    d["droid_ai_05"] = d.droid_p_ai >= 0.5
    d["disagree_05"] = d.zerogpt_ai != d.droid_ai_05
    cols = ["score_order", "text_id", "year", "repo", "path", "sloc", "chars", "truncated", "droid_p_ai",
            "zerogpt_ai_pct", "zerogpt_ai", "droid_ai_05", "disagree_05"]
    d[cols].sort_values(["year", "score_order"]).to_csv(OUT / "zerogpt_vs_droid_files.csv", index=False)

    plot(d)


def plot(d):
    years = sorted(d.year.unique())
    rng = np.random.default_rng(448)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharex=True)
    panels = [("zerogpt_ai_pct", "ZeroGPT AI% (comments and docstrings only)", (-5, 105), ZG_CUT),
              ("droid_p_ai", "DroidDetect P(AI) (whole file, code)", (-0.05, 1.05), 0.5)]
    for ax, (col, title, ylim, cut) in zip(axes, panels):
        for i, y in enumerate(years):
            v = d.loc[d.year == y, col].to_numpy()
            x = i + rng.uniform(-0.15, 0.15, len(v))
            ax.scatter(x, v, s=36, color=POINT, alpha=0.8, edgecolor="white", linewidth=1, zorder=3)
            ax.hlines(np.median(v), i - 0.28, i + 0.28, color=MEDIAN, linewidth=2, zorder=4)
        ax.axhline(cut, color=MUTED, linestyle=(0, (4, 3)), linewidth=1, zorder=1)
        ax.text(len(years) - 0.55, cut, f"cut {cut:g}", color=MUTED, fontsize=8, va="bottom", ha="right")
        ax.set_xticks(range(len(years)), [f"{y}\nn={int((d.year == y).sum())}" for y in years])
        ax.set_ylim(*ylim)
        ax.set_title(title, fontsize=10, color=INK, loc="left")
        ax.grid(axis="y", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
        ax.tick_params(colors=MUTED, labelsize=8)
    fig.suptitle("Same 40 files (8 most-commented per year): comment text vs code score. Bar = median.",
                 fontsize=10, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    (OUT / "figs").mkdir(exist_ok=True)
    fig.savefig(OUT / "figs" / "zerogpt_vs_droid_by_year.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
