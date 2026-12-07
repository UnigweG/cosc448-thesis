# COSC 448 D2, FINAL PLAN (Tue 20 Oct 2026). Supersedes COSC448_D2_PLAN_V2.md and its addendum.

Deadline: Wed 21 Oct 2026, 11:59 pm. The user uploads the PDF to Canvas themselves.
Repo ~/Desktop/cosc448-thesis, branch `d2-v2` (tag `d2-v1-backup` exists). Outputs ~/Desktop/COSC448_D2_OUTPUT/.
Status: plan only. No work has started. Nothing runs until the user says go.

## Rules (user's, verbatim, always apply)
No git push, no PRs, no emails or posts. Never read, print or edit .env. Student code and names never leave the machine
(pseudonymous codes only; never pass a remote generator such as `anthropic:` or `openai:`; exclude `org:COSC-499-*` from
any `gh search`). Never loosen the gate or move thresholds. Commit messages carry no Co-Authored-By or Claude-Session
lines. Do not delete anything outside OUTPUT/ and scratch dirs: move old files to `data/ai/superseded/` before
regenerating, never overwrite with --force. `data/repos/*` read-only. Do not touch `git stash@{0}`.
Run tests with `.venv/bin/python -m pytest tests`.

## What is wanted (supervisor's prompt, plus the user's changes)
Year differences, not repo differences; name and define each test and why; SLOC and all lines; time to merge and time to
review; external AI tools with established accuracy, cross-referenced, adopted, and **our own coded**; repo characteristics
chart; tech stack per year; bugs, reliability, security, issues, smells in subcategories; strong emphasis on the AI code.
User: **no page limit**, but no repetition, waffle or filler; metric definitions must be correct; a second markdown that
explains everything in the report for the user and Gurkirn; the detector must work on our 2023 to 2025 repos and public
repos, be compared with existing detectors, and be checked for bias towards our repos.

## Facts checked (corrected)
- Traced commits: 53 commits in 12 repos, **all 2025** (0 in 2023, 0 in 2024). Repos with **any** AI signal: 0 / 2 / 13 of
  22 / 26 / 20. Fix any text that mixes these up.
- In the scored sample only **29 traced units from 4 repos** exist. Gate criterion 3 is badly underpowered with 4 clusters.
- Existing process metrics: PR size, files per PR, commits per PR, time to first review, time to merge, review rounds,
  comments per PR. Not available: lines or files per commit, commit message length (needs `git log` code), review text
  (not stored locally).
- Existing style features (`scripts/ai_detect/features.py`): comment ratio, comment length, docstring ratio, type-hint
  ratio, try ratio, max depth, identifier length, line-length SD, non-ASCII ratio. Missing: cyclomatic complexity (radon is
  installed), near-duplicate blocks, restating comments.
- Benchmark AI side: Llama-3.2-3B and Qwen2.5-Coder-7B (4-bit, local). Binoculars uses Qwen2.5-Coder-1.5B, so the
  families overlap. Human units: 4,771, of which only 704 Python functions are whole; all JS/TS units are 40-line windows.
- Human units were split by unit, not by repo, so repo style leaks across splits. `docs/ai_detection.md` still says the
  human code comes from "COSC 499 cohorts"; it is the 47 public repos.

## The gate (explained, and unchanged)
A pass/fail test fixed before results were seen. A detector may be used for year estimates only if on held-out data:
1. benchmark-test AUROC, 95% CI lower bound > 0.75;
2. TPR at 5% FPR ≥ 0.5;
3. in our repos, traced code ranks above the rest of its repo, AUROC CI lower bound > 0.6.
Same thresholds for BinoDroid and every comparator. Never lowered. **Expectation set honestly:** criterion 3 rests on 29
units in 4 repos and probably cannot be met; report it with a repo-cluster bootstrap and say it is underpowered. The
deliverable is "detector built, gate applied unchanged, outcome reported", not a promised pass. The designer saw earlier
results, so say criterion 3 and AIDev are not blind to the design. BinoDroid is named as the single candidate for estimates.

## Supplementary checks (defined now, before any scoring; reported next to the gate, never instead of it)
The gate is not edited. These are extra evidence only. Write them into `docs/ai_detection.md` with the frozen design.
Report them in a separate table headed "Supplementary (not gating)". A gate failure stays a failure however these look.
- **SC1 Traced-vs-rest, clustered.** The criterion-3 AUROC recomputed with a bootstrap that resamples repos (the 4 repos
  with traced units in the sample), plus the number of units and repos behind it. State plainly that it is underpowered.
