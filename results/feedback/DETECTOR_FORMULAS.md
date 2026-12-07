# The two detectors: formulas, variables, and what to try swapping

Every number below is taken from the code in `scripts/ai_detect/` and `scripts/20_file_detect.py`.
Measured numbers (AUC, means) come from `detector_features_2022_vs_later.csv`.

## 1. Binoculars (zero-shot, no training)

Two language models that share a tokenizer read the same tokens x_1 ... x_L of a chunk (at most 512 Qwen tokens).

| Symbol | Column | Formula | Plain meaning |
|---|---|---|---|
| observer M1 | `obs_logppl` | -(1/L) sum_i log M1(x_i given x_<i) | How surprised the **base** model (Qwen2.5-Coder-1.5B) is by the real next token. |
| performer M2 | `perf_logppl` | -(1/L) sum_i log M2(x_i given x_<i) | How surprised the **instruct** model (Qwen2.5-Coder-1.5B-Instruct) is by the real next token. |
| cross-perplexity | `xppl` | -(1/L) sum_i sum_v M1(v given x_<i) * log M2(v given x_<i) | How surprised M2 is by the tokens M1 *expects*, averaged over M1's whole next-token distribution. No real token enters. |
| **score** | `bino_score` | `perf_logppl / xppl` | The Binoculars statistic. **Lower = more AI-like.** |

How to read it:

- **Numerator (`perf_logppl`)**: low when the text is predictable. Machine text is predictable, but so is boilerplate (imports, getters, config).
- **Denominator (`xppl`)**: a per-position measure of how hard the context is. In a boilerplate stretch both models are confident, so `xppl` is small too. Dividing by it removes the "this code is just easy" effect, which a plain perplexity detector cannot do.
- `obs_logppl` is stored but **not used** in the score. It is a plain perplexity detector on its own.
- A file's value is the token-weighted mean over its chunks.
- **No published threshold exists** for this Qwen pair. The paper's thresholds are for Falcon-7B pairs on prose, and the paper did not evaluate code.

## 2. DroidDetect (supervised)

| Step | What happens |
|---|---|
| Input | Chunks of at most 510 content tokens plus `[CLS]` and `[SEP]` (512). |
| Encoder | ModernBERT-large, trained by the DroidDetect authors on DroidCollection (about 1M samples, 43 generators). |
| Pooling | Mean of the token states (no padding, batch size 1). |
| Head | Linear(1024 -> 128), ReLU, Linear(128 -> 2): `droid_logit_human`, `droid_logit_ai`. |
| Output | `droid_p_ai` = softmax over the two logits, token-weighted mean over chunks. `droid_label` = MACHINE_GENERATED when `droid_p_ai` >= 0.5. |

**There are no interpretable features inside it.** The 1024-number embedding is learned; the only readable quantities are the two logits and their softmax. So "pull the features out one by one" is only possible for Binoculars. For DroidDetect, the usable comparisons are the logit (`droid_logit_ai`, unsaturated) versus the probability (`droid_p_ai`, which piles up near 1), and the per-chunk share (`droid_ai_chunk_share`).

## 3. Which pieces separate 2022 from 2023-25?

Area under the ROC curve (AUC): "is a 2023-25 Python file more AI-like than a 2022 Python file". 0.5 means no separation. The perplexities are flipped so that higher always means more AI-like. Python files with 30-300 SLOC: 55 files from 1 repo in 2022 against 2,404 files from 47 repos in 2023-25 (`detector_features_2022_vs_later.csv`).

| Quantity | AUC | Read |
|---|---|---|
| `droid_logit_ai` | 0.69 | Best, but still weak. |
| `droid_p_ai` | 0.69 | Nearly identical to the logit. |
| `bino_score` | 0.63 | The ratio carries more signal than its parts. |
| `perf_logppl` | 0.56 | Weak. |
| `obs_logppl` | 0.55 | Weak. |
| `xppl` | 0.48 | Nothing. |

