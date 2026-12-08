"""Round 3, Part C step 10 follow-up analysis: whole-file human mixing, next to the original function-based version.

Reads data/droidcollection/partC.sqlite (kinds code_mix, code_mix_wf, wf_human_alone). No scoring. Same tables as
53 for the whole-file version (suffix _wholefile), plus a side-by-side comparison of both versions.

Outputs (results/feedback3/partC/):
  code_mix_wholefile_scores.csv, code_mix_wholefile_curve.csv, code_mix_wholefile_crossings.csv,
  code_mix_wholefile_crossing_summary.csv, accuracy_graded_vs_flip_wholefile.csv,
  wholefile_human_alone.csv (human part alone per base x level) + wholefile_human_alone_summary.csv,
  code_mix_versions_comparison.csv, checks_wholefile.csv,
  figs/code_mix_wholefile_curves.png, figs/code_mix_versions_compare.png

    .venv/bin/python scripts/56_dc_wholefile_analysis.py
"""
import importlib.util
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


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent / fn)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


P = _load("dc_prepare", "50_dc_prepare.py")
A = _load("dc_analysis", "53_dc_mixing_analysis.py")
OUT, FIGS, T, LEVELS, COLORS = P.OUT, P.OUT / "figs", P.THRESHOLD, A.LEVELS, A.COLORS
VERSIONS = {"functions": "code_mix", "wholefile": "code_mix_wf"}


def load(kind):
    db = P.open_store()
    t = pd.read_sql("SELECT t.id, t.base_id, t.placement, t.level, t.meta, s.droid_p_ai, s.droid_chunks FROM texts t "
                    "LEFT JOIN scores s ON s.text_hash = t.text_hash WHERE t.kind = ?", db, params=(kind,))
    if t.droid_p_ai.isna().any():
        raise SystemExit(f"{t.droid_p_ai.isna().sum()} '{kind}' texts unscored; run 51_dc_score.py")
    meta = pd.json_normalize([json.loads(m) for m in t.meta])
    keep = [c for c in meta.columns if c in ("human_share_actual", "human_sloc", "ai_sloc", "mixed_sloc", "target_human_sloc",
                                              "human_files", "human_units", "parses", "human_alone_id")]
    return pd.concat([t.drop(columns="meta"), meta[keep]], axis=1)


def accuracy(code, base_mean):
    acc = []
    for pl in ["append", "splice"]:
        sub = code[code.placement == pl]
        slopes, conc, mono = [], [], []
        for _, g in sub.groupby("base_id"):
            g = g.sort_values("level")
            x, y = g.human_share_actual.values, g.droid_p_ai.values
            slopes.append(st.linregress(x, y).slope)
            tot = y[0] - y[-1]
            conc.append((-np.diff(y)).max() / tot if tot > 0.05 else np.nan)
            mono.append(bool((np.diff(y) <= 0.02).all()))
        conc = np.array(conc)
        p = sub[sub.level > 0].droid_p_ai
        acc.append({"placement": pl, "files": len(slopes),
                    "spearman_share_vs_p_ai_pooled": st.spearmanr(sub.human_share_actual, sub.droid_p_ai)[0],
                    "median_file_slope_per_100pct": np.median(slopes), "proportional_slope_reference": -base_mean,
                    "files_monotone_non_increasing": np.mean(mono),
                    "files_with_drop_over_0.05": int(np.isfinite(conc).sum()),
                    "share_of_those_with_80pct_drop_in_one_step": np.nanmean(conc[np.isfinite(conc)] >= 0.8),
                    "still_above_T_at_50": (sub[sub.level == 0.5].droid_p_ai >= T).mean(),
                    "still_above_T_at_75": (sub[sub.level == 0.75].droid_p_ai >= T).mean(),
                    "mixed_scores_extreme_(<0.1_or_>0.9)": ((p < 0.1) | (p > 0.9)).mean(),
                    "mixed_scores_middle_(0.3-0.7)": p.between(0.3, 0.7).mean(),
                    "mean_abs_error_vs_proportional": (sub.droid_p_ai - (1 - sub.human_share_actual)).abs().mean()})
    return pd.DataFrame(acc)


