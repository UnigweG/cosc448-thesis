"""BinoDroid, our own AI-code detector: fit it on the benchmark training split, then score any set of code units.

Inputs are written by `10_ai_detect.py score` (detectors zeroshot and droid, which save the Binoculars-derived columns,
the DroidDetect log-odds and the DroidDetect embeddings). Nothing here needs a GPU.

  fit    choose the hyperparameters by grouped cross-validation inside the training split only, run the style-feature
         ablation, fit the final model on the training split
         -> data/ai/binodroid.pkl, results/binodroid_design.csv, results/binodroid_weights.csv
  score  apply the fitted model to benchmark, wild, control, repos and any public set that has inputs
         -> data/ai/scores/binodroid__<set>.csv

Then `10_ai_detect.py validate` compares BinoDroid with every other detector on the same splits and applies the gate.

    python scripts/10c_binodroid.py fit
    python scripts/10c_binodroid.py score
"""
import argparse
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from ai_detect import benchmark as bm
from ai_detect import binodroid as bd
from ai_detect import evaluate as ev
from common import RESULTS, ROOT

AI = ROOT / "data" / "ai"
SCORES = AI / "scores"
FEATURES = AI / "features"
MODEL = AI / "binodroid.pkl"


def _ai10():
    spec = importlib.util.spec_from_file_location("ai10", Path(__file__).parent / "10_ai_detect.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def unit_rows(set_name):
    """The unit table of a set (with text, language, split/label where the set has them)."""
    if set_name == "repos":
        return _ai10().load_units()
    f = AI / f"{set_name}.jsonl.gz"
    if not f.exists():
        raise SystemExit(f"no unit file for set {set_name}: {f}")
    return pd.DataFrame(bm.read_jsonl(f))


def load_inputs(set_name, units):
    """Join the units with the inputs of the two scorers. Returns (frame, embeddings) with one row per unit_id."""
    z = pd.read_csv(SCORES / f"zeroshot__{set_name}.csv")
    d = pd.read_csv(SCORES / f"droid__{set_name}.csv")
    emb = np.load(FEATURES / f"droid_emb__{set_name}.npy")
    if len(emb) != len(d):
        raise SystemExit(f"droid embeddings and scores of {set_name} are not aligned ({len(emb)} vs {len(d)})")
    d = d.assign(_row=np.arange(len(d))).drop_duplicates("unit_id")
    z = z.drop_duplicates("unit_id")
    z = z.reindex(columns=["unit_id"] + bd.LM_COLS)
    df = units.drop_duplicates("unit_id").merge(z, on="unit_id", how="left").merge(
        d[["unit_id", "droid_logit", "_row"]], on="unit_id", how="inner")
    return df.drop(columns="_row").reset_index(drop=True), emb[df["_row"].to_numpy()]


def cmd_fit(args):
    b = unit_rows("benchmark")
    df, emb = load_inputs("benchmark", b)
    tr = (df.split == "train").to_numpy()
    y, groups = df.label.to_numpy(), df.source.to_numpy()
    base = df[tr].reset_index(drop=True)
    e = emb[tr]
    style = bd.style_matrix([bm.normalize_text(t) for t in base.text])
    print(f"train rows {len(base)} ({int(base.label.sum())} AI), {base.source.nunique()} repositories", flush=True)

    p0, t0 = bd.select(base, e, base.label, base.source, style=None, use_style=False)
    p1, t1 = bd.select(base, e, base.label, base.source, style=style, use_style=True)

    # non-gate check on real agent-written code: AIDev AI units against the validation humans
    w, we = load_inputs("wild", unit_rows("wild"))
    wild_style = bd.style_matrix([bm.normalize_text(t) for t in w.text])
    v = df[(df.split == "val") & (df.label == 0)]
    ve = emb[v.index.to_numpy()]
    vstyle = bd.style_matrix([bm.normalize_text(t) for t in v.text])

    def wild_auc(params, use_style):
        m = bd.BinoDroid(params["n_pca"], params["C"], use_style).fit(base, e, base.label, style if use_style else None)
        sw = m.predict_proba(w, we, wild_style if use_style else None)
        sv = m.predict_proba(v, ve, vstyle if use_style else None)
        return ev.roc_auc(np.r_[np.ones(len(sw)), np.zeros(len(sv))], np.r_[sw, sv])

    a0, a1 = wild_auc(p0, False), wild_auc(p1, True)
    enter = bd.style_enters(p0["cv_auroc"], p1["cv_auroc"], a0, a1)
    chosen = p1 if enter else p0
    print(f"LM+Droid       : {p0}  AIDev AUROC {a0:.3f}", flush=True)
    print(f"LM+Droid+style : {p1}  AIDev AUROC {a1:.3f}", flush=True)
    print(f"style features {'ENTER' if enter else 'stay out'} (margin {bd.STYLE_MARGIN}); final {chosen}", flush=True)

    final = bd.BinoDroid(chosen["n_pca"], chosen["C"], chosen["use_style"]).fit(
        base, e, base.label, style if chosen["use_style"] else None)
    final.save(MODEL)
    final.weights().to_csv(RESULTS / "binodroid_weights.csv", header=["coefficient"])
    grid = pd.concat([t0.assign(variant="LM + Droid"), t1.assign(variant="LM + Droid + style")])
    decision = pd.DataFrame([{
        "variant": "LM + Droid", "cv_auroc": p0["cv_auroc"], "aidev_auroc": a0, "n_pca": p0["n_pca"], "C": p0["C"]},
        {"variant": "LM + Droid + style", "cv_auroc": p1["cv_auroc"], "aidev_auroc": a1, "n_pca": p1["n_pca"], "C": p1["C"]}])
    decision["margin_required"] = bd.STYLE_MARGIN
    decision["style_enters"] = enter
    decision["final_variant"] = "LM + Droid + style" if enter else "LM + Droid"
    decision.to_csv(RESULTS / "binodroid_design.csv", index=False, float_format="%.4f")
    grid.to_csv(RESULTS / "binodroid_cv_grid.csv", index=False, float_format="%.4f")
    print(final.weights().round(3).to_string())


def cmd_score(args):
    model = bd.BinoDroid.load(MODEL)
    sets = args.sets.split(",") if args.sets else ["benchmark", "wild", "control", "repos"]
    for name in sets:
        out = SCORES / f"binodroid__{name}.csv"
        if out.exists():
            print(f"{out.name} exists, skipping")
            continue
        if not (SCORES / f"droid__{name}.csv").exists():
            print(f"no inputs for {name}; run `10_ai_detect.py score` first")
            continue
        df, emb = load_inputs(name, unit_rows(name))
        style = bd.style_matrix([bm.normalize_text(t) for t in df.text]) if model.use_style else None
        pd.DataFrame({"unit_id": df.unit_id, "binodroid": model.predict_proba(df, emb, style)}).to_csv(out, index=False)
        print(f"wrote {out.name} ({len(df)} units)", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fit")
    p = sub.add_parser("score")
    p.add_argument("--sets", help="comma list (default benchmark,wild,control,repos)")
    args = ap.parse_args()
    {"fit": cmd_fit, "score": cmd_score}[args.cmd](args)


if __name__ == "__main__":
    main()
