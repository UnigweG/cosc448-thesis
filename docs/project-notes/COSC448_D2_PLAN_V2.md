# COSC 448 D2, plan v2 (updated Tue 20 Oct): correct report, our own AI detector, explainer for the team

Deadline: Wed 21 Oct 2026, 11:59 pm (the user uploads the PDF to Canvas themselves).
Repo: ~/Desktop/cosc448-thesis. Outputs: ~/Desktop/COSC448_D2_OUTPUT/. Inputs: ~/Desktop/COSC448_D2_INPUTS/.
Old plan for reference: ~/Desktop/COSC448_D2_PLAN.md (its guardrails still apply).

## Standing rules (from the user, verbatim, must persist)
No git push, no PRs, no emails or posts. Never read, print or edit .env. Student code and names never leave the
machine (no repo names, no code in any output; pseudonymous codes R23-01 etc. only). Never loosen the validation gate
or move thresholds. Commit messages carry no Co-Authored-By or Claude-Session lines (the commit hook rejects
trailers). Do not delete anything outside OUTPUT/ and scratch dirs. `data/repos/*` is read-only. `git stash@{0}` is
the user's WIP, do not touch. Use `.venv/bin/python -m pytest tests` (plain pytest collects student repos).

## What the supervisor asked for (Gurkirn's prompt) and status

| Ask | Status |
|---|---|
| Difference across years, not repos; find which metrics stand out against years; analyse those | in report, re-verify |
| State the analysis used for each comparison; define each statistical test and why | in report, re-verify |
| SLOC and all lines (not only commits); time to merge; time to review | in report, re-verify the definitions |
| External AI tools with established baseline accuracy; cross-reference them; adopt; **code our own** | NOT done |
| Chart of repo characteristics per year; bar graph of tech stack per year | in report, re-verify |
| Bugs, reliability, security, issues, code smells broken into subcategories | in report, re-verify |
| Strong emphasis on the AI detection code | NOT done |
| Remove bloat | no page limit; remove repetition, waffle, filler only |

## Changes from plan v1 (user feedback)
- **No page limit.** Do not shorten for length. Keep all important information; the team must be able to explain
  everything in it. Remove only repetition, waffle, filler and padding.
- **Metrics must be defined correctly.** Every metric in the report gets an exact definition checked against the code
  that computes it and against SonarQube's documentation (not from memory).
- **A second document:** a plain-language markdown explaining everything in the report, for the user and Gurkirn.
- **The detector must be our own (possibly adapted from existing ones), compared against the existing ones, and must
  work on both our 2023–25 repos and public repos**, with a few public repos across the years as a bias check.

## 1. Branch (5 min)
Tag the current head `d2-v1-backup`. Work on new branch `d2-v2` cut from the current head. The old branch stays as a
backup. Nothing deleted; `data/` is gitignored and stays; old scores stay in `data/ai/superseded/`.

## 2. Metric definitions audit (about 1.5 h)
2.1 List every metric in the report: the 13 headline metrics, subcategory metrics (bugs, reliability, security,
    issues, code smells, by type and severity, MQR quality and impact), SLOC (`ncloc`), all lines (`lines`),
    time to first review, time to merge, per-KLOC rates, cyclomatic complexity, dead code, severe share, PR metrics,
    traced commits, tech-stack shares, and the AI metrics.
2.2 For each, record: exact definition, unit, the script and column that computes it, the SonarQube measure key or
    rule/tag it uses, any filter (tests excluded, language scope). Check against code and SonarQube 26.9/26.10 docs
    (fetch the docs; do not assume). Flag any metric whose report wording does not match what the code computes
    (examples to check: ncloc vs lines vs "lines of code" wording, bugs vs reliability issues, KLOC denominator,
    time-to-merge median vs mean and what is excluded, "first review" definition and how self-reviews and bots are
    handled, `severe_share`, `dead_per_kloc` rule list).
2.3 Fix wrong definitions in the report text and tables; if a number is computed differently from how it is
    described, fix the description (or the code with a test if the code is wrong). Record each finding in
    `OUTPUT/METRIC_DEFINITIONS_AUDIT.md`.

