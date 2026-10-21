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
