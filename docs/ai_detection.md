# Measuring AI-generated code

D1 counted *traces* (co-author trailers, agent accounts, AI branches, agent config files,
AI reviewers). Traces are a lower bound: autocomplete, chat and pasted code leave none.
This document describes how `scripts/10_ai_detect.py` estimates the share of each
repository's **code** that is AI-generated, and why each piece is there.

## 1. What exists, and how accurate it is

| Detector | Kind | Published accuracy on code | Independent check | Open? | Our decision |
|---|---|---|---|---|---|
| GPTZero, Sapling, GLTR, GPT-2 Output Detector, DetectGPT | text detectors | 48–51% accuracy, F1 36–45 (Suh et al. 2025) | GPTZero 57 weighted F1 on DroidCollection; 0.10 recall on adversarial code (Orel et al. 2025) | GPTZero/Sapling closed | **Do not use** (chance level on code) |
| Commercial code detectors (e.g. Copyleaks) | closed classifiers | vendor-reported only | none found for code | no; code leaves UBC | **Do not use** (no baseline, privacy) |
| GPTSniffer (Nguyen et al. 2024) | CodeBERT fine-tuned on ChatGPT Java | high within its own data | 57% accuracy across datasets (Suh et al.); 41–52 F1 zero-shot, 91.6 after retraining on DroidCollection (Orel et al.) | yes | **Adopt the recipe, retrain on our data** (`FineTunedClassifier`) |
| DetectCodeGPT (Shi et al. 2024) | zero-shot, whitespace-perturbed log-rank | mean AUROC 0.83 over 24 Python settings (log-rank 0.77, DetectGPT 0.64) | used on real repositories by Ji et al. (2026), without accuracy figures | method | **Adopt** (ensemble member) |
| Fast-DetectGPT (Bao et al. 2024) | zero-shot, probability curvature | text only in the paper | strongest zero-shot baseline on DroidCollection: 68–77 weighted F1; 0.48 adversarial recall | method | **Adopt** (ensemble member) |
| Binoculars (Hans et al. 2024) | zero-shot, perplexity / cross-perplexity | >90% TPR at 0.01% FPR on text; no code evaluation | best comment detector (F1 0.83) in Ji et al. (2026) | method | **Adopt, must be validated** |
| Stylometry (Idialu et al. 2024) | features + classifier | F1 0.91 (0.89 without gameable features), GPT-4 Python | static metrics + boosting 76% accuracy (Suh et al.) | method | **Adopt** (interpretable member) |
| DroidDetect (Orel et al. 2025) | ModernBERT trained on 1M+ samples, 43 generators, 7 languages | weighted F1 0.95–0.97 (binary) across domains; 0.92 recall on adversarial code | not yet replicated by others | weights, Apache-2.0 | **Adopt** (main pre-trained member) |

Two lessons decide the design:

1. **No detector is accurate on data unlike its training data.** Suh et al. found every
   detector fell to about 50% accuracy across datasets. So accuracy has to be measured on
   student-style project code, and the published numbers above are only a reason to *try* a detector.
2. **Detectors fail in different ways** (zero-shot methods break on high-temperature or
   paraphrased code; trained classifiers break on unseen generators). Combining them
   and calibrating the combination on in-domain data is more reliable than any one.

## 2. The pipeline

```
units ─► benchmark ─► score ─► validate ─► estimate
           ▲            │          │            │
  pre-Copilot public    │   accuracy, agreement  corrected AI share
  repos + LLM rewrites  │   ensemble threshold   per repo / year
                  traced units (provenance) = real positives for checking
```

