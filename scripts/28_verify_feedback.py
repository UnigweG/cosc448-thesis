"""Independent re-computation of the feedback-work tables. Writes results/feedback/VERIFICATION.md.

Each check recomputes a number a different way from the script that produced it (raw `git` commands, raw SQLite chunk
rows, plain-Python statistics, an independent file listing) and compares. A failed check is printed and listed in the
report; nothing is silently adjusted. A last group checks that every number quoted in README.md equals the value in the data.

    python3 scripts/28_verify_feedback.py
"""
import math
import os
import sqlite3
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, RESULTS, ROOT  # noqa: E402

OUT = RESULTS / "feedback"
DETECT = RESULTS / "detect"
CLT_GIT = "/Library/Developer/CommandLineTools/usr/bin/git"
GIT = os.environ.get("GIT", CLT_GIT if Path(CLT_GIT).exists() else "git")
SRC_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".go", ".php", ".rb",
           ".rs", ".kt", ".swift", ".m", ".sql", ".html", ".css"}
VENDOR = {"node_modules", "venv", "site-packages", "dist", "build", "vendor", "bower_components", "third_party", ".venv"}
results = []  # (area, check, passed, detail)


def git(repo, *a):
    return subprocess.run([GIT, "-C", str(repo), *a], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def check(area, name, ok, detail=""):
    results.append((area, name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + f"[{area}] {name} {detail}", flush=True)


def close(a, b, tol=1e-9):
    return a == b or (a is not None and b is not None and not (math.isnan(a) or math.isnan(b)) and abs(a - b) <= tol * max(1, abs(a), abs(b)))


def is_py_source(path):
    parts = path.split("/")
    return path.endswith(".py") and not any(p in VENDOR for p in parts[:-1])


def main():
    inv = pd.read_csv(DETECT / "file_inventory.csv", low_memory=False)
    inv["inc"] = inv.included.astype(str).str.lower().eq("yes")
    f = pd.read_csv(DETECT / "file_level.csv", low_memory=False)
    py = f[f.language == "python"]
    pinv = inv[inv.language == "python"]
    band = py[py.sloc.between(30, 300)]

    # ------------------------------------------------------------------ enumeration (all languages = context; Python = analysis)
    bad = []
    for (y, repo), g in inv.groupby(["year", "repo"]):
        out = git(DATA / str(y) / repo, "ls-tree", "-r", "--name-only", g.sha.iloc[0])
        n = sum(1 for p in out.splitlines() if "." in p.rsplit("/", 1)[-1] and "." + p.rsplit(".", 1)[-1].lower() in SRC_EXT)
        if n != len(g):
            bad.append((y, repo, n, len(g)))
    check("enumeration", "candidate files per repo equal an independent `git ls-tree` count (all 73 repos, all languages)", not bad, f"mismatches: {bad[:3]}")
    bad = []
    for (y, repo), g in pinv.groupby(["year", "repo"]):
        out = git(DATA / str(y) / repo, "ls-tree", "-r", "--name-only", g.sha.iloc[0])
        if sum(p.endswith(".py") for p in out.splitlines()) != len(g):
            bad.append((y, repo))
    check("enumeration", "Python candidate files per repo equal `git ls-tree` .py count", not bad, f"mismatches: {bad[:3]}")
    check("enumeration", "inventory rows are unique per (year, repo, path)", not inv.duplicated(["year", "repo", "path"]).any())
    e = pd.read_csv(OUT / "enum_year_language.csv")
    check("enumeration", "included + excluded = candidates in enum_year_language.csv", (e.files_included + e.files_excluded == e.files_candidate).all() and e.files_candidate.sum() == len(inv))
    check("enumeration", "scored files = included files minus recorded failures", len(f) == int(inv.inc.sum()) - len(pd.read_csv(DETECT / "failed.csv")))
    check("enumeration", "file_level rows are unique per (year, repo, path)", not f.duplicated(["year", "repo", "path"]).any())
    er = pd.read_csv(OUT / "enum_repo_year_language.csv")
    check("enumeration", "repo x year x language table sums to the inventory (candidates, included, scored)",
          er.files_candidate.sum() == len(inv) and er.files_included.sum() == inv.inc.sum() and er.files_scored.sum() == len(f))
    check("enumeration", "extension table sums to the inventory", pd.read_csv(OUT / "enum_year_language_ext.csv").files_candidate.sum() == len(inv))
    check("enumeration", "exclusion reasons sum to the number of excluded files", pd.read_csv(OUT / "enum_exclusion_reasons.csv").files.sum() == int((~inv.inc).sum()))
    ey = pd.read_csv(OUT / "enum_python_year.csv").set_index("year")
    ok = all(ey.loc[y, "py_files_candidate"] == (pinv.year == y).sum() and ey.loc[y, "py_files_included"] == pinv[pinv.year == y].inc.sum()
             and ey.loc[y, "py_files_scored"] == (py.year == y).sum() and ey.loc[y, "py_in_band"] == (band.year == y).sum()
             and ey.loc[y, "repos_with_python"] == pinv[pinv.year == y].repo.nunique() for y in ey.index)
    check("enumeration", "Python year table (candidates, included, scored, in band, repos) equals direct filters", ok)
    check("enumeration", "Python exclusion reasons sum to the excluded Python files", pd.read_csv(OUT / "enum_python_exclusion_reasons.csv").files.sum() == int((~pinv.inc).sum()))
    pr = pd.read_csv(OUT / "enum_python_repo_year.csv")
    check("enumeration", "Python repo x year table sums to the Python totals",
          pr.py_files_candidate.sum() == len(pinv) and pr.py_files_scored.sum() == len(py) and pr.py_in_band.sum() == len(band))

    # ------------------------------------------------------------------ per-file basics from the blobs (Python sample)
    sample = py.sample(250, random_state=1)
    bad_bytes = bad_lines = bad_sloc = 0
    for (y, repo), g in sample.groupby(["year", "repo"]):
        p = subprocess.Popen([GIT, "-C", str(DATA / str(y) / repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        for r in g.itertuples():
            p.stdin.write(r.content_hash.encode() + b"\n")
            p.stdin.flush()
            hdr = p.stdout.readline().split()
            raw = p.stdout.read(int(hdr[2]))
            p.stdout.read(1)
            ls = raw.decode("utf-8", "replace").splitlines()
            bad_bytes += len(raw) != r.bytes
            bad_lines += len(ls) != r.lines
            bad_sloc += sum(1 for l in ls if l.strip()) != r.sloc
        p.stdin.close()
        p.wait()
    check("file level", "bytes, lines and sloc of 250 random Python files equal a re-read of the git blob", not (bad_bytes or bad_lines or bad_sloc),
          f"bad bytes {bad_bytes}, lines {bad_lines}, sloc {bad_sloc}")

    # ------------------------------------------------------------------ raw statistics (plain Python, not pandas)
    for scope, d in (("python", py), ("band", band)):
        rs = pd.read_csv(OUT / f"raw_stats_{scope}_file_by_year.csv")
        bad = []
        for y in sorted(d.year.unique()):
            for m in ("sloc", "bytes", "lines", "qwen_tokens"):
                xs = [float(v) for v in d.loc[d.year == y, m].tolist()]
                row = rs[(rs.year == y) & (rs.measure == m)].iloc[0]
                exp = (len(xs), statistics.fmean(xs), statistics.median(xs), statistics.stdev(xs) if len(xs) > 1 else float("nan"), min(xs), max(xs))
                got = (row.n, row["mean"], row["median"], row["std"], row["min"], row["max"])
                if not all(close(a, b) for a, b in zip(exp, got)):
                    bad.append((y, m))
        check("raw stats", f"{scope}: per-year n, mean, median, sample std, min, max of sloc/bytes/lines/tokens (statistics module)", not bad, str(bad[:2]))
        rr = pd.read_csv(OUT / f"raw_stats_{scope}_repo_by_year.csv")
        per_repo = d.groupby(["year", "repo"]).agg(files=("path", "size"), sloc=("sloc", "sum"))
        bad = []
        for y in sorted(d.year.unique()):
            for m in ("files", "sloc"):
                xs = [float(v) for v in per_repo.xs(y, level="year")[m].tolist()]
                row = rr[(rr.year == y) & (rr.measure == m)].iloc[0]
                if not (row.n == len(xs) and close(row["mean"], statistics.fmean(xs)) and close(row["median"], statistics.median(xs))):
                    bad.append((y, m))
        check("raw stats", f"{scope}: files and SLOC per repo by year match statistics module", not bad, str(bad))
    bc = pd.read_csv(OUT / "band_counts.csv")
    ok = all(int(bc[(bc.sloc_lo == lo) & (bc.sloc_hi == hi) & (bc.year == y)].files.iloc[0]) == int(((py.year == y) & py.sloc.between(lo, hi)).sum())
             for lo, hi in ((0, 29), (30, 299), (50, 300), (300, 10 ** 9)) for y in range(2022, 2027))
    check("raw stats", "band_counts match direct filters for every band and year", ok)
    ab = pd.read_csv(OUT / "analysis_set_python_band.csv", low_memory=False)
    check("raw stats", "analysis set = Python files with 30 <= sloc <= 300 (and only those)",
          len(ab) == len(band) and ab.sloc.between(30, 300).all() and (ab.language == "python").all(), f"{len(ab)} files")

    # ------------------------------------------------------------------ test vs src
    ts = pd.read_csv(OUT / "test_vs_src_python.csv")
    bad = []
    for (y, kind), g in py.assign(kind=np.where(py.is_test == 1, "test", "src")).groupby(["year", "kind"]):
        row = ts[(ts.year == y) & (ts.kind == kind) & (ts.measure == "droid_p_ai")].iloc[0]
        if not (row.n == len(g) and close(row["mean"], statistics.fmean(g.droid_p_ai.tolist())) and close(row["median"], statistics.median(g.droid_p_ai.tolist()))):
            bad.append((y, kind))
    check("test vs src", "droid mean/median/n by year and test/src equal the statistics module (all Python)", not bad, str(bad))
    tsh = pd.read_csv(OUT / "test_share_python.csv").set_index("year")
    check("test vs src", "test file share by year equals a direct count", all(tsh.loc[y, "test_files"] == (py[py.year == y].is_test == 1).sum() for y in tsh.index))

    # ------------------------------------------------------------------ language by repo (all languages, context)
    lb = pd.read_csv(OUT / "repo_language_breakdown.csv")
    s = lb.groupby(["year", "repo"])[["share_of_repo_sloc", "share_of_repo_files"]].sum()
    check("language by repo", "shares of SLOC and of files sum to 1 for every repo", np.allclose(s.values, 1.0), f"repos {len(s)}")
    ref = inv[inv.inc].groupby(["year", "repo", "language"]).sloc.sum()
    got = lb.set_index(["year", "repo", "language"]).sloc
    check("language by repo", "SLOC per repo x language equals the inventory's included files", (ref.reindex(got.index) == got).all() and len(ref) == len(got))
    wide = pd.read_csv(OUT / "repo_language_share_sloc_wide.csv")
    check("language by repo", "wide table has 73 repos and main_language is the largest share",
          len(wide) == 73 and all(r[r.main_language] == r.drop(["year", "repo", "main_language"]).astype(float).max() for _, r in wide.iterrows()))

    # ------------------------------------------------------------------ detector rows against raw chunk store
    db_path = ROOT / "data" / "detect" / "detect.sqlite"
    if db_path.exists():
        db = sqlite3.connect(db_path)
        bad_b = bad_d = bad_id = 0
        for r in py.sample(300, random_state=2).itertuples():
            q = (r.year, r.repo, r.path, r.content_hash)
            b = db.execute("SELECT n_scored, score, obs_logppl, perf_logppl, xppl FROM bino_chunks WHERE year=? AND repo=? AND path=? AND content_hash=?", q).fetchall()
            d = db.execute("SELECT n_tokens, p_ai FROM droid_chunks WHERE year=? AND repo=? AND path=? AND content_hash=?", q).fetchall()
            bad_b += not close(sum(x[1] * x[0] for x in b) / sum(x[0] for x in b), r.bino_score, 1e-6)
            bad_id += not all(close(x[1], x[3] / x[4], 1e-6) for x in b)
            bad_d += not close(sum(x[1] * x[0] for x in d) / sum(x[0] for x in d), r.droid_p_ai, 1e-6)
        check("detectors", "file bino_score = token-weighted mean of chunk scores (300 Python files, raw SQLite chunks)", bad_b == 0, f"bad {bad_b}")
        check("detectors", "every chunk's score = perf_logppl / xppl (the Binoculars definition)", bad_id == 0, f"bad {bad_id}")
        check("detectors", "file droid_p_ai = token-weighted mean of chunk p(AI)", bad_d == 0, f"bad {bad_d}")
    else:
        check("detectors", "raw chunk store present", False, "data/detect/detect.sqlite missing; chunk-level checks skipped")
    check("detectors", "droid_label agrees with droid_p_ai >= 0.5 on every file", ((f.droid_p_ai >= 0.5) == (f.droid_label == "MACHINE_GENERATED")).all())

    # ------------------------------------------------------------------ curves, features, calibration
    curves = pd.read_csv(OUT / "threshold_curves.csv")
    bad = []
    for scope, d in (("band", band), ("python", py)):
        for y in range(2022, 2027):
            gy = d[d.year == y]
            for det, col, t, fn in (("droid", "droid_p_ai", 0.5, lambda s, t: s >= t), ("binoculars", "bino_score", 0.9, lambda s, t: s <= t)):
                c = curves[(curves.scope == scope) & (curves.year == y) & (curves.detector == det) & (curves.threshold.round(2) == t)]
                if not close(float(c.share_flagged.iloc[0]), float(fn(gy[col], t).mean())):
                    bad.append((scope, y, det))
    check("curves", "threshold-curve points (droid >= 0.5, binoculars <= 0.9) equal direct shares (both scopes, all years)", not bad, str(bad[:2]))
    fe = pd.read_csv(OUT / "detector_features_2022_vs_later.csv")
    row = fe[(fe.scope == "band") & (fe.feature == "droid_p_ai")].iloc[0]
    a, b = band[band.year.between(2023, 2025)].droid_p_ai.to_numpy(), band[band.year == 2022].droid_p_ai.to_numpy()
    brute = (np.sum(a[:, None] > b[None, :]) + 0.5 * np.sum(a[:, None] == b[None, :])) / (len(a) * len(b))
    check("features", "AUC of droid_p_ai (2023-25 vs 2022, band) equals a brute-force pairwise count", close(row.auc_later_more_ai_than_2022, float(brute), 1e-9), f"{brute:.4f}")
    a, b = -band[band.year.between(2023, 2025)].bino_score.to_numpy(), -band[band.year == 2022].bino_score.to_numpy()
    brute = (np.sum(a[:, None] > b[None, :]) + 0.5 * np.sum(a[:, None] == b[None, :])) / (len(a) * len(b))
    row = fe[(fe.scope == "band") & (fe.feature == "bino_score")].iloc[0]
    check("features", "AUC of inverted bino_score equals a brute-force pairwise count", close(row.auc_later_more_ai_than_2022, float(brute), 1e-9), f"{brute:.4f}")

    pc = pd.read_csv(OUT / "calibration_2022_anchored_python_scopes.csv")
    bad = []
    for scope, g in (("band", band), ("python", py)):
        b0 = g[g.year == 2022]
        for alpha in (0.05, 0.10):
            td, tb = float(np.percentile(b0.droid_p_ai, 100 * (1 - alpha))), float(np.percentile(b0.bino_score, 100 * alpha))
            for y in (2022, 2023, 2024, 2025, 2026):
                gy = g[g.year == y]
                r = pc[(pc.scope == scope) & (pc.alpha_2022_allowed == alpha) & (pc.year == y)].iloc[0]
                if not (close(r.droid_threshold, td) and close(r.droid_flag_share, float((gy.droid_p_ai > td).mean())) and close(r.bino_flag_share, float((gy.bino_score < tb).mean()))):
                    bad.append((scope, alpha, y))
    check("calibration", "2022-anchored thresholds and flagged shares recomputed with numpy.percentile (both scopes, 5% and 10%)", not bad, str(bad[:2]))
    z = pc[(pc.scope == "band") & (pc.alpha_2022_allowed == 0.0)]
    check("calibration", "at the 2022 extremes (band) 2022 flags 0 under both detectors",
          (z[z.year == 2022][["droid_flag_share", "bino_flag_share"]] == 0).all().all(),
          "later years: droid " + ", ".join(f"{v:.3f}" for v in z[z.year > 2022].droid_flag_share) + "; bino " + ", ".join(f"{v:.3f}" for v in z[z.year > 2022].bino_flag_share))
    wf = pd.read_csv(OUT / "calibration_2022_why_flagged.csv")
    b0 = band[band.year == 2022]
    row = wf[(wf.scope == "band") & (wf.slice == "kind") & (wf.value == "src")].iloc[0]
    check("calibration", "2022 flagged share (Droid >= 0.5) for source files equals a direct count",
          close(row["droid_flag_share_0.5"], float((b0[b0.is_test == 0].droid_p_ai >= 0.5).mean())))

    # ------------------------------------------------------------------ link and agreement
    ln = pd.read_csv(OUT / "link_file_correlation.csv").set_index("scope")
    check("link", "file-level Spearman (droid vs inverted bino, band) matches pandas rank correlation",
          close(ln.loc["band", "spearman_droid_vs_bino_inverted"], band.droid_p_ai.corr(1 - band.bino_score, method="spearman")))
    check("link", "inverting Binoculars flips only the sign of the correlation", close(ln.loc["band", "spearman_droid_vs_bino_score"], -ln.loc["band", "spearman_droid_vs_bino_inverted"]))
    rm = pd.read_csv(OUT / "link_repo_means_band.csv")
    chk = band.groupby(["year", "repo"]).agg(n=("path", "size"), d=("droid_p_ai", "mean"), b=("bino_score", "mean"))
    chk = chk[chk.n >= 10].reindex(list(zip(rm.year, rm.repo)))
    check("link", "repo means equal a direct group mean (repos with >= 10 band files)", len(rm) == len(chk) and np.allclose(rm.droid_mean.values, chk.d.values) and np.allclose(rm.bino_mean.values, chk.b.values), f"{len(rm)} repos")
    m = pd.read_csv(OUT / "link_matched_thresholds.csv")
    row = m[(m.scope == "band") & (m.overall_share_flagged == 0.10)].iloc[0]
    fd, fb = band.droid_p_ai >= row.droid_threshold, band.bino_score <= row.bino_threshold
    check("link", "matched-threshold table: both/each counts equal a direct count", int(fd.sum()) == row.files_flagged_each and int((fd & fb).sum()) == row["both"], f"each {int(fd.sum())}, both {int((fd & fb).sum())}")
    check("link", "matched thresholds are the quantiles of each score (droid 90th, binoculars 10th percentile)",
          close(row.droid_threshold, float(band.droid_p_ai.quantile(0.9))) and close(row.bino_threshold, float(band.bino_score.quantile(0.1))))
    check("link", "matched-threshold 'both expected if independent' = flagged_each^2 / n",
          close(row.both_expected_if_independent, row.files_flagged_each ** 2 / len(band)))

    # ------------------------------------------------------------------ history against raw git (Python only)
    h = pd.read_csv(OUT / "history_file_level.csv")
    cl = pd.read_csv(OUT / "history_commit_level.csv")
    bad = []
    for (y, repo), g in cl.groupby(["year", "repo"]):
        log = git(DATA / str(y) / repo, "log", "--no-merges", "--format=C|%H", "--name-only")
        shas, cur, has = set(), None, False
        for line in log.splitlines():
            if line.startswith("C|"):
                cur, has = line[2:], False
            elif line.strip() and is_py_source(line.strip()) and cur and not has:
                shas.add(cur)
                has = True
        if len(shas) != len(g):
            bad.append((y, repo, len(shas), len(g)))
    check("history", "commits per repo that change a .py file equal an independent `git log --name-only` count", not bad, str(bad[:2]))
    bad = []
    for (y, repo), g in h.groupby(["year", "repo"]):
        ts = [int(x) for x in git(DATA / str(y) / repo, "log", "--no-merges", "--format=%at").split()]
        if not close(float(g.repo_history_days.iloc[0]), (max(ts) - min(ts)) / 86400, 1e-9):
            bad.append((y, repo))
    check("history", "repo history length (first to last commit) equals `git log` for every repo with Python files", not bad, str(bad[:2]))
    hs = h.dropna(subset=["commits"]).sample(120, random_state=3)
    bad_c = bad_a = bad_d = bad_bl = 0
    for r in hs.itertuples():
        rd = DATA / str(r.year) / r.repo
        log = git(rd, "log", "--no-merges", "--full-history", "--no-renames", "--numstat", "--format=C|%H|%an", "--", r.path)
        n = a = d = 0
        authors = set()
        for line in log.splitlines():
            if line.startswith("C|"):
                n += 1
                authors.add(line.split("|", 2)[2])
            elif line.strip():
                x, y_, _ = line.split("\t", 2)
                if x != "-":
                    a += int(x)
                    d += int(y_)
        bad_c += n != r.commits
        bad_a += a != r.lines_added_life or d != r.lines_deleted_life
        bad_d += len(authors) != r.authors
        au = [l[7:] for l in git(rd, "blame", "--line-porcelain", "-w", "HEAD", "--", r.path).splitlines() if l.startswith("author ")]
        bad_bl += not (len(au) == r.blame_lines and len(set(au)) == r.blame_authors)
    check("history", "commits per file equal `git log --full-history -- path` (120 random Python files)", bad_c == 0, f"bad {bad_c}")
    check("history", "lines added/deleted over a file's life equal `git log --numstat -- path`", bad_a == 0, f"bad {bad_a}")
    check("history", "distinct authors per file equal `git log` authors", bad_d == 0, f"bad {bad_d}")
    check("history", "blame line count and distinct blame authors equal a fresh `git blame`", bad_bl == 0, f"bad {bad_bl}")
    j = h.dropna(subset=["blame_lines"]).merge(f[["year", "repo", "path", "lines"]], on=["year", "repo", "path"])
    check("history", "blame line count equals file_level `lines` for (nearly) all files", (j.blame_lines == j.lines).mean() > 0.995, f"{(j.blame_lines == j.lines).mean():.4f}")
    rl = pd.read_csv(OUT / "history_repo_level.csv")
    chk = cl.groupby(["year", "repo"]).agg(ft=("files_touched", "sum"), ex=("files_existing", "sum"), nw=("files_new", "sum"), a=("lines_added", "sum"), d=("lines_deleted", "sum"), n=("commit", "size"))
    jj = rl.set_index(["year", "repo"]).join(chk, rsuffix="_c")
    check("history", "repo-level share on existing files, deleted/added and commit counts recomputed from commit rows",
          np.allclose(jj.share_touches_on_existing_files, jj.ex / jj.ft) and np.allclose(jj.deleted_over_added, jj.d / jj.a) and ((jj.nw + jj.ex) == jj.ft).all() and (jj.commits == jj.n).all())
    ys = pd.read_csv(OUT / "history_year_summary.csv")
    bad = []
    for y, g in rl.groupby("year"):
        for metric in ("share_touches_on_existing_files", "files_touched_mean", "commits"):
            row = ys[(ys.year == y) & (ys.metric == metric)].iloc[0]
            xs = g[metric].tolist()
            if not (close(row["mean"], statistics.fmean(xs)) and close(row["median"], statistics.median(xs))):
                bad.append((y, metric))
    check("history", "year summaries (mean/median over repos) match the statistics module", not bad, str(bad[:2]))
    sp = h.groupby(["year", "repo"]).repo_history_days.first().groupby("year").agg(["min", "max"])
    check("history", "project length: 2022 repos 30-85 days, 2023-25 repos 185+ days (the confound quoted in the README)",
          sp.loc[2022, "min"] > 29 and sp.loc[2022, "max"] < 86 and sp.loc[2023, "min"] > 185 and sp.loc[2024, "min"] > 185 and sp.loc[2025, "min"] > 185, str(sp.round(0).to_dict()))
    hb = pd.read_csv(OUT / "history_python_band_year_summary.csv")
    hh = h.merge(band[["year", "repo", "path"]], on=["year", "repo", "path"])
    row = hb[(hb.year == 2024) & (hb.metric == "commits")].iloc[0]
    xs = hh[hh.year == 2024].commits.dropna().tolist()
    check("history", "band history summary (2024 commits per file) matches the statistics module", row.files == len(xs) and close(row["mean"], statistics.fmean(xs)) and close(row["median"], statistics.median(xs)))

    # ------------------------------------------------------------------ drivers
    dr = pd.read_csv(OUT / "drivers_python_band_features.csv", low_memory=False)
    cor = pd.read_csv(OUT / "drivers_feature_correlations.csv").set_index("feature")
    ok = True
    for feat_ in ("sloc_total", "comment_line_share", "annotated_function_share"):
        x = dr[[feat_, "droid_p_ai"]].dropna()
        ok &= close(float(cor.loc[feat_, "spearman_droid_p_ai"]), float(x.corr(method="spearman").iloc[0, 1]))
    check("drivers", "feature-score Spearman values equal pandas on the stored feature table", ok)
    check("drivers", "sloc_total computed from the text equals the inventory's sloc for the same files", (dr.sloc_total == dr.sloc).mean() > 0.999, f"{(dr.sloc_total == dr.sloc).mean():.4f} equal")
    dec = pd.read_csv(OUT / "drivers_binoculars_decomposition.csv")
    check("drivers", "Binoculars log identity log(score) = log(perf) - log(xppl) is exact for single-chunk files and the two variance shares sum to 1",
          (dec.check_log_identity_max_abs_err < 1e-9).all() and np.allclose(dec.share_from_numerator_perf_logppl + dec.share_from_minus_denominator_xppl, 1.0))

    # ------------------------------------------------------------------ strict-code dataset
    nc = OUT / "file_level_nocomments.csv"
    if nc.exists():
        n = pd.read_csv(nc, low_memory=False)
        j = n.set_index(["year", "repo", "path"]).join(f.set_index(["year", "repo", "path"])[["sloc", "language", "content_hash"]], rsuffix="_orig")
        check("strict code", "every strict-code file is a Python file from the 30-300 SLOC analysis set", (j.language == "python").all() and j.sloc_orig.between(30, 300).all(), f"{len(n)} files")
        check("strict code", "stripping never adds lines (sloc after <= sloc before)", (j.sloc <= j.sloc_orig).all())
        check("strict code", "same blob scored (content_hash matches the first run)", (j.content_hash == j.content_hash_orig).all())
        nf = len(pd.read_sql("SELECT * FROM failures", sqlite3.connect(ROOT / "data" / "detect" / "detect_nocomments.sqlite")))
        check("strict code", "all analysis-set files scored or recorded as failed", len(n) + nf == len(band), f"{len(n)} scored + {nf} failed = {len(band)}")
        cc = pd.read_csv(OUT / "comments_vs_no_comments.csv")
        mm = band.merge(n, on=["year", "repo", "path"], suffixes=("_w", "_s"))
        row = cc[(cc.year == 2026) & (cc.detector == "DroidDetect p(AI)")].iloc[0]
        g = mm[mm.year == 2026]
        check("strict code", "comments-vs-no-comments change for 2026 (Droid) equals a direct paired mean", close(row.mean_change, float((g.droid_p_ai_s - g.droid_p_ai_w).mean())))

    # ------------------------------------------------------------------ README numbers against data
    readme = OUT / "README.md"
    if readme.exists():
        lines_ = readme.read_text().splitlines()
        claims = claim_list(f, py, band, rl)
        miss = [(label, exp) for label, exp in claims if not any(label.lower() in l.lower() and exp in l for l in lines_)]
        check("README", f"{len(claims)} labelled number rows in README.md equal the values recomputed from the data (as formatted in the text)", not miss,
              f"not found: {miss[:4]}")
    # ------------------------------------------------------------------ report
    lines = ["# Verification of the feedback-work calculations", "",
             "Generated by `scripts/28_verify_feedback.py`. Each row recomputes a number by a different route from the one that produced it "
             "(raw `git`, the raw SQLite chunk rows, the `statistics` module, numpy, a brute-force count, a direct filter).", "",
             f"**{sum(r[2] for r in results)} of {len(results)} checks pass.**", "",
             "| Area | Check | Result | Detail |", "|---|---|---|---|"]
    for area, name, ok, detail in results:
        lines.append(f"| {area} | {name} | {'pass' if ok else '**FAIL**'} | {detail.replace('|', '/')[:160]} |")
    (OUT / "VERIFICATION.md").write_text("\n".join(lines) + "\n")
    print(f"\n{sum(r[2] for r in results)} / {len(results)} pass")


def seq(vals, fmt):
    return " / ".join(fmt(v) for v in vals)


def claim_list(f, py, band, rl):
    """(row label, text of the numbers as written in README.md), recomputed from the data here."""
    Y = range(2022, 2027)
    c = []
    two = lambda v: f"{v:.2f}"  # noqa: E731
    three = lambda v: f"{v:.3f}"  # noqa: E731
    pct0 = lambda v: f"{v * 100:.0f}%"  # noqa: E731
    pct1 = lambda v: f"{v * 100:.1f}%"  # noqa: E731
    cnt = lambda v: f"{int(v):,}"  # noqa: E731
    lp = pd.read_csv(OUT / "line_plot_python_30_300.csv")
    ln = pd.read_csv(OUT / "line_plot_python_30_300_nocomments.csv")
    for tag, d in (("code + comments", lp), ("strict code", ln)):
        for det, fmt in (("DroidDetect p(AI)", two), ("Binoculars (1 - score)", three)):
            x = d[d.detector == det].set_index("year")["mean"]
            c.append((f"{det.split(' ')[0]} mean, {tag}", seq([x[y] for y in Y], fmt)))
    c.append(("Python files scored", seq([(py.year == y).sum() for y in Y], cnt)))
    c.append(("Files in the analysis set", seq([(band.year == y).sum() for y in Y], cnt)))
    c.append(("Repos with Python files", seq([py[py.year == y].repo.nunique() for y in Y], cnt)))
    c.append(("Median SLOC per file", seq([py[py.year == y].sloc.median() for y in Y], lambda v: f"{v:.0f}")))
    c.append(("Mean SLOC per file", seq([py[py.year == y].sloc.mean() for y in Y], lambda v: f"{v:.0f}")))
    c.append(("Test-file share", seq([(py[py.year == y].is_test == 1).mean() for y in Y], pct0)))
    c.append(("Droid flagged at 0.5", seq([(band[band.year == y].droid_p_ai >= .5).mean() for y in Y], pct0)))
    lr = pd.read_csv(OUT / "link_repo_correlation.csv").set_index("scope")
    lf = pd.read_csv(OUT / "link_file_correlation.csv").set_index("scope")
    c.append(("Spearman, per file", two(lf.loc["band", "spearman_droid_vs_bino_inverted"])))
    c.append(("Spearman, per repo", two(lr.loc["band", "spearman_droid_vs_bino_inverted"])))
    pcal = pd.read_csv(OUT / "calibration_2022_anchored_python_scopes.csv")
    z = pcal[(pcal.scope == "band") & (pcal.alpha_2022_allowed == 0.05)].set_index("year")
    c.append(("Droid flagged, 2022-anchored (5%)", seq([z.loc[y, "droid_flag_share"] for y in Y], pct1)))
    c.append(("Binoculars flagged, 2022-anchored (5%)", seq([z.loc[y, "bino_flag_share"] for y in Y], pct1)))
    g = rl.groupby("year")
    c.append(("Lines added per commit", seq([g.lines_added_per_commit_mean.mean()[y] for y in Y], lambda v: f"{v:.0f}")))
    c.append(("Share of file-touches on existing files", seq([g.share_touches_on_existing_files.mean()[y] for y in Y], two)))
    c.append(("Deleted / added lines", seq([g.deleted_over_added.mean()[y] for y in Y], two)))
    c.append(("Commits changing .py files", seq([g.commits.mean()[y] for y in Y], lambda v: f"{v:.0f}")))
    hh = pd.read_csv(OUT / "history_file_level.csv").groupby(["year", "repo"]).repo_history_days.first().groupby("year").median()
    c.append(("Project length in days", seq([hh[y] for y in Y], lambda v: f"{v:.0f}")))
    dec = pd.read_csv(OUT / "drivers_binoculars_decomposition.csv").iloc[0]
    c.append(("Variance share, numerator", f"{dec.share_from_numerator_perf_logppl:.2f}"))
    c.append(("Spearman of perf_logppl and xppl", f"{dec.spearman_perf_vs_xppl:.2f}"))
    fe = pd.read_csv(OUT / "detector_features_2022_vs_later.csv")
    fe = fe[fe.scope == "band"].set_index("feature")
    for feat_ in ("droid_p_ai", "bino_score", "perf_logppl", "obs_logppl", "xppl"):
        c.append((f"AUC {feat_}", two(fe.loc[feat_, "auc_later_more_ai_than_2022"])))
    lm = pd.read_csv(OUT / "drivers_linear_models.csv").groupby("score").model_r2.first()
    c.append(("Variance explained by text features", seq([lm["droid_p_ai"], lm["droid_logit_ai"], lm["bino_score"]], pct0)))
    return c


if __name__ == "__main__":
    main()
