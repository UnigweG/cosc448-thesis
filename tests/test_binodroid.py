"""BinoDroid and the benchmark v2 helpers. Everything runs offline on synthetic inputs."""
import numpy as np
import pandas as pd
import pytest

from ai_detect import benchmark as bm
from ai_detect import binodroid as bd


def synthetic(n=240, seed=0, signal=1.5, n_repos=12):
    """Rows with the BinoDroid input columns; AI rows (label 1) are shifted on a few of them."""
    rng = np.random.default_rng(seed)
    y = np.tile([0, 1], n // 2)
    df = pd.DataFrame({c: rng.normal(size=n) for c in bd.LM_COLS + bd.DROID_COLS})
    df["bd_ratio_perf"] -= signal * y          # lower Binoculars statistic for AI, like the real direction
    df["droid_logit"] += signal * y
    df["source"] = np.repeat(np.arange(n_repos), n // n_repos)[:n]
    emb = rng.normal(size=(n, 40))
    emb[:, 0] += signal * y
    return df, emb, y


def test_binodroid_learns_a_separable_signal_and_ranks_ai_higher():
    df, emb, y = synthetic()
    m = bd.BinoDroid(n_pca=8, C=1.0).fit(df, emb, y)
    p = m.predict_proba(df, emb)
    assert p.shape == (len(df),) and ((p > 0) & (p < 1)).all()
    assert bd._auroc(y, p) > 0.9


def test_missing_inputs_are_imputed_and_flagged_not_dropped():
    df, emb, y = synthetic()
    m = bd.BinoDroid(n_pca=0).fit(df, emb, y)
    df2 = df.copy()
    df2.loc[0, "bd_xent"] = np.nan               # a unit too short for the language models
    p = m.predict_proba(df2, emb)
    assert len(p) == len(df2) and np.isfinite(p).all()
    assert "missing_input" in m.weights().index


def test_grouped_cv_holds_out_whole_repositories(monkeypatch):
    df, emb, y = synthetic()
    seen = []
    real = bd.BinoDroid.fit

    def spy(self, d, e, yy, style=None):
        seen.append(set(d.source))
        return real(self, d, e, yy, style)
    monkeypatch.setattr(bd.BinoDroid, "fit", spy)
    mean, folds = bd.grouped_cv(df, emb, y, df.source, n_pca=0, C=1.0, n_folds=4)
    assert len(folds) == 4 and mean > 0.8
    # every training fold lacks at least three repositories (the held-out fold of 12 repos / 4 folds)
    assert all(len(s) <= 9 for s in seen)


def test_select_prefers_the_simpler_model_on_ties():
    df, emb, y = synthetic(signal=3.0)           # so easy that every cell scores ~1.0
    best, table = bd.select(df, emb, y, df.source, pca_grid=(0, 8), c_grid=(0.1, 1.0))
    assert len(table) == 4
    top = table.cv_auroc.max()
    tied = table[table.cv_auroc >= top - 1e-12]
    assert best["n_pca"] == tied.n_pca.min() and best["C"] == tied[tied.n_pca == tied.n_pca.min()].C.min()


def test_style_rule_needs_the_full_margin_and_no_loss_on_real_ai_code():
    assert bd.style_enters(0.80, 0.83, 0.70, 0.70)             # exactly the 0.03 margin, AIDev unchanged
    assert not bd.style_enters(0.80, 0.829, 0.70, 0.90)        # just under the margin
    assert not bd.style_enters(0.80, 0.90, 0.70, 0.69)         # big gain, but worse on real AI code
    assert bd.STYLE_MARGIN == 0.03


def test_pickle_roundtrip(tmp_path):
    df, emb, y = synthetic()
    m = bd.BinoDroid(n_pca=8, C=0.1).fit(df, emb, y)
    m.save(tmp_path / "m.pkl")
    again = bd.BinoDroid.load(tmp_path / "m.pkl")
    assert np.allclose(m.predict_proba(df, emb), again.predict_proba(df, emb))
    assert again.params() == {"n_pca": 8, "C": 0.1, "use_style": False}


def test_style_matrix_has_the_documented_columns_and_no_gameable_ones():
    from ai_detect.features import GAMEABLE
    s = bd.style_matrix(["def f(x):\n    # add one\n    return x + 1\n", "x = 1\n"])
    assert list(s.columns) == bd.STYLE_COLS and len(s) == 2
    assert not set(bd.STYLE_COLS) & GAMEABLE


def test_binodroid_inputs_from_logits():
    torch = pytest.importorskip("torch")
    from ai_detect.zero_shot import binodroid_inputs, token_stats
    g = torch.Generator().manual_seed(0)
    lo, lp = torch.randn(20, 50, generator=g), torch.randn(20, 50, generator=g)
    tgt = torch.randint(0, 50, (20,), generator=g)
    ll, lr, ent = token_stats(lo, tgt)
    out = binodroid_inputs(lo, lp, tgt, ll, lr, ent)
    assert set(out) == set(bd.LM_COLS)
    assert out["bd_ratio_perf"] == pytest.approx(out["bd_perf_nll"] / out["bd_xent"])
    assert out["bd_ratio_obs"] == pytest.approx(out["bd_obs_nll"] / out["bd_xent"])
    assert 0.0 <= out["bd_rank1"] <= 1.0


# ---------------------------------------------------------------- benchmark v2 helpers
def test_split_repos_keeps_each_repository_whole_and_spreads_the_weight():
    weights = {f"r{i}": w for i, w in enumerate([100, 80, 60, 40, 30, 20, 10, 10, 5, 5, 3, 1])}
    which = bm.split_repos(weights, seed=1)
    assert set(which) == set(weights) and set(which.values()) == {"train", "val", "test"}
    total = sum(weights.values())
    load = {s: sum(w for r, w in weights.items() if which[r] == s) / total for s in ("train", "val", "test")}
    assert load["train"] > load["val"] and load["train"] > load["test"]
    assert all(v > 0.1 for v in load.values())
    assert bm.split_repos(weights, seed=1) == which            # deterministic


def test_match_window_cuts_ai_code_to_the_human_length_only():
    human = "\n".join(f"line {i}" for i in range(40))
    long_ai = "\n".join(f"ai {i}" for i in range(55))
    assert len(bm.match_window(long_ai, human).splitlines()) == 40
    short_ai = "a\nb\nc"
    assert bm.match_window(short_ai, human) == short_ai


def test_leak_check_flags_a_shape_only_difference_and_passes_when_shapes_match():
    rows = []
    for i in range(120):
        for label, text in ((0, "if (x) {\n  y();\n"), (1, "if (x) {\n  y();\n}")):
            rows.append({"text": text + ("\n// c" if i % 3 == 0 else ""), "label": label,
                         "split": "train" if i < 80 else "test"})
    bad = bm.leak_check(rows, limit=0.55)                       # AI closes its braces, human windows do not
    assert not bad["ok"] and bad["test_auroc"] > 0.9
    same = [{**r, "text": "if (x) {\n  y();\n}" + ("\n// c" if k % 3 == 0 else "")} for k, r in enumerate(rows)]
    ok = bm.leak_check(same, limit=0.55)
    assert ok["ok"]


def test_local_provider_refuses_anything_but_loopback():
    with pytest.raises(ValueError):
        bm.generate("hi", "local", "some-model@https://api.example.com/v1")
    with pytest.raises(ValueError):
        bm.generate("hi", "local", "some-model")


def test_generation_cache_treats_v1_openai_names_as_local(tmp_path):
    p = tmp_path / "g.jsonl"
    p.write_text('{"unit_id": "u1", "mode": "refine", "generator": "openai:mlx-community/x", "code": "c"}\n')
    cache = bm.GenerationCache(p)
    assert cache.get("u1", "refine", "local:mlx-community/x") == "c"
    assert cache.find("u1") == ("refine", "local:mlx-community/x")
    assert cache.unit_ids() == {"u1"}


# ---------------------------------------------------------------- whole JS/TS functions
JS = '''import x from "y";

export const App = (props) => {
  const a = props.a;
  const b = a + 1;
  const c = b * 2;
  return <div>{c}</div>;
};

class Box {
  size(x) {
    const y = x * 2;
    const z = y + 1;
    const w = z - 3;
    return w + y;
  }
  tiny() { return 1; }
}

function plain(a, b) {
  const t = a + b;
  if (t > 10) {
    return t;
  }
  return t - 1;
}

const o = { run: function (n) {
  const out = [];
  for (let i = 0; i < n; i++) {
    out.push(i);
  }
  return out;
} };
'''


def test_js_units_return_whole_outermost_functions_and_the_uncovered_lines():
    from ai_detect.units import js_units
    units, rest = js_units("a.jsx", "javascript", JS)
    texts = [t for _, _, _, t in units]
    assert len(units) == 4 and all(k == "function" for k, _, _, _ in units)
    assert texts[0].startswith("export const App") and texts[0].rstrip().endswith("};")
    assert any(t.lstrip().startswith("size(x)") for t in texts)      # the method, not the 1-line `tiny`
    assert not any("tiny" in t for t in texts)                        # below the 5-line minimum
    assert any(t.startswith("function plain") for t in texts) and any("run: function" in t for t in texts)
    assert 1 in rest and 3 not in rest                                # the import is uncovered, the body is not


def test_typescript_and_tsx_parse_and_file_units_use_functions_for_js_ts():
    from ai_detect.units import file_units
    ts = "export function f(a: number): number {\n  const b = a + 1;\n  const c = b * 2;\n  const d = c - 1;\n  return d;\n}\n"
    us = file_units("src/a.ts", "typescript", ts)
    assert [u.kind for u in us] == ["function"] and us[0].start == 1 and us[0].end == 6
    tsx = "const C = ({ a }: { a: number }) => {\n  const b = a + 1;\n  const c = b * 2;\n  const d = c - 1;\n  return <p>{d}</p>;\n};\n"
    assert [u.kind for u in file_units("src/C.tsx", "typescript", tsx)] == ["function"]


# ---------------------------------------------------------------- repository-level intervals, unit choice, derived column
def test_repo_bootstrap_interval_is_wider_than_the_unit_bootstrap_when_repositories_differ():
    from ai_detect import prevalence as pv
    rng = np.random.default_rng(0)
    repos = np.repeat(np.arange(20), 100)
    rate = np.where(np.arange(20) % 2 == 0, 0.02, 0.4)            # two kinds of repository
    flags = rng.random(len(repos)) < rate[repos]
    w = np.ones(len(repos))
    by_unit = pv.estimate(flags, w, 0.8, 0.02, n_pos=500, n_neg=500, n_boot=400)
    by_repo = pv.estimate_repos(flags, w, repos, 0.8, 0.02, n_pos=500, n_neg=500, n_boot=400)
    assert by_repo["repos"] == 20 and by_repo["flagged_share"] == pytest.approx(by_unit["flagged_share"])
    assert (by_repo["hi"] - by_repo["lo"]) > (by_unit["hi"] - by_unit["lo"])


def test_choose_units_takes_only_functions_caps_per_language_and_reuses_cached_ones(scripts, tmp_path):
    from ai_detect.units import Unit
    ai = scripts("10_ai_detect.py")

    def u(i, lang, kind="function"):
        return Unit(f"id{i}", "a.py", lang, kind, 1, 9, 9, False, "x")
    by_repo = {"r": [u(i, "python") for i in range(10)] + [u(100 + i, "javascript") for i in range(10)]
                    + [u(200, "python", "window"), u(201, "csharp")]}
    p = tmp_path / "g.jsonl"
    p.write_text('{"unit_id": "id7", "mode": "refine", "generator": "local:m", "code": "c"}\n')
    chosen = ai.choose_units(by_repo, bm.GenerationCache(p), {"python": 3, "javascript": 2})
    ids = [x.unit_id for _, x in chosen]
    assert len(ids) == 5 and "id7" in ids                         # the cached unit is taken first
    assert "id200" not in ids and "id201" not in ids              # no windows, no other languages


def test_simple_average_uses_training_statistics_only(scripts):
    ai = scripts("10_ai_detect.py")
    ref = pd.DataFrame({"binoculars": [0.0, 2.0], "droid": [10.0, 20.0]})
    df = pd.DataFrame({"binoculars": [1.0, 3.0], "droid": [15.0, 25.0]})
    out = ai.add_derived(df, ref)
    zb = (df.binoculars - 1.0) / ref.binoculars.std()
    zd = (df.droid - 15.0) / ref.droid.std()
    assert np.allclose(out.avg_bino_droid, (zb + zd) / 2)
    assert "avg_bino_droid" not in df


# ---------------------------------------------------------------- pre-AI comparison, layer 3, public repositories
def test_preai_derive_uses_the_same_per_kloc_definitions_as_the_cohort_script(scripts):
    c14 = scripts("14b_preai_compare.py")
    df = pd.DataFrame({"sq_ncloc": [2000], "sq_lines": [3000], "sq_complexity": [300], "sq_bugs": [4], "sq_vulnerabilities": [2],
                       "sq_code_smells": [40], "sq_violations": [46], "sq_software_quality_reliability_issues": [10],
                       "sq_comment_lines_density": [5.0], "sq_duplicated_lines_density": [1.0], "sq_issues_sev_blocker": [1],
                       "sq_issues_sev_critical": [3], "dead_total": [6]})
    out = c14.derive(df).iloc[0]
    assert out.bugs_per_kloc == pytest.approx(2.0) and out.cx_per_kloc == pytest.approx(150.0)
    assert out.severe_share == pytest.approx(100 * 4 / 46) and out.dead_per_kloc == pytest.approx(3.0)
    assert c14.language_shares("js=60;css=30;py=10") == pytest.approx({"js": .6, "css": .3, "py": .1})


def test_layer3_compare_counts_traced_and_untraced_prs_and_repositories(scripts):
    l3 = scripts("15_layer3.py")
    rows = []
    for repo in ("a", "b", "c"):
        rows += [{"repo": repo, "traced": True, "size": 900, "files": 9, "commits": 9, "first_review_h": 1.0, "ttm_h": 5.0, "comments": 0}]
        rows += [{"repo": repo, "traced": False, "size": 100 + i, "files": 2, "commits": 3, "first_review_h": 1.0, "ttm_h": 4.0, "comments": 0}
                 for i in range(6)]
    out = l3.compare(pd.DataFrame(rows)).set_index("metric")
    assert out.loc["size", "n_traced"] == 3 and out.loc["size", "n_untraced"] == 18
    assert out.loc["size", "repos_with_both"] == 3 and out.loc["size", "repos_traced_higher"] == 3
    assert out.loc["ttm_h", "median_within_repo_diff"] == pytest.approx(1.0)


def test_public_ai_thinning_dedupes_across_repositories_caps_and_drops_thin_repositories(scripts):
    pub = scripts("16_public_ai.py")
    rows = [{"source": "r1", "text": f"def f{i}():\n    return {i}"} for i in range(50)]
    rows += [{"source": "r2", "text": "def f0():\n    return 0"}] + [{"source": "r2", "text": f"def g{i}():\n    return {i}"} for i in range(3)]
    rows += [{"source": "r3", "text": f"def h{i}():\n    return {i}"} for i in range(8)]
    out = pub.thin_rows(rows, cap=10, min_per_repo=5)
    by = pd.Series([r["source"] for r in out]).value_counts().to_dict()
    assert by == {"r1": 10, "r3": 8}                 # r1 capped; r2 lost its copy of r1's function and falls under the minimum
    assert len({r["text"] for r in out}) == len(out)


# ---------------------------------------------------------------- the whole validate / estimate path on synthetic files
def _toy_paths(ai10, tmp_path, monkeypatch):
    ai = tmp_path / "ai"
    (ai / "scores").mkdir(parents=True)
    (ai / "units").mkdir()
    (tmp_path / "results").mkdir()
    for name, val in (("AI", ai), ("SCORES", ai / "scores"), ("FEATURES", ai / "features"), ("UNITS", ai / "units"),
                      ("BENCH", ai / "benchmark.jsonl.gz"), ("RESULTS", tmp_path / "results")):
        monkeypatch.setattr(ai10, name, val)
    return ai


def _toy_rows(n, label, source_prefix, split, lang="python", seed=0, prefix="u"):
    return [{"unit_id": f"{prefix}{label}{i}", "path": "a.py", "language": lang, "kind": "function", "start": 1, "end": 9, "sloc": 9,
             "is_test": False, "text": f"def {prefix}{label}x{i}():\n    return {i}", "label": label, "source": f"{source_prefix}{i % 4}",
             "group": f"g{i}" if label == 0 else f"g{i}", "generator": "human" if label == 0 else "local:m",
             "mode": "human" if label == 0 else "refine", "split": split} for i in range(n)]


def _toy_scores(ai, set_name, rows, rng, shift):
    y = np.array([r["label"] for r in rows])
    ids = [r["unit_id"] for r in rows]
    for det in ("stylometric", "loglik", "logrank", "entropy", "fast_detectgpt", "binoculars", "droid", "binodroid"):
        pd.DataFrame({"unit_id": ids, det: rng.normal(size=len(y)) + shift * y}).to_csv(ai / "scores" / f"{det}__{set_name}.csv", index=False)


def test_validate_and_estimate_run_end_to_end_and_label_the_gate_outcome(scripts, tmp_path, monkeypatch):
    ai10 = scripts("10_ai_detect.py")
    ai = _toy_paths(ai10, tmp_path, monkeypatch)
    rng = np.random.default_rng(0)
    bench = []
    for split, n in (("train", 120), ("val", 80), ("test", 80)):
        bench += _toy_rows(n, 0, f"{split}r", split, prefix=f"{split}") + _toy_rows(n, 1, f"{split}r", split, prefix=f"{split}")
    for r in bench:
        r["unit_id"] = r["unit_id"] + r["split"]
    bm.write_jsonl(bench, ai / "benchmark.jsonl.gz")
    _toy_scores(ai, "benchmark", bench, rng, 1.5)
    wild = _toy_rows(40, 1, "w", "test", prefix="w")
    bm.write_jsonl(wild, ai / "wild.jsonl.gz")
    _toy_scores(ai, "wild", wild, rng, 0.8)
    ctrl = _toy_rows(60, 0, "c", "control", prefix="c")
    bm.write_jsonl(ctrl, ai / "control.jsonl.gz")
    _toy_scores(ai, "control", ctrl, rng, 0.0)
    pub = _toy_rows(35, 1, "p", "public", prefix="p")
    bm.write_jsonl(pub, ai / "public_ai.jsonl.gz")
    _toy_scores(ai, "public_ai", pub, rng, 1.0)
    # student repositories: one with traced units (label by traced_share), one without
    units, sample = [], []
    for repo, traced in (("sr1", True), ("sr2", False)):
        for i in range(60):
            uid = f"s{repo}{i}"
            units.append({"unit_id": uid, "path": "a.py", "language": "python", "kind": "function", "start": 1, "end": 9, "sloc": 9,
                          "is_test": False, "text": f"def s{i}():\n    return {i}"})
            sample.append({"unit_id": uid, "repo": repo, "in_random": True, "traced_share": 1.0 if traced and i < 15 else 0.0})
    bm.write_jsonl(units[:60], ai / "units" / "2025__sr1.jsonl.gz")
    bm.write_jsonl(units[60:], ai / "units" / "2025__sr2.jsonl.gz")
    pd.DataFrame(sample).to_csv(ai / "sample.csv", index=False)
    srows = [{**u, "label": int(s["traced_share"] > 0)} for u, s in zip(units, sample)]
    _toy_scores(ai, "repos", srows, rng, 0.5)
    pd.DataFrame({"cohort_year": [2025, 2025], "repo": ["sr1", "sr2"], "ai_any_signal": [True, False],
                  "ai_traced_commits": [5, 0]}).to_csv(tmp_path / "results" / "ai_signals.csv", index=False)

    class A:
        target_fpr, n_boot, fit_on_train, exploratory = 0.05, 40, False, True
    ai10.cmd_validate(A)
    res = tmp_path / "results"
    gate = pd.read_csv(res / "ai_validation_gate.csv").set_index("detector")
    assert {"binodroid", "ensemble", "avg_bino_droid", "binoculars"} <= set(gate.index)
    supp = pd.read_csv(res / "ai_supplementary.csv")
    assert {"SC1", "SC2", "SC3", "SC4", "SC5", "SC6"} <= set(supp.check)
    assert supp[(supp.check == "SC2") & supp.subset.str.contains("trace-labelled")].n_pos.iloc[0] == 35
    cand = __import__("json").loads((ai / "candidate.json").read_text())
    assert cand["detector"] == "binodroid" and cand["n_pos"] == 80 and 0 <= cand["fpr"] <= 1
    ai10.cmd_estimate(A)
    by_year = pd.read_csv(res / "ai_share_by_year.csv")
    assert (by_year.status.str.startswith(("validated", "unvalidated"))).all() and "repos" in by_year.columns
    if not cand["passed_gate"]:
        assert (by_year.status == "unvalidated (gate failed)").all()
        class B(A):
            exploratory = False
        with pytest.raises(SystemExit):
            ai10.cmd_estimate(B)                                    # without --exploratory a failed gate stops the estimate