| Stage | Module | What it does |
|---|---|---|
| units | `ai_detect/units.py` | Whole functions: Python by `ast`, JavaScript and TypeScript by tree-sitter (declarations, methods, named arrow and function expressions; outermost only). Code outside functions is cut into 40-line windows but only functions are scored. Read with `git show` at the snapshot commit; same exclusions as SonarQube plus generated/lock files |
| benchmark | `ai_detect/benchmark.py` | **Human**: units whose every line was authored before 2022-06-21 (Copilot GA), from the 47 public pre-2022 student-style repositories listed in `config/ai_human_repos.txt` (not COSC 499 code). **AI**: for each human unit, an LLM writes a counterpart by *reimplementing* it from its signature and docstring, *completing* it from its first quarter, or *refining* it. Two local generators (Qwen2.5-Coder-7B and Llama-3.2-3B, 4-bit, through `mlx_lm.server` on 127.0.0.1; the provider refuses any other address). Whole functions only; shape matching and a leak check (section 5); split 60/20/20 by **repository** |
| traced | `ai_detect/provenance.py` | Trace rules applied per commit, pushed to lines with `git blame`; units with ≥50% traced lines are real student-AI code |
| score | `zero_shot.py`, `supervised.py`, `stylometric.py` | log-likelihood, log-rank, entropy, Fast-DetectGPT, Binoculars (Qwen2.5-Coder-1.5B base/instruct pair; the same pass writes BinoDroid's `bd_*` inputs), DroidDetect (also its logit and pooled embedding), stylometric boosting. DetectCodeGPT and the UniXcoder fine-tune exist in code but were not run |
| BinoDroid | `binodroid.py`, `10c_binodroid.py` | our detector (section 5): fit on train with grouped CV, then score every set |
| validate | `ensemble.py`, `evaluate.py`, `10_ai_detect.py` | stack of the existing detectors (isotonic + logistic) for comparison; thresholds at 5% FPR on validation humans; AUROC, TPR@1%/5% FPR, F1 with repository-bootstrap CIs, by mode, language and generator; in-repo traced check; the gate; the supplementary checks SC1-SC6; agreement |
| estimate | `prevalence.py` | Share of SLOC flagged per repository, corrected with Rogan–Gladen using BinoDroid's TPR/FPR on the test split, with intervals that resample **repositories** and include uncertainty in TPR/FPR; year comparison with the same tests as `09_cohort_comparison.py`. Labelled validated only if the gate passed |

### Cross-referencing the detectors

`results/ai_detector_agreement.csv` reports, for every pair of detectors, Spearman's
rho between their scores, Cohen's kappa between their decisions at 5% FPR, and how many
of one detector's misses the other catches. Low agreement with high individual accuracy
means the detectors are complementary (good for the ensemble); high agreement means one
can be dropped. `results/ai_ensemble_weights.csv` shows how much the stacker relies on
each.

### Decision rule for using a detector

A detector is used for the year comparison only if, on the benchmark **test** split,
its AUROC 95% CI lies above 0.75 and its TPR at 5% FPR is at least 0.5, **and** on the
in-repo traced units it ranks traced units above the rest of their repositories
(AUROC CI above 0.6). Otherwise it is reported but left out of the ensemble.

## 3. Pitfalls this design guards against

- **Learning the year instead of the author.** Never label code by cohort (e.g. "2023 =
  human, 2025 = AI"). A smoke test with that labelling gave AUROC 0.97 from style
  differences between two teams alone. Labels come only from authorship dates and
  generation.
- **Near-duplicates across splits.** Splits and bootstrap CIs are by group.
- **Prevalence bias.** A 5% false-positive rate on a codebase that is 0% AI still flags
  5% of it; the Rogan–Gladen correction removes this.
- **Tests and generated code.** Test files are excluded from the estimate by default
  (`--include-tests` to keep them); Ji et al. found most flagged code sits in tests.
- **Privacy.** Student code never leaves the machine. The benchmark's human code is public and its AI
  counterparts are written by local models only (the `local:` provider refuses any non-loopback address);
  scoring runs locally; the only network use is reading public GitHub data.

## 4. Running it

```bash
.venv/bin/pip install -r requirements-ai.txt          # Apple silicon or a GPU machine for the neural detectors
.venv/bin/python scripts/10_ai_detect.py units
.venv/bin/python scripts/10_ai_detect.py traced
# the public pre-2022 repositories of config/ai_human_repos.txt are cloned under data/external/human/ (full history)
# two local generators, loopback only:
HF_HUB_OFFLINE=1 .venv/bin/mlx_lm.server --model mlx-community/Qwen2.5-Coder-7B-Instruct-4bit --host 127.0.0.1 --port 8080 &
HF_HUB_OFFLINE=1 .venv/bin/mlx_lm.server --model mlx-community/Llama-3.2-3B-Instruct-4bit --host 127.0.0.1 --port 8081 &
.venv/bin/python scripts/10_ai_detect.py benchmark \
    --generator "local:mlx-community/Qwen2.5-Coder-7B-Instruct-4bit@http://127.0.0.1:8080/v1" \
    --generator "local:mlx-community/Llama-3.2-3B-Instruct-4bit@http://127.0.0.1:8081/v1"
.venv/bin/python scripts/10_ai_detect.py wild        # AIDev agent code (needs data/external/aidev, see logs/aidev_download.log)
.venv/bin/python scripts/10_ai_detect.py sample      # student sample and the disjoint control
.venv/bin/python scripts/16_public_ai.py search && .venv/bin/python scripts/16_public_ai.py clone \
    && .venv/bin/python scripts/16_public_ai.py units && .venv/bin/python scripts/16_public_ai.py thin
.venv/bin/python scripts/16_public_ai.py oos-search && .venv/bin/python scripts/16_public_ai.py oos-clone \
    && .venv/bin/python scripts/16_public_ai.py oos-units
.venv/bin/python scripts/10_ai_detect.py score --detectors stylometric,droid,zeroshot --n-perturb 0
.venv/bin/python scripts/10c_binodroid.py fit
.venv/bin/python scripts/10c_binodroid.py score
.venv/bin/python scripts/10_ai_detect.py validate    # the test split is evaluated here, once
.venv/bin/python scripts/10_ai_detect.py estimate --exploratory   # drop --exploratory only if the gate passed
.venv/bin/python scripts/17_bias_check.py
```

Rerunning `score` skips files that exist; to redo a score file, move the old one away first (never overwrite with `--force`).
From a clean checkout, `.venv/bin/python -m pytest tests` runs the BinoDroid tests offline on synthetic inputs.

Cost guide: DetectCodeGPT needs 1 + `--n-perturb` forward passes per unit (default 21);
on one 24 GB GPU with the 1.5B models, 100k units take a few hours. Use
`--n-perturb 0` for a first pass.

## 5. BinoDroid: the frozen design (written before any v2 score exists)

Committed to git before `10_ai_detect.py score` was run on the v2 benchmark. Nothing below is changed after the test
split is scored; the test split is evaluated once (`validate`), and a failure is reported, not retried.

### What it is, honestly
BinoDroid is **not a new detection algorithm**. It is a regularised logistic regression that re-parameterises the
existing ensemble: instead of one number per detector, it reads more inputs from the two best-motivated sources
(Binoculars: Hans et al. 2024; DroidDetect: Orel et al. 2025) and learns how to weigh them on our benchmark. The new
parts are the input extraction (`ai_detect/zero_shot.py:binodroid_inputs`, `supervised.py:DroidDetect.features`), the
combiner and its grouped cross-validation (`ai_detect/binodroid.py`), and the evaluation. Name: Bino(culars) + Droid.

### Inputs (all computed locally)
| Source | Inputs |
|---|---|
| Binoculars (Qwen2.5-Coder-1.5B observer, 1.5B-Instruct performer; 512 tokens) | `bd_obs_nll`, `bd_perf_nll` (log-perplexity), `bd_xent` (cross-perplexity), `bd_ratio_perf` (the Binoculars statistic B), `bd_ratio_obs`, `bd_entropy`, `bd_ll_std` (std of per-token log-probability), `bd_rank1` (share of rank-1 tokens) |
| DroidDetect-Large-Binary (ModernBERT-large, 512 tokens, batch 1) | `droid_logit` (log-odds of P(AI)), the mean-pooled 1024-d encoder state reduced by PCA (fitted on the training rows only) |
| Style features (optional) | 15 generic, language-independent, formatter-proof features (`binodroid.STYLE_COLS`). **Excluded by default** |

Language-specific features (type-hint coverage, docstring ratio) never enter the pooled model. A unit too short for the
language models (under 8 tokens) gets the training median and a missing-input indicator.

### Model and selection (training rows only, whole repositories held out)
Standardised features, L2 logistic regression. Number of PCA components from {0, 8, 16, 32} and C from {0.01, 0.1, 1, 10}
are chosen by 5-fold GroupKFold over the **source repository** inside the training split; ties go to fewer components then
smaller C. Seed 0. No test or validation row is used in selection.

### Style-feature ablation rule (the 0.03 margin)
Two variants are selected the same way: "LM + Droid" and "LM + Droid + style". Style features enter only if
(a) the best grouped-CV AUROC of the style variant exceeds that of "LM + Droid" by **at least 0.03**, **and** (b) the
AUROC on AIDev agent code against validation humans (not a gate input) does not fall. Otherwise they are dropped and
reported as descriptives (Layer 3).

### Threshold and rates
The decision threshold is the 5%-FPR threshold on the validation-split human units. Its TPR and FPR, measured on the
test split, are the rates used for the Rogan-Gladen correction. Share intervals resample **repositories**, not units.

### Comparators, on the same splits and thresholds
Binoculars alone, DroidDetect alone, Fast-DetectGPT, mean log-likelihood, log-rank, entropy, the stylometric model
(trained on train), the simple average (mean of the z-scored Binoculars and DroidDetect scores, z from the training
rows), and "the ensemble of the existing detectors" (isotonic + logistic stack of the seven, fitted on validation).
AUROC, TPR at 1% and 5% FPR, F1, bootstrap CIs resampling repositories, by language, mode and generator, plus detector
agreement. Published baselines are cited next to our measured numbers, never mixed with them.
**Not run:** DetectCodeGPT (about 21 forward passes per unit) and an end-to-end UniXcoder fine-tune.

### The gate (unchanged from before any result was seen) and supplementary checks
A detector may be used for year estimates only if, on held-out data: (1) benchmark-test AUROC 95% CI lower bound > 0.75;
(2) TPR at 5% FPR >= 0.5; (3) traced units rank above the rest of their repositories, AUROC CI lower bound > 0.6.
Same thresholds for BinoDroid and every comparator. Estimates are labelled validated only if the gate passes.
The designer had seen v1 results, so criterion 3 and AIDev are not blind to the design. Criterion 3 rests on very few
traced units in a handful of repositories and is underpowered.

Supplementary checks, defined here before scoring, reported in a table headed "Supplementary (not gating)". They are
read, not thresholded, and none can turn a gate failure into a pass:
SC1 traced-vs-rest with a repository bootstrap (plus units, repositories and per-repository AUROC);
SC2 labelled public AUROC and TPR at 5% FPR on AIDev and on trace-labelled public functions, against pre-2022 control
humans (point estimate only below 30 positives);
SC3 known-human false-positive rate per repository and per language on the 47 pre-2022 repositories (in-distribution,
the benchmark used them);
SC4 false-positive rate on the disjoint control set, with CI;
SC5 benchmark AUROC per generator (Llama-3.2-3B vs Qwen2.5-Coder-7B), to show the overlap of the Qwen family with Binoculars;
SC6 Python-only benchmark AUROC (whole functions) with CI.

### Benchmark v2, and why windows were dropped
v1 used 40-line windows for non-Python human code and complete code for the AI side. A shape-only classifier (length,
lines, bracket balance, last-line shape, first-line indentation) then separated the labels (test AUROC 0.71 on the first
v2 draft, 0.77 on the window units), so detector AUROC partly measured the cut. The 0.55 limit for that classifier was
set after the first failure, not before. Cutting the AI reply to the human window's length did not fix it. Decision: the
benchmark uses **whole functions only** (Python by `ast`, JavaScript and TypeScript by tree-sitter), split 60/20/20 by
**repository** (a repository's style never sits on both sides), and the leak check must pass before any detector is
trained. Student-repository units are whole functions as well; code outside functions is not scored.
Whole functions alone were not enough: the shape-only classifier still reached test AUROC 0.715 (AI replies are a little
longer, end with a semicolon more often, and start differently; each cue is weak, together they add up). Second repair:
**shape matching**. A shape-only model (cross-fitted with repositories held out) scores every unit; a (human, AI) pair is
kept only if the two scores are within a caliper of 0.3. The caliper was chosen after seeing the leak AUROC at several
values (0.5 gave 0.62, 0.4 gave 0.56, 0.3 gave 0.53; `results/ai_leak_calipers.csv`) and is the loosest one tried that passes; it uses shape features and labels
only, never a detector score. 727 of 1,032 pairs remain. The leak AUROC on the final test split is 0.526 (limit 0.55).
The cost is stated plainly: the kept AI replies are the ones whose shape resembles the human function, so the benchmark
is harder than the unmatched one and not a sample of all generator output. Split 60/20/20 by repository, with the
repositories that have Python functions placed first so Python appears in all three splits:
train 436 pairs (25 repositories), validation 146 (12), test 145 (10); the test split has 48 Python, 46 JavaScript and
51 TypeScript pairs (4, 6 and 4 repositories). Caps: 40 Python functions and 20 JS/TS functions per repository, 5 to 120 non-blank lines, no test files, every line
authored before 2022-06-21 (`git blame`). Counterparts come from two **local** models (Qwen2.5-Coder-7B-Instruct 4-bit,
Llama-3.2-3B-Instruct 4-bit) in three modes (reimplement, complete, refine); the generator provider refuses any
non-loopback address. These generators are far from the tools students use (Claude, Cursor, Copilot) and the Qwen family
overlaps Binoculars' models; both are limitations, not fixed here.

## What was run for D2, and what it showed

Everything below was computed after the design in section 5 was committed (514afc1); the test split was evaluated once.
Scoring on one Mac (MPS, float16): about 3 functions per second for the zero-shot pair, about 20 per second for DroidDetect; the
10.4k functions took about 70 minutes. All files are in `results/`.

**Gate (`ai_validation_gate.csv`).** BinoDroid meets criteria 1 and 2 (benchmark-test AUROC 0.90, 95% CI 0.87 to 0.93; 70% of
model-written functions detected at 5% false positives) and **fails criterion 3** (AI-traced student functions: AUROC 0.38, CI 0.15 to
0.48; 27 functions in 4 repositories; per-repository AUROCs 0.05, 0.24, 0.41, 0.63). So it **does not pass the gate**, and
its estimates are labelled "unvalidated (gate failed)". The simple average of Binoculars and DroidDetect (0.85) and the stack of the
seven existing detectors (0.83) also meet criteria 1 and 2 and fail criterion 3; no other comparator meets criterion 1. No detector
meets criterion 3. The gate was not changed. The "rest" of a repository with traced commits is not known to be human, which makes
criterion 3 hard for any detector.

**Supplementary, not gating (`ai_supplementary.csv`).** AIDev agent code against human control: AUROC 0.83 (0.81 to 0.86), 53% detected at
5% false positives. Public functions from commits that declare AI authorship (591 functions, 27 repositories): AUROC 0.82 (0.77 to 0.87).
False positives: 2.0% on the benchmark's pre-2022 repositories (in-distribution), 2.3% on 18 new repositories, 1.7% on the disjoint control.
Per generator: Qwen2.5-Coder 0.93, Llama-3.2 0.87 (the Qwen family overlaps Binoculars). Python whole functions: 0.90 (0.83 to 0.94; 4 test
repositories). Compared with the first version of this work (ensemble AUROC 0.59 on AIDev), the gap between benchmark and real agent code is much smaller.

**Bias check (`ai_bias_check.csv`, `ai_bias_shared.csv`, `ai_bias_length.csv`).** BinoDroid flags 2.3% of public human functions (new repositories)
but 11.3, 25.0 and 8.1% of student functions in 2023, 2024 and 2025 (functions; 12.6, 32.3, 12.0% of lines), and 23.0% of public AI-trace
functions. The 2024 rate is as high as the public AI rate, although 2024 has no traced commit. It is not explained by shared starter-template
functions (flagged less) or by function length (the excess is in every length band). The cause is not established; the result is read as a
bias indicator (or unmeasured AI use) that this study cannot separate.

**Estimates (`ai_share_*.csv`, exploratory).** Corrected share of lines 16.2% (4.5 to 27.6), 51.0% (37.6 to 64.3), 15.1% (4.5 to 24.1) for
2023, 2024, 2025; they do not follow the traces and must not be reported as findings. Spearman correlation with traced commits −0.29.

DetectCodeGPT and the UniXcoder fine-tune were not run; by-year public repositories were not analysed.

## References

- Bao, G. et al. Fast-DetectGPT. ICLR 2024. arXiv:2310.05130
- Hans, A. et al. Spotting LLMs with Binoculars. ICML 2024. arXiv:2401.12070
- Idialu, O. J. et al. Whodunit: Classifying Code as Human Authored or GPT-4 Generated. MSR 2024. doi:10.1145/3643991.3644926
- Ji, Y. et al. An Exploratory Study on LLM-Generated Code and Comments in Code Repositories. 2026. arXiv:2607.01867
- Nguyen, P. T. et al. GPTSniffer. Journal of Systems and Software 214, 2024
- Orel, D. et al. Droid: A Resource Suite for AI-Generated Code Detection. EMNLP 2025. arXiv:2507.10583
- Shi, Y. et al. Between Lines of Code: Unraveling the Distinct Patterns of Machine and Human Programmers (DetectCodeGPT). 2024. arXiv:2401.06461
- Suh, H. et al. An Empirical Study on Automatically Detecting AI-Generated Source Code: How Far Are We? ICSE 2025. arXiv:2411.04299
