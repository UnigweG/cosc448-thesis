# D2 demo script (5 minutes)

Setup: `cd ~/Desktop/cosc448-thesis`, large terminal font, `COSC448_D2_OUTPUT/COSC-448-D2-report.pdf` open, `figures/` in Finder. Nothing needs the network, SonarQube or a GPU
(except `18_independent_check.py`, which reads the SonarQube server and takes about a minute; skip it live and mention it). Each command below finishes in under 20 seconds.

## 1. Year-level headline results (1.5 min)
Show report **Table 4** (p. 8, median / mean / SD / skew per year), **Table 5** (p. 9, tests) and **Figure 2** (p. 10, effect size of every metric).
Say: eleven headline metrics (13 tests), Holm-corrected over the 13. What stands out: size (ncloc 10,952 / 13,064 / 40,011), bugs per KLOC (rate ratio 0.20), vulnerabilities,
dead code, severe share (26.9 only), complexity, PRs per week, multi-author PRs. The change is a break in 2025, not a trend, and 2025 is also the Python year, so year and language
are confounded (Table 9 repeats the comparison inside Python). Definitions were audited against the code and the server (`METRIC_DEFINITIONS_AUDIT.md`): per-KLOC rates divide by lines in every
language including markup; dead-code rules cover languages unequally (Python has no unused-import rule; the fall survives without imports).
```
.venv/bin/python scripts/12_check_report_numbers.py
```
Expected: `COSC-448-D2-report.docx: all headline numbers match results/*.csv`

## 2. Pre-2022 comparison (0.5 min)
Report **Table 10 / Figure 7** (p. 21-22): 47 public pre-2022 repositories scanned with the same SonarQube. They look like 2023 and 2024, not 2025 (severe share and complexity per line differ, Holm 0.002 and 0.004); they are tiny (median 2,319 lines).

## 3. The AI tool on single repositories (1 min)
```
.venv/bin/python scripts/10b_ai_demo.py R25-07
.venv/bin/python scripts/10b_ai_demo.py R24-05
```
R25-07 has 8 AI-traced commits yet BinoDroid flags 0.4% of its lines; R24-05 has no trace yet 51.8% is flagged. Both print `UNVALIDATED (the validation gate failed)`. Say: that is the bias check in
two lines: the detector does not follow the traces on our repositories.

## 4. Validation, gate and bias (1.5 min)
```
column -s, -t < results/ai_validation_gate.csv | cut -c1-150
```
Point at BinoDroid: AUROC 0.899, lower bound 0.873 (criterion 1 passes), TPR at 5% FP 0.697 (criterion 2 passes), traced AUROC 0.377, lower bound 0.150 (criterion 3 fails). `passed` is False for every row.
Show report **Figure 8** (p. 29), **Table 16** (p. 31) and **Figure 9** (p. 33). Say: benchmark 0.90, real public AI code 0.82-0.83, false positives 1.7-2.3% on public human code; but on our repositories
student code is flagged 8-25% of the time (public human code 2.3%) and the AI-traced student functions are not ranked higher (27 functions, 4 repositories: underpowered, and the "rest" of those repositories is not known to be human).
The gate failed, the estimates are unvalidated, and the traces are the only validated AI evidence: 53 traced commits, 0 / 2 / 13 of 22 / 26 / 20 repositories, all in 2025 (a lower bound).
```
.venv/bin/python - <<'PY'
import pandas as pd
b = pd.read_csv("results/ai_bias_check.csv")
print(b[(b.language == "all")][["group", "units", "repositories", "flagged_share"]].round(3).to_string(index=False))
PY
```

## 5. If asked
- Is BinoDroid new? No: a stacked detector from Binoculars- and DroidDetect-derived inputs with our own extraction, selection and benchmark (`docs/ai_detection.md` section 5, Appendix D).
- Did you tune on the test split? No: design frozen and committed first (514afc1), grouped CV inside train, test evaluated once (`logs/validate_v2.log`).
- What failed / was not done: `REPORT_EXPLAINED.md` section 12.