## 3. Benchmark rebuild (about 2 h including scoring)
Problem found in review: non-Python human units are 40-line windows cut mid-file, AI units are whole code, so
detectors can read truncation (brace balance alone gives AUROC 0.705 on JS/TS test units).
3.1 Rebuild the human side from **whole syntactic units** (Python by `ast`; JS/TS by tree-sitter if installable,
    otherwise a brace matcher). Keep the rule that every line was authored before 2022-06-21 (git blame).
3.2 Match human and AI units on length (token bins) and language.
3.3 **Leak check before any detector is trained:** a structure-only classifier (length, line count, brace balance,
    last-line shape) must have test AUROC ≤ 0.55; if not, fix the units and repeat. Report the number.
3.4 Same 60/20/20 split by original unit and group. Control set stays disjoint from the benchmark (existing
    `draw_control` / `control_overlap` guard and tests stay).

## 4. Public-repo bias panel (about 1.5 h)
Purpose: show the detector is not just fitted to our students' repos, and compare it on code the team did not write.
4.1 **Known-human public panel:** the existing pre-2022 external repos (47 already cloned). Report false-positive
    rate per language and per detector.
4.2 **Public repos across the years:** choose a few (about 3 to 5 per year, 2023, 2024, 2025) public repos of similar
    kind and size to the capstone projects (web apps, course or capstone-like), found with the logged-in `gh` CLI,
    permissive licence or at least readable. Clone to `data/external/public_by_year/`. Record them in
    `config/ai_public_year_repos.txt`. Only use code added in that year (blame dates), tests excluded, same sampling
    as the student sample. No ground truth, so use them to check: (a) flagged share by year vs the student cohorts,
    (b) that flagged share for known-human pre-2022 code is not lower than for the students' code for reasons of
    language or style, (c) detector agreement. State plainly that these have no labels.
4.3 **Public positives:** AIDev real agent-written code (540 units) and repos with explicit AI trailers, as the
    labelled out-of-domain test.
4.4 Public repo names are fine to name (public). Student repos stay pseudonymous.

## 5. Our own detector: "BinoDroid" (about 4 h)
Design is written down in `docs/ai_detection.md` **before** the test split is scored, then frozen.
5.1 Inputs from the two existing tools chosen in D2: Binoculars (Qwen2.5-Coder-1.5B base + instruct): observer
    log-perplexity, cross-perplexity, their ratio, mean entropy, token log-prob variance, share of rank-1 tokens;
    DroidDetect-Large-Binary: AI logit and a PCA-reduced pooled embedding (PCA fit on the train split only).
5.2 Model: regularised logistic regression (primary), small gradient boosting (comparison). Train on train split,
    calibrate on validation, evaluate once on test. Structure features excluded on purpose.
5.3 **Compare with existing detectors** on the same splits and the same table: Binoculars alone, DroidDetect alone,
    Fast-DetectGPT, log-likelihood, log-rank, entropy, stylometric, simple average, BinoDroid. Report AUROC, TPR at
    1% and 5% FPR, F1, bootstrap CIs, by language and generation mode, plus agreement between detectors.
5.4 Also report each existing tool's published baseline accuracy (cite the papers: Binoculars, Fast-DetectGPT,
    DroidDetect/DroidCollection, DetectCodeGPT) next to what it scored on our benchmark.
5.5 **Gate unchanged:** AUROC CI lower bound > 0.75, TPR@5%FPR ≥ 0.5, traced-vs-rest AUROC CI lower bound > 0.6.
    Also report the AIDev AUROC, the public-human FPR, and the control FPR.
5.6 Code (the supervisor will add it to the repo): `scripts/ai_detect/binodroid.py` (features, model),
    `scripts/10c_binodroid.py` (CLI: features, fit, score, validate), tests, docs. Short, commented, repo style.
5.7 Not run, and the report says so: DetectCodeGPT (about 21 passes per unit), end-to-end UniXcoder fine-tune.
5.8 If it fails the gate: say so with numbers; do not move thresholds or retry on the test split. Estimates stay
    labelled exploratory. Trace counts remain the primary AI evidence.

