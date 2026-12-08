"""Descriptive tables, Python only (plus the all-language repo breakdown asked for as context).

Meeting feedback items covered: enumerate the dataset before filtering; files per repo per year; raw means, medians
and standard deviations; the SLOC-band analysis set; test versus source; how much of each language each repo uses.

    python3 scripts/24_descriptive.py        # writes results/feedback/*.csv

Scope: all analysis tables use Python files only. Two scopes appear throughout:
  python = every Python file the detectors scored
  band   = Python files with 30-300 non-blank lines (the analysis set; no 10-line files against 200-line files)
The only all-language tables are the enumeration of the whole dataset (enum_*.csv) and the language share of each repo
(repo_language_*.csv); they are context and are not used in any analysis.
Everything here is counting and summary statistics of raw columns. Nothing is labelled AI.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS  # noqa: E402

OUT = RESULTS / "feedback"
OUT.mkdir(parents=True, exist_ok=True)
DETECT = RESULTS / "detect"
BAND_LO, BAND_HI = 30, 300
RAW = ["sloc", "lines", "bytes", "qwen_tokens"]


def stats(s):
    s = s.dropna()
    return pd.Series({"n": len(s), "mean": s.mean(), "median": s.median(), "std": s.std(ddof=1) if len(s) > 1 else np.nan,
                      "min": s.min(), "max": s.max()})


def summarise(df, by, cols):
    rows = []
    for key, g in df.groupby(by):
        key = key if isinstance(key, tuple) else (key,)
        for c in cols:
            r = stats(g[c])
            r["measure"] = c
            rows.append({**dict(zip(by, key)), **r.to_dict()})
    out = pd.DataFrame(rows)
    return out[by + ["measure", "n", "mean", "median", "std", "min", "max"]]


def reason_group(s):
    return s.fillna("").str.split(":").str[0].str.replace(r"\s*\(.*", "", regex=True)


def main():
    inv = pd.read_csv(DETECT / "file_inventory.csv", low_memory=False)
    f = pd.read_csv(DETECT / "file_level.csv", low_memory=False)
    inv["included"] = inv["included"].astype(str).str.lower().eq("yes")

    # ---- context, all languages: enumeration of the whole dataset (before any filtering) ---------------------------
    e = inv.groupby(["year", "language"]).agg(files_candidate=("path", "size"), files_included=("included", "sum"),
                                              repos=("repo", "nunique")).reset_index()
    e["files_excluded"] = e.files_candidate - e.files_included
    e.to_csv(OUT / "enum_year_language.csv", index=False)
    inv.groupby(["year", "language", "ext"]).agg(files_candidate=("path", "size"), files_included=("included", "sum")).reset_index().to_csv(
        OUT / "enum_year_language_ext.csv", index=False)
    inv.groupby(["year", "language"]).ext.nunique().rename("distinct_extensions").reset_index().to_csv(OUT / "enum_types_per_language.csv", index=False)
    r = inv.groupby(["year", "repo", "language"]).agg(files_candidate=("path", "size"), files_included=("included", "sum")).reset_index()
    sc = f.groupby(["year", "repo", "language"]).size().rename("files_scored").reset_index()
    r.merge(sc, how="left", on=["year", "repo", "language"]).fillna({"files_scored": 0}).to_csv(OUT / "enum_repo_year_language.csv", index=False)
    ex = inv[~inv.included].copy()
    ex["reason_group"] = reason_group(ex.reason)
    ex.groupby(["year", "reason_group"]).size().rename("files").reset_index().to_csv(OUT / "enum_exclusion_reasons.csv", index=False)

    # ---- context, all languages: how much of each language each repo uses --------------------------------------------
    lb = inv[inv.included].groupby(["year", "repo", "language"]).agg(files=("path", "size"), sloc=("sloc", "sum"), bytes=("bytes", "sum")).reset_index()
    tot = lb.groupby(["year", "repo"])[["files", "sloc"]].transform("sum")
    lb["share_of_repo_sloc"] = lb.sloc / tot.sloc
    lb["share_of_repo_files"] = lb.files / tot.files
    lb.sort_values(["year", "repo", "sloc"], ascending=[True, True, False]).to_csv(OUT / "repo_language_breakdown.csv", index=False)
    wide = lb.pivot_table(index=["year", "repo"], columns="language", values="share_of_repo_sloc", fill_value=0).round(4)
    wide.insert(0, "main_language", wide.idxmax(axis=1))
    wide.reset_index().to_csv(OUT / "repo_language_share_sloc_wide.csv", index=False)
    wide.reset_index().groupby(["year", "main_language"]).size().rename("repos").reset_index().to_csv(OUT / "repo_main_language_counts.csv", index=False)

    # ---- Python enumeration -------------------------------------------------------------------------------------------
    pinv = inv[inv.language == "python"].copy()
    pf = f[f.language == "python"].copy()
    band = pf[pf.sloc.between(BAND_LO, BAND_HI)].copy()
    pinv["reason_group"] = reason_group(pinv.reason)
    pinv["in_band"] = False
    key = set(zip(band.year, band.repo, band.path))
    pinv["in_band"] = [k in key for k in zip(pinv.year, pinv.repo, pinv.path)]
    rep = pinv.groupby(["year", "repo"]).agg(py_files_candidate=("path", "size"), py_files_included=("included", "sum"),
                                             py_in_band=("in_band", "sum")).reset_index()
    rep = rep.merge(pf.groupby(["year", "repo"]).size().rename("py_files_scored").reset_index(), how="left", on=["year", "repo"]).fillna({"py_files_scored": 0})
    rep.to_csv(OUT / "enum_python_repo_year.csv", index=False)
    yr = rep.groupby("year").agg(repos_with_python=("repo", "nunique"), py_files_candidate=("py_files_candidate", "sum"),
                                 py_files_included=("py_files_included", "sum"), py_files_scored=("py_files_scored", "sum"),
                                 py_in_band=("py_in_band", "sum")).reset_index()
    yr.to_csv(OUT / "enum_python_year.csv", index=False)
    pinv[~pinv.included].groupby(["year", "reason_group"]).size().rename("files").reset_index().to_csv(OUT / "enum_python_exclusion_reasons.csv", index=False)
    print(yr.to_string(index=False))

    # ---- band choices ---------------------------------------------------------------------------------------------------
    bands = [(0, 29), (30, 299), (50, 300), (300, 10 ** 9)]
    rows = [{"sloc_lo": lo, "sloc_hi": hi, "year": y, "files": int(((pf.year == y) & pf.sloc.between(lo, hi)).sum())}
            for lo, hi in bands for y in sorted(f.year.unique())]
    pd.DataFrame(rows).to_csv(OUT / "band_counts.csv", index=False)
    band.to_csv(OUT / "analysis_set_python_band.csv", index=False)

    # ---- raw statistics (mean, median, std; no classification) --------------------------------------------------------------
    for name, d in (("python", pf), ("band", band)):
        summarise(d, ["year"], RAW).to_csv(OUT / f"raw_stats_{name}_file_by_year.csv", index=False)
        per_repo = d.groupby(["year", "repo"]).agg(files=("path", "size"), sloc=("sloc", "sum"), bytes=("bytes", "sum")).reset_index()
        per_repo.to_csv(OUT / f"repo_sizes_{name}.csv", index=False)
        summarise(per_repo, ["year"], ["files", "sloc", "bytes"]).to_csv(OUT / f"raw_stats_{name}_repo_by_year.csv", index=False)

    # ---- test versus source ------------------------------------------------------------------------------------------------
    cols = ["sloc", "bino_score", "droid_p_ai", "obs_logppl", "perf_logppl", "xppl"]
    for name, d in (("python", pf), ("band", band)):
        d = d.assign(kind=np.where(d.is_test == 1, "test", "src"))
        summarise(d, ["year", "kind"], cols).to_csv(OUT / f"test_vs_src_{name}.csv", index=False)
        d.groupby("year").is_test.agg(["mean", "sum", "size"]).rename(columns={"mean": "test_file_share", "sum": "test_files", "size": "files"}).reset_index().to_csv(
            OUT / f"test_share_{name}.csv", index=False)
    print(f"analysis set: python sloc {BAND_LO}-{BAND_HI}: {len(band)} files in {band.groupby('year').repo.nunique().to_dict()} repos")


if __name__ == "__main__":
    main()