def crossing_summary(code, cr):
    rows = []
    for (name, pl), g in cr.groupby(["threshold_name", "placement"]):
        sub, thr = code[code.placement == pl], g.threshold.iloc[0]
        row = {"threshold_name": name, "threshold": thr, "placement": pl, "files": len(g)}
        for lv in LEVELS:
            row[f"below_at_{int(lv * 100)}"] = (sub[sub.level == lv].droid_p_ai < thr).mean()
        row.update(never_below_by_75=g.never_crossed.mean(), median_crossing_share=g.crossing_share_interp.median(),
                   re_crossed_above=g.re_crossed_above.mean())
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    c = pd.read_csv(OUT / "candidates_scored.csv")
    base = c[c.is_base].set_index("id")
    fn, wf = load("code_mix"), load("code_mix_wf")
    alone = load("wf_human_alone")

    checks = []
    z = wf[wf.level == 0].join(base.droid_p_ai.rename("base_p"), on="base_id")
    checks += [("level 0 equals the base score (max |diff|)", float((z.droid_p_ai - z.base_p).abs().max())),
               ("whole-file mix texts", len(wf)), ("whole-file mixes that do not parse", int((~wf.parses.astype(bool)).sum())),
               ("same 200 base files as the function version", bool(set(wf.base_id) == set(fn.base_id) == set(base.index)))]
    nz = wf[wf.level > 0]
    checks += [("max |actual - nominal| human share", float((nz.human_share_actual - nz.level).abs().max())),
               ("mean |actual - nominal| human share", float((nz.human_share_actual - nz.level).abs().mean()))]
    ap = wf.pivot_table(index=["base_id", "level"], columns="placement", values="human_sloc")
    checks.append(("append and splice use the same human SLOC", bool((ap.append == ap.splice).all())))

    # human part alone
    al = alone[["base_id", "level", "droid_p_ai", "droid_chunks"]].rename(columns={"droid_p_ai": "human_alone_p_ai"})
    al.to_csv(OUT / "wholefile_human_alone.csv", index=False)
    als = al.groupby("level").human_alone_p_ai.agg(n="size", mean="mean", median="median", max="max",
                                                   share_le_005=lambda x: (x <= 0.05).mean(),
                                                   share_lt_05=lambda x: (x < 0.5).mean()).reset_index()
    als.to_csv(OUT / "wholefile_human_alone_summary.csv", index=False)
    checks.append(("human part alone <= 0.05 (share of base x level)", float((al.human_alone_p_ai <= 0.05).mean())))
    # joined human files can score higher than each file alone: human-alone P(AI) by number of files joined
    m = wf[wf.level > 0].merge(al, on=["base_id", "level"], validate="m:1")
    m[m.placement == "append"].groupby("human_files").human_alone_p_ai.agg(
        cases="size", median="median", mean="mean", share_le_005=lambda x: (x <= 0.05).mean()).reset_index().to_csv(
        OUT / "wholefile_human_alone_by_files_joined.csv", index=False)
    # clean subset: mixes whose human part alone really scores <= 0.05
    m["human_part_clean"] = m.human_alone_p_ai <= 0.05
    m.groupby(["human_part_clean", "placement", "level"]).agg(
        cases=("droid_p_ai", "size"), mean_share=("human_share_actual", "mean"), mean_p_ai=("droid_p_ai", "mean"),
        median_p_ai=("droid_p_ai", "median"), flagged_matched_50pct=("droid_p_ai", lambda x: (x >= T).mean()),
        mean_human_files=("human_files", "mean"), mean_human_alone=("human_alone_p_ai", "mean")).reset_index().to_csv(
        OUT / "wholefile_clean_subset.csv", index=False)

    # curves, crossings, accuracy
    wf.drop(columns=["id", "human_alone_id"]).sort_values(["base_id", "placement", "level"]).to_csv(
        OUT / "code_mix_wholefile_scores.csv", index=False)
    curve = pd.DataFrame([{"placement": pl, "level": lv, "mean_actual_share": g.human_share_actual.mean(),
                           "mean_human_files": g.human_files.mean(), **A.describe(g)}
                          for (pl, lv), g in wf.groupby(["placement", "level"])])
    curve.to_csv(OUT / "code_mix_wholefile_curve.csv", index=False)
    cr = pd.concat([A.crossing(wf, thr).assign(threshold_name=n) for n, thr in P.SENS_THRESHOLDS.items()])
    cr.to_csv(OUT / "code_mix_wholefile_crossings.csv", index=False)
    crs = crossing_summary(wf, cr)
    crs.to_csv(OUT / "code_mix_wholefile_crossing_summary.csv", index=False)
    acc = accuracy(wf, base.droid_p_ai.mean())
    acc.to_csv(OUT / "accuracy_graded_vs_flip_wholefile.csv", index=False)

    # comparison of the two versions
    comp = []
    for v, d in (("functions", fn), ("wholefile", wf)):
        for (pl, lv), g in d.groupby(["placement", "level"]):
            row = {"version": v, "placement": pl, "level": lv, "mean_actual_share": g.human_share_actual.mean(),
                   **{k: A.describe(g)[k] for k in ("mean", "ci_lo", "ci_hi", "median")}}
            for name in ("matched_50pct", "matched_25pct", "matched_10pct"):
                row[f"flagged_{name}"] = (g.droid_p_ai >= P.SENS_THRESHOLDS[name]).mean()
            comp.append(row)
    comp = pd.DataFrame(comp)
    comp.to_csv(OUT / "code_mix_versions_comparison.csv", index=False)
    pd.DataFrame(checks, columns=["check", "value"]).to_csv(OUT / "checks_wholefile.csv", index=False)

    # figure 1: whole-file curves (same layout as code_mix_curves.png)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)
    for ax, pl in zip(axes[:2], ["append", "splice"]):
        for _, g in wf[wf.placement == pl].groupby("base_id"):
            g = g.sort_values("level")
            ax.plot(g.human_share_actual * 100, g.droid_p_ai, color=COLORS[pl], alpha=0.08, lw=0.8)
        cu = curve[curve.placement == pl]
        ax.plot(cu.level * 100, cu["mean"], color="black", lw=2, marker="o", label="mean (95% CI)")
        ax.fill_between(cu.level * 100, cu.ci_lo, cu.ci_hi, color="black", alpha=0.2)
        ax.plot(cu.level * 100, cu["median"], color="black", lw=1.2, ls=":", label="median")
        ax.axhline(T, color="red", ls="--", lw=1, label=f"threshold {T:.3f}")
        ax.set_title(f"{pl}: whole human files added (thin = one file)")
        ax.set_xlabel("human share of final SLOC (%)")
        ax.legend(loc="lower left", fontsize=8)
    axes[0].set_ylabel("DroidDetect P(AI)")
    ax = axes[2]
    for pl in ["append", "splice"]:
        cu = curve[curve.placement == pl]
        ax.plot(cu.level * 100, cu["mean"], marker="o", color=COLORS[pl], label=f"{pl} mean")
        ax.fill_between(cu.level * 100, cu.ci_lo, cu.ci_hi, color=COLORS[pl], alpha=0.2)
        ax.plot(cu.level * 100, cu["flagged_matched_50pct"], marker="s", ls="--", color=COLORS[pl],
                label=f"{pl}: share >= {T:.3f}")
    bm = base.droid_p_ai.mean()
    ax.plot([0, 75], [bm, bm * 0.25], color="grey", ls=":", label="proportional reference")
    ax.axhline(T, color="red", ls="--", lw=1)
    ax.set_title("both placements (whole files)")
    ax.set_xlabel("human share of final SLOC (%)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGS / "code_mix_wholefile_curves.png", dpi=150)
    plt.close(fig)

    # figure 2: versions side by side
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=True)
    for ax, pl in zip(axes, ["append", "splice"]):
        for v, ls in (("functions", "--"), ("wholefile", "-")):
            cu = comp[(comp.version == v) & (comp.placement == pl)]
            ax.plot(cu.level * 100, cu["mean"], marker="o", ls=ls, color=COLORS[pl],
                    label=f"mean P(AI), {'cut-out functions' if v == 'functions' else 'whole files'}")
            ax.fill_between(cu.level * 100, cu.ci_lo, cu.ci_hi, color=COLORS[pl], alpha=0.15)
            ax.plot(cu.level * 100, cu.flagged_matched_50pct, marker="s", ls=ls, color="grey", lw=1,
                    label=f"share >= {T:.3f}, {'functions' if v == 'functions' else 'whole files'}")
        ax.plot([0, 75], [bm, bm * 0.25], color="black", ls=":", lw=1, label="proportional reference")
        ax.axhline(T, color="red", ls="--", lw=1)
        ax.set_title(f"{pl}: human material = cut-out functions vs whole files")
        ax.set_xlabel("human share of final SLOC (%)")
        ax.legend(fontsize=7, loc="lower left")
    axes[0].set_ylabel("DroidDetect P(AI) / share flagged")
    fig.tight_layout()
    fig.savefig(FIGS / "code_mix_versions_compare.png", dpi=150)
    plt.close(fig)

    with pd.option_context("display.width", 250, "display.max_columns", 40):
        print(pd.DataFrame(checks, columns=["check", "value"]).to_string(index=False))
        print(als.round(3).to_string(index=False))
        print(comp.round(3).to_string(index=False))
        print(crs.round(3).to_string(index=False))
        print(acc.round(3).T.to_string())


if __name__ == "__main__":
    main()