## 6. Score and estimate (about 1.5 h, unattended)
Timing run on 50 units first; run under `caffeinate`. Score benchmark, AIDev, control, public-by-year panel and the
student sample (7,974 units). Then `validate` and `estimate` (Rogan–Gladen with BinoDroid's measured TPR/FPR; share
intervals resample **repos**, not units). Rerun the one-repo demo.

## 7. Report (about 4 h; no page limit)
7.1 Keep everything that explains a result. Remove repetition (the same number restated in text, table and
    appendix without a reason), filler sentences, and methods text that says nothing the reader can use.
7.2 Year differences lead. Each results section opens with "Analysis: …" naming the test and why. Statistical tests
    are defined once, in plain language, with when each is used.
7.3 AI section rewritten around the code: what the external tools are and their published baselines; how they were
    cross-referenced; how BinoDroid is built and adapted from the two; the benchmark and leak check; the public
    panel; comparison table; the gate; estimates and their status; limits. Include a code appendix.
7.4 Rebuild with `13_build_report.py`, check with `12_check_report_numbers.py`, convert to PDF, inspect every page
    visually (pdftoppm). Add an independent check: recompute at least 10 headline numbers from raw data, not from
    the results CSVs.

## 8. Explainer for the team (about 1.5 h)
`OUTPUT/REPORT_EXPLAINED.md`, written for the user and Gurkirn, plain language, section by section following the
report: what each part does, how each metric is computed and why that definition, what each test means and why it was
chosen, how to read each table and figure, how the benchmark and BinoDroid work, what the gate is, what failed and
why, what each number means, and likely questions with short answers. No student names or code.

## 9. Final checks and handover (about 1 h)
`.venv/bin/python -m pytest tests` all green. Commit code and tests on `d2-v2` (no trailers, nothing pushed).
Update PROGRESS.md, AI_DETECTION_SUMMARY.md, DEMO_SCRIPT.md. Final message: what was done per part, what failed,
what is unvalidated.

## 10. Schedule
Tue evening: sections 1 to 5 code and benchmark. Tue night: section 6 runs unattended. Wed morning: validate,
estimate, report. Wed afternoon: explainer, checks, buffer. Final PDF by 9 pm.

## 11. Risks
- The gate may fail again (earlier real-agent AUROC was 0.59). Report honestly either way.
- Public-by-year repos have no labels, so they test bias and agreement, not accuracy. Say so.
- If time runs short: drop the GBM comparison and some ablations first; never drop the leak check, the metric
  audit, or the explainer.
- Stretch only if time remains: SonarQube-scan the pre-2022 repos for a true pre-AI metric comparison.

---
## ADDENDUM v2.1 (Tue 20 Oct, after the user's feature discussion). Where it conflicts with sections 1 to 11, this wins.

### A. Fact corrections found when checking the earlier claims against results/ai_signals.csv
- Traced commits: **53 commits in 12 repos, all in the 2025 cohort** (0 in 2023, 0 in 2024). The earlier "0 / 2 / 13 repos"
  is the count of repos with **any** AI signal (config files, agent branches, reviews, traces): 0 / 2 / 13 of 22 / 26 / 20.
  Fix every place in the report, docs and summaries that says otherwise. Within-repo traced-vs-untraced comparisons
  are therefore possible only in 2025 repos.
- Process metrics that exist today (`results/process_metrics.csv`): PR size (additions+deletions), files per PR,
  commits per PR, time to first review, time to merge, review rounds, comments per PR, uncommented PR share.
  **Not computed yet:** lines per commit, files per commit, commit message length, review message size (characters).
  These need new code (git log for commits; GitHub review data if it is stored locally; otherwise say it is unavailable).
- Existing stylometric features live in `scripts/ai_detect/features.py` (`generic_features`, `python_features`); the
  audit must list them exactly instead of describing them from memory.

