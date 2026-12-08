"""Round 3, Part C steps 10-13: curves, threshold crossings, comment effects, breakdowns and the accuracy caveat.

Reads data/droidcollection/partC.sqlite (texts + scores) and results/feedback3/partC/candidates_scored.csv; writes
CSV tables and figures to results/feedback3/partC/. No scoring.

    .venv/bin/python scripts/53_dc_mixing_analysis.py
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats as st  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("dc_prepare", Path(__file__).resolve().parent / "50_dc_prepare.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

OUT = P.OUT
FIGS = OUT / "figs"
T = P.THRESHOLD
SEED = 448
LEVELS = [0.0, 0.10, 0.25, 0.50, 0.75]
COLORS = {"append": "#2b6cb0", "splice": "#c05621", "add_human": "#2f855a", "add_ai": "#805ad5"}


def boot_ci(x, n=2000, seed=SEED):
    x = np.asarray(x, float)
    r = np.random.default_rng(seed)
    m = r.choice(x, size=(n, len(x)), replace=True).mean(1)
    return np.percentile(m, [2.5, 97.5])


def load():
    db = P.open_store()
    t = pd.read_sql("SELECT t.id, t.kind, t.base_id, t.experiment, t.placement, t.level, t.meta, s.droid_p_ai, "
                    "s.droid_logit_ai, s.droid_logit_human, s.droid_chunks, s.droid_tokens FROM texts t "
                    "LEFT JOIN scores s ON s.text_hash = t.text_hash WHERE t.kind IN ('code_mix', 'comment_mix')", db)
    if t.droid_p_ai.isna().any():
        raise SystemExit(f"{t.droid_p_ai.isna().sum()} mixed texts unscored; run 51_dc_score.py")
    t["logit_diff"] = t.droid_logit_ai - t.droid_logit_human
    meta = pd.json_normalize([json.loads(m) for m in t.meta])
    t = pd.concat([t.drop(columns="meta"), meta.drop(columns=["human_unit_sources"], errors="ignore")], axis=1)
    c = pd.read_csv(OUT / "candidates_scored.csv")
    return t, c


def describe(g, col="droid_p_ai"):
    lo, hi = boot_ci(g[col])
    q = g[col].quantile([0.1, 0.25, 0.5, 0.75, 0.9]).values
    out = {"files": len(g), "mean": g[col].mean(), "ci_lo": lo, "ci_hi": hi, "sd": g[col].std(),
           "q10": q[0], "q25": q[1], "median": q[2], "q75": q[3], "q90": q[4]}
    for name, thr in P.SENS_THRESHOLDS.items():
        out[f"flagged_{name}"] = (g[col] >= thr).mean()
    return out


def crossing(df, thr):
    """Per base file and placement: first nominal level with P(AI) < thr and the interpolated actual share there."""
    rows = []
    for (b, pl), g in df.groupby(["base_id", "placement"]):
        g = g.sort_values("level")
        p, s, lv = g.droid_p_ai.values, g.human_share_actual.values, g.level.values
        below = p < thr
        first = int(np.argmax(below)) if below.any() else None
        if first is None:
            lvl, sh = np.nan, np.nan
        elif first == 0:
            lvl, sh = 0.0, 0.0
        else:  # linear interpolation on the actual human share between the two levels around the crossing
            p0, p1, s0, s1 = p[first - 1], p[first], s[first - 1], s[first]
            sh = s0 + (p0 - thr) / (p0 - p1) * (s1 - s0) if p0 != p1 else s1
            lvl = lv[first]
        back_up = bool(below.any() and (~below[first:]).any())
        rows.append({"base_id": b, "placement": pl, "threshold": thr, "first_level_below": lvl,
                     "crossing_share_interp": sh, "never_crossed": first is None, "re_crossed_above": back_up})
    return pd.DataFrame(rows)


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    t, c = load()
    base = c[c.is_base].set_index("id")
    code = t[t.experiment == "code"].copy()
    com = t[t.experiment == "comment"].copy()
    checks = []

    # ---------------------------------------------------------------- checks
    z = code[code.level == 0].join(base.droid_p_ai.rename("base_p"), on="base_id")
    checks.append(("level 0 equals the base score (max |diff|)", float((z.droid_p_ai - z.base_p).abs().max())))
    checks.append(("base files", int(len(base))))
    checks.append(("code-mix texts (incl. level 0)", int(len(code))))
    checks.append(("code-mix texts that do not parse", int((~code.parses.astype(bool)).sum())))
    checks.append(("comment-mix texts", int(len(com))))
    checks.append(("comment-mix texts that do not parse", int((~com.parses.astype(bool)).sum())))
    nz = code[code.level > 0]
    checks.append(("max |actual - nominal| human share", float((nz.human_share_actual - nz.level).abs().max())))
    checks.append(("mean |actual - nominal| human share", float((nz.human_share_actual - nz.level).abs().mean())))
    ap = code.pivot_table(index=["base_id", "level"], columns="placement", values="human_sloc")
    checks.append(("append and splice use the same human SLOC (all equal)", bool((ap.append == ap.splice).all())))
    checks.append(("mixed SLOC = AI SLOC + human SLOC (all equal)",
                   bool((code.mixed_sloc == code.ai_sloc + code.human_sloc).all())))

    # ---------------------------------------------------------------- step 10: curves
    curve = pd.DataFrame([{"placement": pl, "level": lv, "mean_actual_share": g.human_share_actual.mean(),
                           "mean_token_share": g.human_token_share.mean(), **describe(g)}
                          for (pl, lv), g in code.groupby(["placement", "level"])])
    curve.to_csv(OUT / "code_mix_curve.csv", index=False)
    code[["base_id", "placement", "level", "human_share_actual", "human_token_share", "ai_sloc", "human_sloc",
          "human_units", "droid_chunks", "droid_tokens", "droid_p_ai", "droid_logit_ai", "logit_diff"]].sort_values(
        ["base_id", "placement", "level"]).to_csv(OUT / "code_mix_scores.csv", index=False)

    cr = pd.concat([crossing(code, thr).assign(threshold_name=name) for name, thr in P.SENS_THRESHOLDS.items()])
    cr.to_csv(OUT / "code_mix_crossings.csv", index=False)
    crs = []
    for (name, pl), g in cr.groupby(["threshold_name", "placement"]):
        sub = code[code.placement == pl]
        thr = g.threshold.iloc[0]
        row = {"threshold_name": name, "threshold": thr, "placement": pl, "files": len(g)}
        for lv in LEVELS:
            row[f"below_at_{int(lv * 100)}"] = (sub[sub.level == lv].droid_p_ai < thr).mean()
        row["never_below_by_75"] = g.never_crossed.mean()
        row["median_crossing_share"] = g.crossing_share_interp.median()
        row["mean_crossing_share_crossers"] = g.crossing_share_interp.mean()
        row["re_crossed_above"] = g.re_crossed_above.mean()
        crs.append(row)
    crs = pd.DataFrame(crs)
    crs.to_csv(OUT / "code_mix_crossing_summary.csv", index=False)

    # figure: curves with CI and spaghetti
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)
    for ax, pl in zip(axes[:2], ["append", "splice"]):
        sub = code[code.placement == pl]
        for b, g in sub.groupby("base_id"):
            g = g.sort_values("level")
            ax.plot(g.human_share_actual * 100, g.droid_p_ai, color=COLORS[pl], alpha=0.08, lw=0.8)
        cu = curve[curve.placement == pl]
        ax.plot(cu.level * 100, cu["mean"], color="black", lw=2, marker="o", label="mean (95% CI)")
        ax.fill_between(cu.level * 100, cu.ci_lo, cu.ci_hi, color="black", alpha=0.2)
        ax.plot(cu.level * 100, cu["median"], color="black", lw=1.2, ls=":", label="median")
        ax.axhline(T, color="red", ls="--", lw=1, label=f"threshold {T:.3f}")
        ax.set_title(f"{pl}: human code added (thin = one file)")
        ax.set_xlabel("human share of final SLOC (%)")
        ax.legend(loc="lower left", fontsize=8)
    axes[0].set_ylabel("DroidDetect P(AI)")
    ax = axes[2]
    for pl in ["append", "splice"]:
        cu = curve[curve.placement == pl]
        ax.plot(cu.level * 100, cu["mean"], marker="o", color=COLORS[pl], label=f"{pl} mean")
        ax.fill_between(cu.level * 100, cu.ci_lo, cu.ci_hi, color=COLORS[pl], alpha=0.2)
        ax.plot(cu.level * 100, cu[f"flagged_matched_50pct"], marker="s", ls="--", color=COLORS[pl],
                label=f"{pl}: share >= {T:.3f}")
    ax.plot([0, 75], [base.droid_p_ai.mean(), base.droid_p_ai.mean() * 0.25], color="grey", ls=":",
            label="proportional reference")
    ax.axhline(T, color="red", ls="--", lw=1)
    ax.set_title("both placements")
    ax.set_xlabel("human share of final SLOC (%)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGS / "code_mix_curves.png", dpi=150)
    plt.close(fig)

    # figure: distribution at each level (yes/no vs graded)
    fig, axes = plt.subplots(2, 5, figsize=(16, 5.5), sharex=True)
    bins = np.linspace(0, 1, 21)
    for i, pl in enumerate(["append", "splice"]):
        for j, lv in enumerate(LEVELS):
            ax = axes[i, j]
            ax.hist(code[(code.placement == pl) & (code.level == lv)].droid_p_ai, bins=bins, color=COLORS[pl])
            ax.axvline(T, color="red", ls="--", lw=1)
            ax.set_title(f"{pl}, {int(lv * 100)}% human", fontsize=9)
            if i == 1:
                ax.set_xlabel("P(AI)")
    fig.tight_layout()
    fig.savefig(FIGS / "code_mix_histograms.png", dpi=150)
    plt.close(fig)

    # crossing figure: share of files at or above each matched cut by level
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, pl in zip(axes, ["append", "splice"]):
        sub = code[code.placement == pl]
        for name, thr in P.SENS_THRESHOLDS.items():
            ax.plot([lv * 100 for lv in LEVELS], [(sub[sub.level == lv].droid_p_ai >= thr).mean() for lv in LEVELS],
                    marker="o", label=f"{name} ({thr:.3f})", lw=2.5 if name == "matched_50pct" else 1)
        ax.set_title(f"{pl}: share of base files still flagged")
        ax.set_xlabel("human share of final SLOC (%)")
        ax.legend(fontsize=7)
    axes[0].set_ylabel("share flagged as AI")
    fig.tight_layout()
    fig.savefig(FIGS / "code_mix_flagged_share.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- step 11: comments
    b0 = base[["droid_p_ai", "comment_lines", "inline_comments", "docstring_lines", "sloc"]].rename(
        columns={"droid_p_ai": "base_p"})
    b0["has_comments"] = (b0.comment_lines.fillna(0) + b0.inline_comments.fillna(0) + b0.docstring_lines.fillna(0)) > 0
    b0["orig_comment_share"] = (b0.comment_lines.fillna(0) + b0.docstring_lines.fillna(0)) / b0.sloc
    com = com.rename(columns={"sloc": "text_sloc"}).join(b0, on="base_id")
    com["variant"] = np.where(com.level > 0, com.placement + "_" + (com.level * 100).astype(int).astype(str), com.placement)
    com["delta"] = com.droid_p_ai - com.base_p
    com[["base_id", "variant", "placement", "level", "comment_share_actual", "droid_p_ai", "base_p", "delta",
         "has_comments", "orig_comment_share"]].to_csv(OUT / "comment_mix_scores.csv", index=False)
    order = ["original", "strip", "swap", "add_human_10", "add_human_25", "add_human_50", "add_ai_10", "add_ai_25",
             "add_ai_50"]
    rows = []
    for scope, ids in (("all base files", b0.index), ("base files with comments", b0[b0.has_comments].index)):
        bb = b0.loc[ids]
        rows.append({"scope": scope, "variant": "original", **describe(bb.rename(columns={"base_p": "droid_p_ai"})),
                     "mean_delta": 0.0, "wilcoxon_p": np.nan, "share_flips_to_below": 0.0})
        for v in order[1:]:
            g = com[(com.variant == v) & com.base_id.isin(ids)]
            w = st.wilcoxon(g.droid_p_ai, g.base_p).pvalue if (g.delta != 0).any() else np.nan
            rows.append({"scope": scope, "variant": v, **describe(g), "mean_delta": g.delta.mean(), "wilcoxon_p": w,
                         "share_flips_to_below": ((g.base_p >= T) & (g.droid_p_ai < T)).mean()})
    cms = pd.DataFrame(rows)
    cms.to_csv(OUT / "comment_mix_summary.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    ax = axes[0]
    s = cms[cms.scope == "base files with comments"].set_index("variant").loc[order]
    ax.errorbar(range(len(order)), s["mean"], yerr=[s["mean"] - s.ci_lo, s.ci_hi - s["mean"]], fmt="o", color="black")
    ax.plot(range(len(order)), s[f"flagged_matched_50pct"], "s", color="red", label=f"share >= {T:.3f}")
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels(order, rotation=40, ha="right", fontsize=8)
    ax.axhline(T, color="red", ls="--", lw=1)
    ax.set_title(f"comment variants, base files with comments (n={int(s.files.iloc[1])})")
    ax.set_ylabel("mean P(AI) (95% CI)")
    ax.legend(fontsize=8)
    ax = axes[1]
    s = cms[cms.scope == "all base files"].set_index("variant")
    for src in ["add_human", "add_ai"]:
        xs = [0] + [10, 25, 50]
        ys = [s.loc["strip", "mean"]] + [s.loc[f"{src}_{x}", "mean"] for x in (10, 25, 50)]
        lo = [s.loc["strip", "ci_lo"]] + [s.loc[f"{src}_{x}", "ci_lo"] for x in (10, 25, 50)]
        hi = [s.loc["strip", "ci_hi"]] + [s.loc[f"{src}_{x}", "ci_hi"] for x in (10, 25, 50)]
        ax.plot(xs, ys, marker="o", color=COLORS[src], label=f"{src.replace('add_', '')} comments added")
        ax.fill_between(xs, lo, hi, color=COLORS[src], alpha=0.2)
    ax.axhline(s.loc["original", "mean"], color="black", ls=":", label="original file")
    ax.axhline(T, color="red", ls="--", lw=1)
    ax.set_xlabel("comment lines as % of final SLOC (0 = stripped)")
    ax.set_title(f"adding comments to stripped code (all base files, n={int(s.files.iloc[0])})")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGS / "comment_mix.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- step 12: breakdowns
    eff = code.pivot_table(index="base_id", columns=["placement", "level"], values="droid_p_ai")
    per = pd.DataFrame(index=base.index)
    for pl in ["append", "splice"]:
        per[f"drop50_{pl}"] = eff[(pl, 0.0)] - eff[(pl, 0.5)]
        per[f"p75_{pl}"] = eff[(pl, 0.75)]
        x = cr[(cr.threshold_name == "matched_50pct") & (cr.placement == pl)].set_index("base_id")
        per[f"crossing_share_{pl}"] = x.crossing_share_interp
        per[f"never_{pl}"] = x.never_crossed
    cv = com.pivot_table(index="base_id", columns="variant", values="delta")
    per["strip_delta"] = cv["strip"]
    per["swap_delta"] = cv["swap"]
    per["add_human_50_delta"] = cv["add_human_50"]
    per["add_ai_50_delta"] = cv["add_ai_50"]
    per = per.join(base[["Label", "Source", "Generation_Mode", "Model_Family", "sloc", "classes", "defs_total",
                         "top_level_defs", "comment_lines", "droid_p_ai", "droid_chunks"]])
    per = per.join(b0[["has_comments", "orig_comment_share"]])
    per["sloc_bin"] = pd.qcut(per.sloc, 3, labels=["short", "medium", "long"]).astype(str)
    per["sloc_range"] = pd.qcut(per.sloc, 3).astype(str)
    per["classes_bin"] = np.where(per.classes > 0, "has class", "no class")
    per["defs_bin"] = pd.cut(per.defs_total, [0, 3, 6, 1000], labels=["2-3 defs", "4-6 defs", "7+ defs"]).astype(str)
    per["chunks_bin"] = np.where(per.droid_chunks > 1, "multi-chunk base", "single-chunk base")
    per.reset_index().rename(columns={"index": "base_id"}).to_csv(OUT / "per_file_effects.csv", index=False)
    metrics = ["droid_p_ai", "drop50_append", "drop50_splice", "p75_append", "p75_splice", "never_append",
               "never_splice", "crossing_share_append", "crossing_share_splice", "strip_delta", "swap_delta",
               "add_human_50_delta"]
    bd = []
    for by in ["Source", "Label", "Generation_Mode", "sloc_bin", "classes_bin", "defs_bin", "chunks_bin"]:
        for k, g in per.groupby(by):
            r = {"by": by, "group": k, "files": len(g)}
            if by == "sloc_bin":
                r["group"] = f"{k} {g.sloc.min()}-{g.sloc.max()}"
            for m in metrics:
                r[m] = g[m].astype(float).mean()
            bd.append(r)
    bd = pd.DataFrame(bd)
    bd.to_csv(OUT / "breakdown_by_group.csv", index=False)
    sp = []
    for v in ["sloc", "classes", "defs_total", "top_level_defs", "comment_lines", "orig_comment_share", "droid_chunks"]:
        for m in metrics[1:]:
            x = per[[v, m]].astype(float).dropna()
            rho, p = st.spearmanr(x[v], x[m])
            sp.append({"variable": v, "metric": m, "n": len(x), "spearman": rho, "p": p})
    pd.DataFrame(sp).to_csv(OUT / "breakdown_spearman.csv", index=False)

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for ax, by in zip(axes, ["Source", "sloc_bin", "defs_bin"]):
        groups = sorted(per[by].unique())
        for pl in ["append", "splice"]:
            sub = code[code.placement == pl].join(per[by], on="base_id")
            for gname in groups:
                cu = sub[sub[by] == gname].groupby("level").droid_p_ai.mean()
                ax.plot(cu.index * 100, cu.values, marker="o" if pl == "append" else "x",
                        ls="-" if pl == "append" else "--", label=f"{gname} ({pl})")
        ax.axhline(T, color="red", ls="--", lw=1)
        ax.set_title(f"mean P(AI) by {by}")
        ax.set_xlabel("human share (%)")
        ax.legend(fontsize=6, ncol=2)
    fig.tight_layout()
    fig.savefig(FIGS / "breakdown_curves.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- step 13: graded or yes/no?
    acc = []
    for pl in ["append", "splice"]:
        sub = code[code.placement == pl]
        slopes, r2s, conc, mono = [], [], [], []
        for b, g in sub.groupby("base_id"):
            g = g.sort_values("level")
            x, y = g.human_share_actual.values, g.droid_p_ai.values
            lr = st.linregress(x, y)
            slopes.append(lr.slope)
            r2s.append(lr.rvalue ** 2)
            steps = -np.diff(y)
            tot = y[0] - y[-1]
            conc.append(steps.max() / tot if tot > 0.05 else np.nan)
            mono.append(bool((np.diff(y) <= 0.02).all()))
        conc = np.array(conc)
        p_all = sub[sub.level > 0].droid_p_ai
        acc.append({"placement": pl, "files": len(slopes),
                    "pearson_share_vs_p_ai_pooled": st.pearsonr(sub.human_share_actual, sub.droid_p_ai)[0],
                    "spearman_share_vs_p_ai_pooled": st.spearmanr(sub.human_share_actual, sub.droid_p_ai)[0],
                    "pearson_token_share_vs_p_ai": st.pearsonr(sub.human_token_share, sub.droid_p_ai)[0],
                    "median_file_slope_per_100pct": np.median(slopes), "median_file_r2_linear": np.median(r2s),
                    "proportional_slope_reference": -base.droid_p_ai.mean(),
                    "files_monotone_non_increasing": np.mean(mono),
                    "median_share_of_total_drop_in_largest_step": np.nanmedian(conc),
                    "files_with_drop_over_0.05": int(np.isfinite(conc).sum()),
                    "share_of_those_with_80pct_drop_in_one_step": np.nanmean(conc[np.isfinite(conc)] >= 0.8),
                    "still_above_T_at_50": (sub[sub.level == 0.5].droid_p_ai >= T).mean(),
                    "still_above_T_at_75": (sub[sub.level == 0.75].droid_p_ai >= T).mean(),
                    "mixed_scores_extreme_(<0.1_or_>0.9)": ((p_all < 0.1) | (p_all > 0.9)).mean(),
                    "mixed_scores_middle_(0.3-0.7)": p_all.between(0.3, 0.7).mean(),
                    "bimodality_coefficient_mixed": (st.skew(p_all) ** 2 + 1) /
                    (st.kurtosis(p_all) + 3 * (len(p_all) - 1) ** 2 / ((len(p_all) - 2) * (len(p_all) - 3))),
                    "mean_abs_error_vs_proportional": (sub.droid_p_ai - (1 - sub.human_share_actual)).abs().mean(),
                    })
    pd.DataFrame(acc).to_csv(OUT / "accuracy_graded_vs_flip.csv", index=False)

    pd.DataFrame(checks, columns=["check", "value"]).to_csv(OUT / "checks.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 40):
        print(pd.DataFrame(checks, columns=["check", "value"]).to_string(index=False))
        print(curve[["placement", "level", "mean_actual_share", "mean_token_share", "files", "mean", "ci_lo", "ci_hi",
                     "median", "flagged_matched_50pct"]].round(3).to_string(index=False))
        print(crs.round(3).to_string(index=False))
        print(cms.round(3)[["scope", "variant", "files", "mean", "ci_lo", "ci_hi", "mean_delta", "wilcoxon_p",
                            "flagged_matched_50pct", "share_flips_to_below"]].to_string(index=False))
        print(bd.round(3).to_string(index=False))
        print(pd.DataFrame(acc).round(3).T.to_string())


if __name__ == "__main__":
    main()