On every Python file (not only the band) the order is the same: Droid logit 0.71, Droid probability 0.68, Binoculars 0.61, perplexities 0.57, `xppl` 0.46.

## 4. Where the two detectors agree and where they contradict (Python band)

- Per file the two agree only weakly: Spearman 0.22 between `droid_p_ai` and the inverted Binoculars score. Per repo (36 repos with at least 10 band files) it is 0.45 (`link_file_correlation.csv`, `link_repo_correlation.csv`). Inverting Binoculars only flips the sign.
- Take the 10% most AI-like files by each detector alone. 260 files each, 48 in both, against 26 if they were independent (Jaccard 0.10). At 25%: 648 each, 230 in both against 162. At 50%: 1,296 each, 743 in both against 648 (`link_matched_thresholds.csv`).
- Files where **Droid says AI (>= 0.9) and Binoculars says human-like (top quartile of the score)** are 113 files with a median of 84 SLOC. Files where **Binoculars says AI and Droid says human (<= 0.2)** are 33 files with a median of 44 SLOC. Files both call human are the shortest (median 39.5 SLOC, 56 files); files both call AI are 274 files with a median of 92.5 SLOC. Droid's score grows with file size inside Python (Spearman +0.30) and Binoculars' does not (-0.02), which is one reason they split (`detector_contradictions.csv`).

## 5. Things to try swapping (needs a decision)

1. **Binoculars with the observer and performer swapped**, or with a different pair, to see whether the signal comes from the instruct-versus-base gap or from the code model (needs a rescore).
2. **`perf_logppl / obs_logppl`** as a cheaper ratio: same metrics, a different calculation (needs no new model, but a new score definition).
3. **`droid_logit_ai` instead of `droid_p_ai`** in every plot. The logit does not saturate and its means and standard deviations are more meaningful (already in the data).
4. **A 2022-anchored threshold** for each detector (`calibration_2022_anchored_python_scopes.csv`). In the band the cut-off that flags at most 5% of the 55 2022 files is Droid > 0.912 and Binoculars < 0.813; at 0% it is Droid > 0.998 and Binoculars < 0.75.

## 6. What contributes to each score (measured, Python 30-300 SLOC)

Files `drivers_binoculars_decomposition.csv`, `drivers_feature_correlations.csv`, `drivers_linear_models.csv`, `drivers_leave_year_out.csv`.

**Binoculars is an exact ratio, so it can be split exactly.** `log(score) = log(perf_logppl) - log(xppl)` holds with zero error on single-chunk files (523 files). In a variance split, the numerator accounts for about +2.0 times the variance of `log(score)` and the denominator for about -1.0 (the two sum to 1). `perf_logppl` and `xppl` correlate at 0.96 (Spearman), so most of what makes code predictable to the performer also makes it predictable to the observer, and the ratio keeps only the part they disagree on. On those single-chunk files the score tracks `perf_logppl` more (0.66) than `xppl` (0.43).

**Surface features vs the scores** (Spearman, 2,592 files):

| Feature | Droid p(AI) | Binoculars score (low = AI-like) |
|---|---|---|
| lines of code | +0.30 | -0.02 |
| comment-line share | +0.25 | +0.13 |
| mean line length | +0.24 | +0.16 |
| longest line | +0.22 | +0.16 |
| type-annotated function share | -0.24 | -0.03 |
| import-line share | -0.18 | 0.00 |
| mean identifier length | -0.04 | +0.14 |
| classes per 100 lines | +0.10 | -0.16 |

A linear model on 16 such features explains 29% of Droid's probability, 33% of its logit and 10% of the Binoculars score. So Droid's output is partly explained by file shape (size, line length, comments, annotations); Binoculars is mostly something else, which these features do not capture. These are associations, not causes: they say what goes with a high score in this student code.

**Comments**: the same files without comments and docstrings score differently, and not in one direction (Droid -0.05 to +0.35 on the mean by year); see `README.md`.