### B. Three layers of AI evidence (replaces the single-detector framing)
1. **Traces (strongest, validated):** commits that declare AI authorship. Lower bound only.
2. **Detector BinoDroid (new code):** scores one function or file. Inputs: Binoculars signals, DroidDetect score,
   and a short list of code-level style features: docstring length and completeness, comment-to-code ratio, comments
   that restate the line, function length, cyclomatic complexity and nesting per function, identifier length, line-length
   uniformity, blanket try/except, type-hint coverage, emoji in comments or logs, near-duplicate blocks.
   **Ablation rule:** train three versions on the train split (LM signals only, style only, both). The style features
   stay in the detector only if "both" beats "LM only" on the validation split by a margin written down before the test
   split is touched; otherwise they are reported as supporting evidence. Length is neutralised by length-matching.
3. **Supporting process evidence (not detector inputs):** lines and files per commit, commit message length, PR size,
   time to first review, review message size, plus code-level descriptives by year (function length, docstring
   length, complexity). Shown (a) in 2025 repos, traced commits vs untraced commits within the same repos, and
   (b) by cohort year. Worded as "consistent with" or "not consistent with"; never as proof, because these also
   move with deadlines, team size and course changes. Do not put process features into the detector.

### C. Public-repo labels (replaces "public repos have no labels")
- **Certain human:** pre-2022 code (every line authored before 2022-06-21), the 47 repos already cloned.
- **Positive AI:** lines added by commits with explicit AI trailers in public repos (Co-authored-by Claude, Copilot,
  Cursor, agent bots), plus AIDev (540 units). Selection criteria and counts recorded in
  `config/ai_public_year_repos.txt` and the report.
- **Within-repo before/after:** for public repos that adopt AI partway, lines added **before the first AI trailer** are
  clean negatives and traced commits are positives. Team style is held constant. Lines after adoption without a trace
  are not labelled (traces undercount AI use).
- **By-year public repos (2023, 2024, 2025), 3 to 5 each:** pick repos whose history spans the year. Use them for
  labelled evaluation where traces exist, and otherwise as an unlabelled bias check (flagged share vs student cohorts,
  language and style effects, detector agreement). State which parts are labelled and which are not.
- Public repo names may appear in outputs. Student repos stay pseudonymous.

### D. The gate, explained for the report and the explainer
Pre-set pass/fail test, fixed before results were seen. A detector may be used for year estimates only if all hold on
held-out data: (1) benchmark-test AUROC with a 95% CI lower bound above 0.75; (2) TPR at 5% FPR of at least 0.5;
(3) in our repos, traced code ranks above the rest of its repo, AUROC CI lower bound above 0.6. "Unchanged" means these
exact thresholds are reused for BinoDroid and never lowered. The previous run failed on all detectors. Add AIDev AUROC,
public-human FPR and control FPR as reported (not gating) numbers. Explain the gate in plain language in the report's
AI section and in REPORT_EXPLAINED.md.

### E. Updated order of work
1. Branch (tag `d2-v1-backup`, branch `d2-v2`: already created, working tree clean).  2. Metric definitions audit
(including the corrected traced counts).  3. Benchmark rebuild with whole units and the leak check.  4. Public repos:
collect, label, record.  5. BinoDroid: freeze design (including the ablation margin) in `docs/ai_detection.md`, then
build, train, one test evaluation.  6. Compare with existing detectors, gate.  7. Layer 3 process and descriptive
comparisons (new code for the missing commit and review-message metrics).  8. Score and estimate (repo-level
resampling).  9. Report rewrite, number checker, independent recompute of at least 10 numbers, PDF visual check.
10. REPORT_EXPLAINED.md.  11. Tests, commit (no trailers, no push), PROGRESS and summaries.

### F. Priorities if time runs short (deadline Wed 21 Oct 11:59 pm)
Must: audit, benchmark rebuild + leak check, BinoDroid (LM + Droid) with comparison table and gate, report AI section
with code appendix, REPORT_EXPLAINED.md, tests green. Should: style-feature ablation, labelled public set, Layer 3 for
metrics that already exist. Stretch: new commit-message and review-message metrics, gradient-boosting comparison,
SonarQube scan of pre-2022 repos.
