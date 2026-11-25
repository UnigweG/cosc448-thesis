"""Round 3, Part C check: does the added human code score as human ON ITS OWN?

The human code in the step-10 mixes is whole top-level def/class units cut out of human-pool files (file P(AI) <= 0.05).
Cut out of their files, the units might not score low any more. For every base file, the human part of the 75% appended
mix (everything after the AI base text) is scored alone with the same scorer. If it scores high, the flat mixing
curves are about the material, not about mixing.

Writes results/feedback3/partC/human_part_alone.csv and prints a summary. ~200 scores, not stored in partC.sqlite.

    .venv/bin/python scripts/54_dc_human_part_check.py
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("dc_prepare", Path(__file__).resolve().parent / "50_dc_prepare.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)


def main():
    db = P.open_store()
    t = pd.read_sql("SELECT t.base_id, t.level, t.text, s.droid_p_ai FROM texts t JOIN scores s "
                    "ON s.text_hash = t.text_hash WHERE t.kind='code_mix' AND t.placement='append' "
                    "AND t.level IN (0, 0.75)", db)
    base = t[t.level == 0].set_index("base_id")
    mix = t[t.level == 0.75].set_index("base_id")
    sc = P.DroidScorer()
    rows = []
    for b in mix.index:
        bt, mt = base.loc[b, "text"], mix.loc[b, "text"]
        prefix = bt.rstrip("\n")
        assert mt.startswith(prefix)
        human = mt[len(prefix):].strip("\n") + "\n"
        r, _ = sc.score(human)
        rows.append({"base_id": b, "base_p_ai": base.loc[b, "droid_p_ai"], "mix75_append_p_ai": mix.loc[b, "droid_p_ai"],
                     "human_part_sloc": P.sloc(human), "human_part_chunks": r["droid_chunks"],
                     "human_part_p_ai": r["droid_p_ai"]})
    d = pd.DataFrame(rows)
    d.to_csv(P.OUT / "human_part_alone.csv", index=False)
    h = d.human_part_p_ai
    print(f"human part alone (n={len(d)}): mean {h.mean():.3f}, median {h.median():.3f}, "
          f"<= 0.05: {(h <= 0.05).mean():.3f}, < 0.5: {(h < 0.5).mean():.3f}, >= {P.THRESHOLD:.3f}: {(h >= P.THRESHOLD).mean():.3f}")
    lo = d[h < 0.5]
    print(f"files whose human part scores < 0.5 alone: {len(lo)}; their 75% append mix: mean {lo.mix75_append_p_ai.mean():.3f}, "
          f"still >= threshold {(lo.mix75_append_p_ai >= P.THRESHOLD).mean():.3f}")


if __name__ == "__main__":
    main()