- **SC2 Labelled public AUROC.** AUROC and TPR at 5% FPR on AIDev (540 units, already scored) and on lines added by
  explicit-trailer commits in public repos, against pre-2022 public lines as negatives. Report positives and repos counts.
  If the public positive count is too small to give a CI, say so and report the point estimate only.
- **SC3 Known-human false-positive rate.** FPR at the 5%-FPR threshold per repo and per language on the 47 pre-2022 repos
  (in-distribution, because the benchmark used them) and on any new out-of-sample public repos.
- **SC4 Control false-positive rate.** On the disjoint student control set, with CI.
- **SC5 Cross-generator.** Benchmark AUROC per generator (Llama vs Qwen), to show the Qwen-family overlap with Binoculars.
- **SC6 Python-only.** The primary clean benchmark number (whole Python functions), with CI.
Rules: all six thresholds are for reading only (no pass/fail), none can turn a gate failure into a pass, and the report
says which results are gating and which are supplementary. Estimates are labelled validated only if the gate passes.

## Three layers of AI evidence
1. **Traces**: commits that declare AI authorship. Strongest, a lower bound only.
2. **BinoDroid (our detector)**: scores one function or file. Honest description: a stacked detector that re-parameterises the
   existing ensemble with new Binoculars-derived and DroidDetect-derived inputs, and our own features and code. Not a new
   algorithm.
3. **Supporting process evidence** (not detector inputs): PR size, time to first review, time to merge, and the new commit
   metrics, plus code descriptives by year (function length, docstring length, complexity). Shown for traced vs untraced
   commits inside the 2025 repos, and by cohort year. Worded "consistent with / not consistent with", never proof.

## Steps, in order, with realistic times (and what to cut)

**S0 Branch and housekeeping (15 min).** Branch exists. Move old AI score files, benchmark and results CSVs to
`data/ai/superseded/v1/` before anything is regenerated. Fix the stale doc line about COSC 499.

**S1 Metric definitions audit (2 to 2.5 h). MUST.** Reuse `docs/metrics_definitions.md` and `docs/metrics_mapping.md`. For
every metric: exact definition, unit, script and column, SonarQube measure key or rule, filter. Verify against SonarQube
docs (fetch them). Check specifically: ncloc vs lines, bugs vs reliability issues, KLOC denominator, median vs mean, first
review handling of bots and self-review, severe_share, dead-code rule list, language scope. Also check the supervisor
items: mean, median, SD and skew shown; one summary table; lines of code per repo appendix kept; cross-language caveats.
Output `METRIC_DEFINITIONS_AUDIT.md`. Fix wrong wording; fix code with a test only if the code is wrong.

**S2 Benchmark repair (3 to 4 h). MUST.**
a. Primary result: **Python whole-function benchmark** (704 human functions, AI counterparts). This is the clean number.
b. Other languages: truncation-matched repair with no regeneration, cutting AI units to the same line and token windows as
   the human windows. Whole-unit JS/TS extraction with tree-sitter and regeneration is **stretch**.
c. **Split by repo** for human units (new 60/20/20 by repo), AI counterparts follow their source unit.
d. **Leak check before training:** structure-only classifier (length, lines, brace balance, last-line shape) must have test
   AUROC ≤ 0.55. The 0.55 limit was set after the first failure; say so in the report.
e. Report per-generator AUROC (Llama vs Qwen) and the Qwen-family overlap with Binoculars as a limitation, plus that the
   generators are far from the real tools (Claude, Cursor, Copilot).
f. Control set stays disjoint from the benchmark (existing guard and tests rerun). Truncation: units over 512 tokens are
   cut by the scorers, so cap or window all units identically.

**S3 BinoDroid (4 to 5 h). MUST (LM + Droid core).**
- Freeze the design in `docs/ai_detection.md` **before** scoring test, with numbers: inputs, model, hyperparameter
  selection by group-CV inside train only, and the ablation rule.
- Inputs: Binoculars (observer log-perplexity, cross-perplexity, ratio, entropy, token log-prob variance, rank-1 share);
  DroidDetect logit and a PCA-reduced pooled embedding (PCA fit on train). New extraction code and a full rescore
  (about 1 to 1.3 h unattended: zero-shot ~55 min across all sets, DroidDetect ~10 min).
- Model: regularised logistic regression. Gradient boosting is stretch.
- **Style features are excluded by default.** They enter only if "LM + Droid + style" beats "LM + Droid" by at least 0.03
  AUROC in group-CV inside train, and does not lower AUROC on AIDev (a non-gate check). Language-specific features such
  as type-hint coverage stay out of the pooled model. Otherwise they appear as descriptives (Layer 3).
