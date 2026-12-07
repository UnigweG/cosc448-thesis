# AI detection in COSC 499 repositories: what was built, what it showed (D2, v2)

**Bottom line.** We built our own detector, **BinoDroid**, compared it with nine other scorers on the same splits, and applied the
validation gate unchanged. BinoDroid is the best scorer on every check (benchmark test AUROC 0.90, 95% CI 0.87 to 0.93; 70% of model-written
functions detected at 5% false positives; AUROC 0.82 to 0.83 on real public AI code) and it meets gate criteria 1 and 2, but it **fails
criterion 3** (AI-traced student code does not rank above other student code: AUROC 0.38, CI 0.15 to 0.48, from 27 functions in 4
repositories). **The gate failed, so every estimate is labelled "unvalidated (gate failed)" and we make no validated claim about how much
of any cohort's code is AI-generated.** The only validated AI evidence is the trace count: 53 traced commits in 12 repositories, all
in 2025; repositories with any AI signal 0 / 2 / 13 of 22 / 26 / 20 (a lower bound).

A bias check adds a warning: BinoDroid flags 2.3% of new public human functions but 11.3 / 25.0 / 8.1% of student functions (2023 / 2024 / 2025) and
23.0% of public AI-trace functions. The 2024 rate is as high as the public AI rate although 2024 has no traced commit. Starter-template functions and
function length do not explain it. We could not tell a bias towards course code from unmeasured AI use.

## What was built
- `scripts/ai_detect/binodroid.py`, `scripts/10c_binodroid.py` (fit, score), tests in `tests/test_binodroid.py` (129 tests pass in total), design frozen in
  `docs/ai_detection.md` section 5 and committed before any v2 score existed (commit 514afc1).
- BinoDroid = regularised logistic regression over Binoculars-derived inputs (observer and performer log-perplexity, cross-perplexity, two ratios, entropy,
  per-token log-prob spread, rank-1 share; Qwen2.5-Coder 1.5B pair) and DroidDetect-derived inputs (logit, PCA of its pooled embedding). **Not a new algorithm**:
  it re-parameterises the existing ensemble. Hyperparameters by 5-fold repository-grouped CV inside train (32 PCA components, C = 10, both at the edge of the
  frozen grid). Style features stay out (CV AUROC 0.889 without, 0.885 with; the 0.03 margin was not met).
- Benchmark v2: 727 human/model pairs of **whole functions** (Python `ast`, JS/TS tree-sitter) from 47 public pre-2022 repositories (every line authored before
  21 Jun 2022), counterparts from two **local** models (Qwen2.5-Coder-7B, Llama-3.2-3B, 4-bit; the generator refuses non-local addresses), split by
  **repository** (436 / 146 / 145 pairs; 25 / 12 / 10 repositories; test has 48 Python pairs from 4 repositories).
- Leak check: a shape-only classifier reached AUROC 0.72 on whole functions (limit 0.55, set after the first failure), so pairs were shape-matched (caliper 0.3,
  chosen after 0.5 -> 0.62 and 0.4 -> 0.56): 727 of 1,032 pairs kept, final shape-only AUROC 0.53.
- Public sets: 591 trace-labelled public AI functions (27 repositories, found by commit search, org:COSC-499-* excluded), 516 out-of-sample pre-2022 human functions
  (18 new repositories), AIDev (540 agent units), a disjoint control (747 functions, 45 repositories).

## Results (`results/ai_validation_gate.csv`, `ai_detector_accuracy.csv`, `ai_supplementary.csv`)
| Detector | Benchmark AUROC [95% CI] | Detected at 5% FP | AI-traced AUROC [CI] | Gate |
|---|---|---|---|---|
| Log-likelihood / log-rank / entropy | 0.66-0.71 | 0.07-0.12 | 0.50-0.56 | fail (1, 2, 3) |
| Fast-DetectGPT | 0.79 [0.75, 0.83] | 0.45 | 0.42 [0.34, 0.67] | fail (1, 2, 3) |
| Binoculars | 0.79 [0.75, 0.83] | 0.47 | 0.39 [0.29, 0.61] | fail (1, 2, 3) |
| DroidDetect | 0.79 [0.74, 0.87] | 0.47 | 0.55 [0.12, 0.76] | fail (1, 2, 3) |
| Stylometric | 0.66 [0.55, 0.74] | 0.12 | 0.44 [0.22, 0.67] | fail (1, 2, 3) |
| Average of Binoculars and DroidDetect | 0.85 [0.81, 0.89] | 0.58 | 0.42 [0.38, 0.51] | fail (3) |
| Stack of the seven existing detectors | 0.83 [0.80, 0.88] | 0.57 | 0.32 [0.09, 0.52] | fail (3) |
| **BinoDroid** | **0.90 [0.87, 0.93]** | **0.70** | **0.38 [0.15, 0.48]** | **fail (3)** |

Supplementary (never replaces the gate): AIDev 0.83, public AI-trace functions 0.82 [0.77, 0.87]; false positives 2.0% (in-distribution), 2.3% (new repositories),
1.7% (control); per generator Qwen 0.93, Llama 0.87; Python whole functions 0.90 [0.83, 0.94].

## Estimates (exploratory, "unvalidated (gate failed)")
Corrected share of lines 16.2% [4.5, 27.6], 51.0% [37.6, 64.3], 15.1% [4.5, 24.1] (2023, 2024, 2025); flagged 12.6 / 32.3 / 12.0%. They do not follow the traces
(Spearman with traced commits -0.29). **Do not present these as findings.**

## Process evidence next to the traces (`layer3_*.csv`)
Traced pull requests (19, 9 repositories) are much larger (median 1,644 vs 178 lines changed; larger in 9 of 9) with similar time to first review and merge. By year:
commits change 22 / 43 / 46 lines, Python docstrings 0 / 0 / 46 characters, Python function complexity 2 / 3 / 4 (uncorrected). "Consistent with", not proof.

## Not done
DetectCodeGPT, end-to-end UniXcoder fine-tune, by-year public repositories. Only Python, JavaScript and TypeScript functions are scored.
