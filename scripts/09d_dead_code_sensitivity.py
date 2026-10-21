"""Is the fall in dead-code issues per KLOC an artefact of which rules exist per language?

The SonarQube rule for unused imports is active for JavaScript and TypeScript but for no Python profile (python:S1128 exists on
the server and is in no profile), and there is no TypeScript rule for unused local variables. 2025 is mostly Python, so part of
a fall in `dead_per_kloc` could be missing detection. This script repeats the year test without the unused-import concept and
reports each concept on its own (per KLOC, median over the 57 fully analysed repositories, Kruskal-Wallis uncorrected).

    results/dead_code_sensitivity.csv
"""
import importlib

import numpy as np
import pandas as pd
from scipy import stats

from common import RESULTS

c09 = importlib.import_module("09_cohort_comparison")
YEARS = (2023, 2024, 2025)
CONCEPTS = ["dead_unused_local_variables", "dead_unused_assignments_dead_stores", "dead_unused_imports",
            "dead_unreachable_code", "dead_unused_private_members"]


def main():
    s = c09.load_code()
    s = s[~s.partial].copy()
    s["dead_without_imports"] = s.dead_total - s.dead_unused_imports
    rows = []
    for col, label in [("dead_total", "all concepts"), ("dead_without_imports", "without unused imports")] + \
            [(c, c.replace("dead_", "").replace("_", " ")) for c in CONCEPTS]:
        v = s[col] / s.kloc
        g = [v[s.cohort_year == y].dropna() for y in YEARS]
        rows.append({"concept": label, **{f"median_per_kloc_{y}": x.median() for y, x in zip(YEARS, g)},
                     **{f"total_{y}": float(s.loc[s.cohort_year == y, col].sum()) for y in YEARS},
                     "kruskal_p_uncorrected": stats.kruskal(*g).pvalue if all(len(x) > 1 for x in g) else np.nan})
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS / "dead_code_sensitivity.csv", index=False, float_format="%.4g")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
