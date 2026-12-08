"""Counts of the AI data sets (benchmark splits, public sets, student sample) for the report and the explainer."""
import pandas as pd

from ai_detect import benchmark as bm
from common import ROOT


def ai_counts():
    ai = ROOT / "data" / "ai"
    b = pd.DataFrame(bm.read_jsonl(ai / "benchmark.jsonl.gz"))
    h = b[b.label == 0]
    out = {"pairs": len(h), "train": int((h.split == "train").sum()), "val": int((h.split == "val").sum()),
           "test": int((h.split == "test").sum()), "bench_repos": h.source.nunique(),
           "repos_train": h[h.split == "train"].source.nunique(), "repos_val": h[h.split == "val"].source.nunique(),
           "repos_test": h[h.split == "test"].source.nunique(),
           "test_py": int(((h.split == "test") & (h.language == "python")).sum()),
           "test_py_repos": h[(h.split == "test") & (h.language == "python")].source.nunique(),
           "test_js": int(((h.split == "test") & (h.language == "javascript")).sum()),
           "test_ts": int(((h.split == "test") & (h.language == "typescript")).sum()),
           "gens": b[b.label == 1].generator.nunique(), "wild": len(bm.read_jsonl(ai / "wild.jsonl.gz")),
           "control": len(bm.read_jsonl(ai / "control.jsonl.gz")),
           "public_ai": len(bm.read_jsonl(ai / "public_ai.jsonl.gz")), "oos": len(bm.read_jsonl(ai / "oos_human.jsonl.gz"))}
    out["public_ai_repos"] = len({r["source"] for r in bm.read_jsonl(ai / "public_ai.jsonl.gz")})
    out["oos_repos"] = len({r["source"] for r in bm.read_jsonl(ai / "oos_human.jsonl.gz")})
    s = pd.read_csv(ai / "sample.csv")
    out.update(sample=len(s), sample_repos=s.repo.nunique())
    tr = pd.read_csv(ai / "traced_units.csv")
    tr = tr[tr.traced_share >= 0.5]
    out.update(traced_units=len(tr), traced_repos=tr.repo.nunique(), traced_in_sample=int((s.traced_share >= 0.5).sum()),
               traced_random=int(((s.traced_share >= 0.5) & s.in_random).sum()),
               traced_sample_repos=s[s.traced_share >= 0.5].repo.nunique())
    cr = pd.DataFrame(bm.read_jsonl(ai / "control.jsonl.gz"))
    out.update(control_repos=cr.source.nunique())
    return out