- Comparison table on the same splits: Binoculars alone, DroidDetect alone, Fast-DetectGPT, log-likelihood, log-rank,
  entropy, stylometric, simple average, BinoDroid. AUROC, TPR at 1% and 5% FPR, F1, bootstrap CIs, by language and mode,
  detector agreement. Published baselines (cited) beside our measured numbers.
- Code deliverable: `scripts/ai_detect/binodroid.py`, `scripts/10c_binodroid.py` (features, fit, score, validate), tests,
  docs. Must run from a clean checkout. Test split evaluated once.
- Not run, and the report says so: DetectCodeGPT (about 21 passes per unit) and an end-to-end UniXcoder fine-tune.

**S4 Public repos and bias (2.5 to 3.5 h). SHOULD.**
- *In-distribution false positives:* the 47 pre-2022 repos, FPR per repo and per language, labelled as in-distribution
  because the benchmark used these repos.
- *Out-of-sample:* a few new public repos not used by the benchmark. AIDev (540 units, already scored, do not rerun) as
  labelled AI.
- *Labelled public set:* pre-2022 lines as negatives; lines added by explicit-trailer commits as positives (in practice
  2025 only). Lines after adoption without a trailer are never labelled. Needs `provenance.py` adapted to arbitrary repos.
- *By-year public repos (3 to 5 per year):* descriptive bias check only, no tests, repo counts shown, wording "consistent
  with". 2023 and 2024 have almost no trailers, so they have no positives. Cut this first if time is short.
- Public repo names may appear; student repos stay pseudonymous.

**S5 Pre-AI comparison (1 h). SHOULD, promoted.** The grader asked for the pre-AI repos to be extended. Scanning ~47 repos
with SonarQube takes about 10 to 15 minutes at the earlier ~12 s per repo, so run it with the same settings and compare
headline metrics with the 2023 to 2025 cohorts, language-matched where possible. Check the server is up first.

**S6 Score, validate, estimate (1.5 h, unattended).** Compute SC1 to SC6 here as well. Benchmark, control, AIDev, student sample (7,974), public sets.
Rogan–Gladen with BinoDroid's measured TPR/FPR; share intervals resample **repos**, not units. If the gate fails, estimates
are labelled exploratory and traces stay the primary AI finding. Rerun the one-repo demo.

**S7 Layer 3 (1 to 2 h). SHOULD for existing metrics; STRETCH for new ones.** Traced vs untraced inside 2025 repos and by
year from existing process metrics. New `git log` metrics (lines and files per commit, message length) only if time allows.
Review message size is unavailable and stated as such.

**S8 Report rewrite (5 to 6 h). MUST.** No page limit. Year differences lead; each results section opens with
"Analysis: …" naming the test and why; each test defined once in plain language. AI section built around the code: external
tools and baselines, cross-referencing, how BinoDroid is built, benchmark and leak check, limits (generator mismatch, small
traced set, family overlap), comparison table, gate, estimates and status, code appendix. Remove repeats and filler only.
Rebuild, run the number checker, add an independent recompute of at least 10 numbers from raw files, PDF, inspect every page.

**S9 REPORT_EXPLAINED.md (2 h). MUST.** Plain language, section by section: what each part does, how each metric is computed
and why, what each test means and when it applies, how to read each table and figure, how the benchmark and BinoDroid
work, the gate, what failed and why, likely questions with short answers. No student names or code.

**S10 Final (1 h). MUST.** Tests green, commit on `d2-v2` (no trailers, no push), update PROGRESS, AI_DETECTION_SUMMARY,
DEMO_SCRIPT. Flag that the draft message to Anubhav (Bandit calculation, AI-detection questions) still needs the user to send.

## Schedule
Tue evening: S0, S1, start S2. Tue night: S3 code, start long scoring runs. Wed morning: S4/S5, validate, estimate.
Wed afternoon: S8, S9. Wed 6 pm: final checks. Wed 9 pm: PDF done.
Run the audit and report prep while scoring uses the GPU.

## If time runs short, cut in this order
1. By-year public repos. 2. Style-feature ablation (ship LM + Droid only). 3. Gradient boosting. 4. New commit metrics.
5. Whole-unit JS/TS regeneration. Never cut: S1 audit, leak check, S9 explainer, gate reporting, tests.

## Risks
Gate probably fails again (criterion 3 especially). Benchmark generators differ from real tools, which probably explains
the benchmark-to-real gap. Report length grows with explanations; fine, but no filler.
