# The D2 report, explained

Written for Gurkirn and Gabriel. It follows the report section by section and says, in plain words, what each part does, how
each number is computed, why it is there, how to read each table and figure, and what to say if someone asks. Nothing here is
new evidence: if this file and the report disagree, the report and `results/*.csv` win (every number below is generated from
them by `scripts/19_build_explained.py`). Repositories are named only by pseudonymous codes.

## 0. The whole report in one page

**Question.** Dr. Hui wanted to know how COSC 499 capstone projects differ **by year** (2023, 2024, 2025), not by team. So every
repository is one observation of its year (22 + 26 + 20 = 68 repositories) and every test asks
"do the three years differ?".

**What is measured.** Size (lines of code), bugs, reliability, security, issues and code smells (SonarQube), dead code, time to
review and time to merge, team process, tech stack, and traces of AI coding tools in the git history. Then an AI-code detector of our
own (BinoDroid) is built and tested.

**What was found.** 2025 differs from 2023 and 2024 on a coherent set of measures: about 3.6 times as much code, fewer bugs and vulnerabilities per line, more complex code per line, more severe issues among the issues
that exist, more pull requests per week. The change is a break in 2025, not a steady trend. We cannot say that AI tools caused it.

**What did not work, and what the report says about it.** See section 6 for the AI part, which has its own one-page summary, and section 12 for the list of what failed or was not done.

## 1. Data and Methods

**Which repositories.** All repositories of the three course organisations that match the year's capstone naming pattern, are
at least 1,000 KB, and are not starter templates or empty. Each is measured once, at the head of its default branch when cloned
(a *snapshot*). 22, 26 and 20 repositories.

**Three subsets, and why.** SonarQube could analyse 57 repositories fully (19 per year). Eleven were only partly analysable (nine
with a lot of C#, which the command-line scanner does not read; one mostly Dart; one with 180,000 lines of vendored grammar
files). Counting them would count unanalysed code as zero, so they are left out of every SonarQube comparison. The Python
measures (Radon, Pylint, Bandit, vulture) use the 40 repositories with at least 500 lines of Python. Process measures (pull
requests, reviews, commits) come from git and the GitHub API and use all 68. Every table says which subset it uses.

**Tools.** SonarQube Community Build 26.9 is the main tool. We also re-ran everything on 26.10 as a sensitivity check; sizes and
vulnerabilities did not change, but the issue counts and the severe share do (the 26.10 default rule profile is smaller), so
conclusions about issue rates are stated for 26.9. Radon measures Python complexity and size, Pylint scores Python style, Bandit
finds Python security issues, vulture finds unused Python code.

**Definitions you must be able to say out loud (from the audit, `METRIC_DEFINITIONS_AUDIT.md`).**

* *All lines* = physical lines, including blank and comment lines. *ncloc* = lines of code: lines with at least one character that is
  neither whitespace nor part of a comment. *KLOC* = ncloc / 1000. Every "per KLOC" rate divides a repository's count by its own KLOC.
* ncloc covers every language SonarQube reads, including CSS, HTML and XML (27 percent of 2023's lines of code,
  6 percent of 2024's, 6 percent of 2025's). Those languages have few rules, so a
  repository full of markup has a lower issue rate for reasons unrelated to quality. That is a caveat on every per-KLOC result.
* A **bug**, **vulnerability** and **code smell** are SonarQube's three issue types; in every repository they add up to all open issues.
  SonarQube also rates each issue by its **impact** on reliability, security or maintainability; one issue can have several impacts,
  so "reliability issues" are not a subset of bugs: they include smells with a reliability impact (4,487 reliability issues
  against 1,153 bugs). Never add the two.
* **Severe share** = (blocker + critical issues) / all open issues, per repository.
* **Time to first review** = hours from opening a pull request to the first review by someone other than the author (bots and AI
  agent accounts do not count; PRs nobody reviewed have no value). **Time to merge** = hours from opening to merging, for merged
  pull requests. For a year, the table shows the median over repositories of each repository's median.

## 2. Statistical approach (Table 3, and Appendix B)

Each year has only 19 to 26 repositories and the metrics are lopsided (a few huge or very active teams), so we use tests that
rank the data instead of assuming a bell curve. Plain-language list:

| Test | Question it answers | When it applies here |
|---|---|---|
| **Median and IQR** (also mean, SD, skewness) | What is a typical repository of that year, and how spread out are they? | Every metric. The median is not dragged by one huge team; mean and SD are shown because Dr. Hui asked; skewness above 1 means a long upper tail. |
| **Kruskal–Wallis** | Do the three years differ at all? | One test per metric. It ranks all repositories together and checks whether the years' average ranks differ. |
| **Jonckheere–Terpstra** | Is there a steady trend 2023 → 2024 → 2025? | Same data, but asks for an ordered pattern; stronger than Kruskal–Wallis when change is gradual. p-value by shuffling the year labels 20,000 times. |
| **Dunn's test** | Which pairs of years differ? | After Kruskal–Wallis; it tells whether 2025 differs from both earlier years, or only 2023 from 2025, etc. |
| **Cliff's delta** | How big is the difference? | From −1 to 1: the chance that a random 2025 repository is above a random 2023 one, minus the chance it is below. 0.147 small, 0.33 medium, 0.474 large. Shown with a bootstrap 95% interval. |
| **Holm correction** | Could this be one of many chance results? | With dozens of tests a few pass p < 0.05 by luck. Holm adjusts the p-values; the 13 headline tests are corrected among themselves, the other 38 among all 51. |
| **Negative-binomial rate ratio** | Are there fewer issues *per line*, or just fewer lines? | Issue counts with the repository's KLOC as exposure. A ratio of 0.5 means half as many per thousand lines as 2023. |
| **Cochran–Armitage** | Does a yes/no property (for example "has an AI trace") rise or fall across years? | Proportions by year. |
| **Mann–Whitney U** | Do two groups differ? | Pre-2022 vs a cohort; 2023 vs 2025 within Python. |
| **Spearman correlation** | Do two measures order the repositories the same way? | Agreement between detectors, and estimates vs traces. |

**Evidence labels** (the rule is in `docs/statistics.md`): *stands out* = Holm p < 0.05 **and** |δ| ≥ 0.474; *moderate* = significant after
correction with a smaller effect, or significant on both tests before correction; *weak* = one uncorrected test only; *none*. Metrics
marked * (tier 2) were picked **because** they stood out, so the Holm correction is optimistic for them: they describe, they do not
confirm. Out of 51 metrics, 24 stand out, 9 are moderate.

**How to read Table 4 and Table 5.** Table 4: each cell is median (IQR), then mean, SD, skewness for that year. Table 5: Holm p
(is there any difference after correction), trend p, Cliff's δ with its interval (how big), "years that differ" (Dunn), and the
label. Appendix B is the same for every metric.

## 3. Headline metrics, one by one

The 11 headline metrics were chosen to cover what Dr. Hui required (tier 1: lines of code, bugs, reliability, vulnerabilities, code
smells, dead code, severe share, time to review and merge) plus three that stand out (tier 2: complexity per KLOC, pull requests per
week, multi-author pull requests). Pairs count as two tests, hence 13.

**Lines of code (ncloc) and all lines.** What: size of the repository. How: SonarQube `ncloc` / `lines` at the snapshot. Why: size drives
nearly everything else. ncloc: Medians 10,952 / 13,064 / 40,011. Holm p < 0.001, Cliff's δ (2025 vs 2023) 0.91: **stands out**. All lines: Medians 14,904 / 15,554 / 53,896. Holm p < 0.001, Cliff's δ (2025 vs 2023) 0.88: **stands out**. Dunn cannot separate 2023 from 2024; the
jump is in 2025.

**Bugs per KLOC.** What: SonarQube issues of type bug (code likely to behave wrongly) per thousand lines. Medians 1.25 / 1.19 / 0.53. Holm p 0.042, Cliff's δ (2025 vs 2023) −0.48: **stands out**.
The rate-ratio model gives 0.20 [0.11, 0.34] for 2025 vs 2023. The raw medians stay at one to a few bugs per repository in every year.

**Reliability issues per KLOC.** The impact-based count (see section 1; it is larger than bugs). Medians 3.26 / 4.19 / 1.79. Holm p 0.041, Cliff's δ (2025 vs 2023) −0.26: **moderate evidence**.

**Vulnerabilities per KLOC.** Issues of type vulnerability. The Community Build has no injection (taint) rules, so this is a lower bound.
Medians 1.25 / 1.16 / 0.14. Holm p < 0.001, Cliff's δ (2025 vs 2023) −0.67: **stands out**.

**Code smells per KLOC.** Maintainability issues. Medians 20.5 / 19.1 / 13.7. Holm p 0.22, Cliff's δ (2025 vs 2023) −0.33: **weak evidence**.

**Dead code per KLOC.** Issues from 26 SonarQube rules (unused variables, dead stores, unnecessary imports, unreachable code, unused
private members and other unused declarations) per KLOC. Medians 2.81 / 2.48 / 0.56. Holm p < 0.001, Cliff's δ (2025 vs 2023) −0.67: **stands out**. **Caveat found in the audit:** no unused-import rule is
active for Python and TypeScript has no unused-local-variable rule; unnecessary imports were 454 of
886 issues in 2023 and 56 of
406 in 2025. Without imports the fall remains
(1.62 / 1.65 /
0.47, uncorrected p = 0.001),
and vulture (Python only) agrees.

**Blocker + critical share (severe share).** Of the issues a repository has, how many are the two worst classes. Medians 8.74 / 10.4 / 23.3. Holm p < 0.001, Cliff's δ (2025 vs 2023) 0.75: **stands out**.
It is driven by two Python maintainability rules (cognitive complexity and duplicated string literals); under SonarQube 26.10 the effect
disappears, so it is stated for 26.9 only.

**Time to first review and time to merge.** First review: Medians 0.77 / 0.94 / 1.54. Holm p 0.22, Cliff's δ (2025 vs 2023) 0.28: **no difference detected**. Merge: Medians 1.32 / 3.96 / 4.50. Holm p 0.045, Cliff's δ (2025 vs 2023) 0.47: **moderate evidence**. Time to merge is significant over
the 13 headline tests (Holm) but not over all 51 (Holm 0.30), hence "moderate".

**Cyclomatic complexity per KLOC** (tier 2). Number of independent paths through the code (1 + decision points per function, summed)
per KLOC. Medians 94.1 / 131 / 167. Holm p < 0.001, Cliff's δ (2025 vs 2023) 0.98: **stands out**.

**Pull requests per week** (tier 2). PRs opened by people, per week of the repository's active period. Medians 5.09 / 6.14 / 9.45. Holm p < 0.001, Cliff's δ (2025 vs 2023) 0.69: **stands out**.

**Multi-author pull requests %** (tier 2). Share of PRs whose commits come from more than one person. Medians 34.7 / 19.8 / 13.8. Holm p < 0.001, Cliff's δ (2025 vs 2023) −0.79: **stands out**.

## 4. Reading the results sections

* *Size* (Table 2, Figure 1): the median 2025 repository has 40,011 lines of code; Appendix C lists lines per
  repository by pseudonymous code (R25-07 = 2025, repository 7).
* *Bugs, reliability, security, issues, smells* (Tables 6 and 7, Figure 3): Table 6 is the rate-ratio model; Table 7 splits issues
  by type × severity and by quality × impact. The severe-share rise is explained by two rules, and 2025 has more Python, so it is partly
  a language effect.
* *Dead code*, *Complexity*, *Time to review and merge* (Figure 4), *Team process*: as in section 3.
* *Tech stack and language confound* (Figures 5, 6; Tables 8, 9): by 2025 every repository contains Python and most share one stack
  (React, FastAPI, pytest, Docker). Year and language are almost the same variable, so we cannot separate them statistically; Table 9
  compares only the Python repositories of 2023 (5) and 2025 (19): bugs, vulnerabilities and complexity still differ there, smells and
  dead code differ less.

## 5. Comparison with pre-2022 public repositories (new)

**What.** The grader asked to extend the analysis to code from before AI. We scanned 47 public student-style repositories (created
2018–2021, last pushed before June 2022) with the same SonarQube settings and computed the same per-KLOC measures (`14_preai_baseline.py`,
`14b_preai_compare.py`). **How to read Table 10 and Figure 7 (pre-2022 vs cohorts):** Figure 7 draws the same medians with whiskers (IQR) and one dot per repository. the columns are medians; δ compares each cohort with the pre-2022
group (positive = cohort is higher) with a Holm p over 30 comparisons. **Findings.** The pre-2022 repositories look like 2023 and 2024
on bugs, vulnerabilities, smells and complexity; 2025 departs from them on severe share (δ 0.64)
and complexity per line. **Warning to say aloud:** the pre-2022 repositories are tiny (median 2,319 lines
vs 10,952 for 2023) and are not a cohort; differences mix time, course, size and language.


## 6. The AI part, in one page

**What the supervisor asked.** Find external tools with an established accuracy, cross-reference them, decide whether to adopt them,
and code our own; put strong emphasis on the AI code. And the user's extra requirements: the detector must work on our 2023–2025
repositories and on public repositories, be compared with the existing detectors on the same data, and be checked for bias towards our
repositories.

**What we built.** BinoDroid, a detector that scores one function. It is *not* a new algorithm: it re-parameterises the existing
ensemble, reading more inputs from Binoculars and from DroidDetect and learning how to weigh them on our benchmark. It was compared
with nine other scorers on the same splits.

**The gate.** Before looking at any result we fixed a pass/fail test for using a detector's year estimates: (1) AUROC 95% CI lower
bound > 0.75 on the held-out benchmark test split; (2) at least half of AI functions caught when 5% of human functions are flagged;
(3) on our own repositories, code from AI-traced commits scores above the other code of the same repositories (AUROC CI lower bound
> 0.6). **BinoDroid did not pass the gate**: criterion 1, AUROC lower bound 0.87 (pass);
criterion 2, detected at 5% false positives 0.70 (pass); criterion 3, AI-traced AUROC
0.38 with lower bound 0.15 (fail). Estimates are therefore labelled **unvalidated (gate failed)**.

**Traces, the only direct evidence.** 53 commits in 12 repositories declare AI authorship (co-author trailer, agent account,
explicit "generated with" line), all in 2025; repositories with any AI signal: 0 of 22 in 2023,
2 of 26 in 2024, 13 of 20 in 2025. Traces are a **lower bound**: autocomplete,
chat and pasted code leave none.

## 7. How the AI pieces work

**Traces (`ai_signals.csv`).** A commit counts if its message has a co-author trailer naming Copilot/Claude/Codex/Cursor/OpenAI/ChatGPT/Gemini,
its author is an AI agent account, or a line starts with "generated/written/fixed with/by/using <tool>". Branches named copilot/, codex/,
claude/ or cursor/, agent config files and AI reviewers are counted as signals but not as traced commits. Product features that use an LLM
(a chatbot) do not count.

**Existing detectors (Table 11).** *Text* detectors (GPTZero and similar) are at chance on code, so not used. *GPTSniffer* is a fine-tuned
classifier; its recipe was not run. *DetectCodeGPT* needs about 21 passes per function; not run. *Fast-DetectGPT*, *Binoculars*,
log-likelihood/log-rank/entropy are **zero-shot**: no training, they turn a language model's token probabilities into one score (AI code
tends to be less surprising). *DroidDetect* is a **trained** model (ModernBERT, 1M+ samples, 43 generators) that we use as released.
*Stylometry* is a gradient-boosted model on style features (comment ratio, identifier length, line length…), trained on our benchmark.
Cross-reference: Suh et al. found every detector falls to about 50% accuracy on data unlike its training data, so published accuracy is only a
reason to try a detector; accuracy must be measured on code like ours. That is what the benchmark is for.

**The benchmark.** *Human* functions come from 47 public student-style repositories created 2018–2021 (so not from our course),
keeping only functions whose every line was last changed before 21 June 2022 (GitHub Copilot general availability; `git blame`). For each
human function, a **local** model (Qwen2.5-Coder-7B or Llama-3.2-3B, both 4-bit) writes a counterpart one of three ways: *reimplement* from
the signature and docstring, *complete* from the first quarter, or *refine* the human code. Student code never goes to a remote service; the
generator code refuses any non-local address. Units are whole functions (Python by `ast`; JavaScript and TypeScript by tree-sitter). The split is
60/20/20 **by repository** (so a repository's style never sits on both sides), and a human function and its counterpart stay together:
436 / 146 / 145 pairs, 25 / 12 / 10 repositories. The test split has
48 Python pairs from only 4 repositories, 46 JavaScript and 51 TypeScript.

**The leak check, and why it matters.** A detector can look accurate because human and AI examples differ in *shape* rather than in
being AI: length, bracket balance, how the last line ends, first-line indentation. v1 cut non-Python human code into 40-line windows
while AI replies were complete code. We train a shape-only classifier (no language model, no style) and require it to be at chance on
the test split (AUROC ≤ 0.55; **this limit was set after the first failure, not before**). On whole functions it reached
0.72, so the benchmark failed the check. The repair was **shape matching**: a cross-fitted shape model scores every
function, and a human/AI pair is kept only if the two scores are within 0.3 (chosen after trying 0.5, which left 0.62, and 0.4, which left 0.56; 0.3 gave
0.53; it uses shapes and labels only, never a detector score). 727 of 1032 pairs survive and the
final shape-only AUROC on the test split is 0.53 (pass). **Cost:** the kept AI functions are those whose shape resembles the
human one, so the benchmark is a harder, narrower sample of AI output than all generator output.

**BinoDroid in plain words.** For each function we compute (a) from Binoculars' two Qwen2.5-Coder-1.5B models: how surprised each model is by the code
(log-perplexity), how much the two models disagree (cross-perplexity), their ratio (the Binoculars statistic), the mean uncertainty of the model's
guesses (entropy), how much the per-token surprise varies, and how many tokens were the model's first guess; (b) from DroidDetect: its log-odds
for "AI", and a 32-number summary (PCA) of its internal representation of the code. A logistic regression turns these into one probability.
**Why logistic regression:** few training rows (about 872), correlated inputs, and we want to say what it does. The settings (how many
PCA components, how strongly to regularise) were picked by 5-fold cross-validation **inside the training split with whole repositories held out**;
the test split was not touched. Choice: 32 components and C = 10, both at the edge of
the grid we fixed in advance (we did not widen it afterwards).

**Style features and the 0.03 rule.** Before scoring the test split we froze this rule: add 15 generic style features (comment ratio, identifier
statistics, line lengths…) only if they raise grouped-CV AUROC by at least 0.03 *and* do not lower AUROC on real agent code (AIDev). CV AUROC was
0.889 without and 0.885 with them (AIDev 0.78
vs 0.70), so **style features stay out**. The weights in the table (`binodroid_weights.csv`) are not
interpretable one by one: the inputs are strongly correlated (log-perplexity, cross-perplexity and entropy move together).

**Honest description.** Say "a stacked detector built from Binoculars-derived and DroidDetect-derived inputs, with our own extraction code, selection
procedure and benchmark", not "a new detection method".

**The comparison (Tables 14 and 15, Figure 8).** All detectors are scored on the same test functions; thresholds are set on the validation humans so that
5% of them are flagged. AUROC = the chance that a random AI function scores higher than a random human one (0.5 guessing, 1 perfect). "Detected at 5% FP"
= share of AI functions caught at that threshold. Intervals resample **repositories**, so they are wide: the test split has 10 repositories.

**What each comparison row shows.** BinoDroid benchmark AUROC 0.90 [0.87, 0.93], detected at 5% FP 70%. Python-only
(whole functions, the cleanest number): 0.90 [0.83, 0.94], from only 4 test repositories.

## 8. Supplementary checks (not gating)

Defined in `docs/ai_detection.md` *before* scoring. They are shown next to the gate and **can never turn a failure into a pass**.

* **SC1 traced vs rest, by repository.** On our repositories, do the 27 AI-traced function units rank above the other units of the
  same repositories? AUROC 0.38 [0.15, 0.48] from 27 traced units in 4 repositories. This is
  criterion 3. With so few units and repositories the interval is wide; it is **underpowered**, which is why it is reported with the per-repository
  AUROCs (0.05, 0.24, 0.41, 0.63).
* **SC2 labelled public AUROC.** AIDev agent code against the disjoint human control: AUROC 0.83, 53% caught at 5% FP. Public functions from commits that declare AI authorship (591 functions, 27 repositories): AUROC 0.82, 43% caught.
* **SC3 known-human false-positive rate.** Per repository and per language on the 47 pre-2022 repositories (in-distribution because the benchmark used
  them) and on 18 new repositories the benchmark never saw (out-of-sample).
* **SC4 control false-positive rate.** On 747 human functions disjoint from the benchmark: 1.7% flagged.
* **SC5 per generator.** BinoDroid AUROC for counterparts from Llama-3.2-3B 0.87, Qwen2.5-Coder-7B 0.93. Binoculars uses a Qwen model, so
  Qwen counterparts may look easier to it than a Claude, Cursor or Copilot rewrite would; this is a limitation.
* **SC6 Python only.** 0.90 [0.83, 0.94], detected at 5% FP 71%.

## 9. Process evidence next to the traces (Layer 3)

Not detector inputs. Inside the 9 repositories that have AI-traced pull requests, traced pull requests (19) are much larger than the others
(median 1,644 vs 178 lines changed; larger in 9 of
9 repositories) with similar time to first review and time to merge. Their commit messages are about three times longer
once the trace text itself is removed. By year, commits get bigger (median lines changed per commit 22.0 →
42.8 → 46.2), Python docstrings appear in 2025 and Python function complexity
rises (2.00 → 4.00). Read all of this as "consistent with", never as proof: team,
stack and course guidance changed at the same time, and these p-values are uncorrected.

## 10. Estimates and the bias check

**How an estimate is made.** BinoDroid flags a function above its 5%-false-positive threshold (set on validation humans). The flagged share of *lines* is
corrected for the detector's misses and false alarms with the Rogan–Gladen formula, using BinoDroid's rates measured on the test split
(TPR 60%, FPR 3.4%); the interval resamples **repositories** and includes uncertainty in those rates. Status:
**unvalidated (gate failed)**. Corrected share by year: 2023: 16.2% [4.5, 27.6], 2024: 51.0% [37.6, 64.3], 2025: 15.1% [4.5, 24.1], external pre-2022: 0.0% [0.0, 0.0].
Repository-level shares: Jonckheere–Terpstra p = 0.43, Kruskal–Wallis p < 0.001; Spearman correlation with traced commits
−0.29 (p = 0.019; the wrong sign for a detector that follows the traces).

**Bias check (`17_bias_check.py`, Figure 9).** BinoDroid is built on public pre-2022 code. If it flagged student code from 2023 far more than public human code of
the same language, that would show a course-style bias. The figure compares flag rates per language for public pre-2022 repositories (in-distribution, control, new),
the three student years and public AI code. 2023 is not a clean human baseline (it started after ChatGPT), so a higher rate is an indicator, not proof.
**Result:** over all languages 2.3% of new public human functions are flagged, against
11.3%, 25.0% and 8.1% of student functions in 2023, 2024 and 2025, and
23.0% of public AI-trace functions. So student code is flagged more than public human code, and 2024 as much as public AI code
although 2024 has no traced commit. Two checks (starter-template functions shared between repositories; function length) did not explain it. Possible readings: a bias towards
course style, or AI use we cannot see. The data cannot tell them apart; say exactly that.

## 11. How to read the AI tables and figures

* **Table 11 (existing detectors).** Published accuracy and independent checks, with what we did with each. Published numbers are on the authors' own data.
* **Table 12 (BinoDroid inputs).** What goes into the model. **Table 13 (data sets).** Every set, its size and what it is used for; the gate uses only the benchmark
  test split (criteria 1, 2) and the AI-traced student functions (criterion 3).
* **Table 14 (benchmark test split).** One row per detector: AUROC with a 95% interval, share of AI functions caught at 1% and 5% false positives, F1, and AUROC per
  language. Compare rows, not decimals: the intervals resample only 10 repositories.
* **Table 15 (the gate).** The three criteria with their thresholds in the header; "Fail (3)" lists which criteria failed. Read the last column first.
* **Figure 8.** Same detectors on three checks (benchmark, AIDev, AI-traced student code). Filled dots pass the gate for that check. The orange line is the threshold.
* **Table 16 (supplementary).** SC1–SC6 for BinoDroid and three comparators. Brackets are 95% intervals; blank interval = fewer than 30 positives.
* **Figure 9 (bias check).** Bars = share of functions BinoDroid flags, per language. Grey = public human code (should be low, near the 5% target); blue/orange/green = student
  2023/2024/2025; purple = public AI code (should be high). Student bars above the grey ones are the concern.
* **Table 17 (process evidence).** Traced vs untraced pull requests and commits inside repositories that have traces; last column = in how many of those repositories traced is higher.
* **Table 18 and Figure 10 (estimates).** Flagged share of lines, corrected share with interval, status. With a failed gate, treat as exploratory.

## 12. What failed, what was not done, what is still open

* **Gate failed (criterion 3).** BinoDroid is not validated for year estimates. No other detector passes either.
* **Bias indicator.** Student code is flagged more often than public human code in every language and year; 2024 is flagged as often as public AI code although it has no traced
  commit. The cause was not found (starter-template code and function length do not explain it).
* **Benchmark.** The first version leaked shape (AUROC 0.70 on JS/TS from brace balance); the repair needed shape matching and the test split has only 10 repositories (4 with Python).
* **Generators.** Two small local models, far from Claude/Cursor/Copilot; the Qwen family overlaps Binoculars (Qwen counterparts are easier: 0.93 vs 0.87).
* **Not run:** DetectCodeGPT, UniXcoder fine-tune, by-year public repositories.
* **Scope:** only Python, JavaScript and TypeScript functions are scored (C#, Java and code outside functions are not).
* **Metric audit corrections:** per-KLOC denominator includes markup; dead-code rules cover languages unequally; comments per PR include bot comments; docs on Holm and comment density fixed.
* **Left for the user:** upload the PDF to Canvas; send the draft message to Anubhav if you want to (not sent).

## 13. Likely questions, short answers

* **Did the detector work?** It did not pass the gate, and the report says so with the numbers. It separates model-written from human functions on the
  held-out benchmark (AUROC 0.90 [0.87, 0.93]) and ranks real public AI code above human code (AUROC 0.83 on AIDev, 0.82 on public
  AI-trace functions), but the gate also needs AI-traced *student* code to rank above other student code, and it does not (AUROC 0.38).
* **Why is criterion 3 so hard?** Only 27 AI-traced function units in 4 repositories exist in the scored sample; a repository-level interval on that is very wide.
* **Is BinoDroid new?** No. It is a stacked detector with our own extraction, selection and benchmark; say that.
* **Why not use Claude/GPT to make the AI side?** Student and public code must not leave the machine; the generator provider refuses non-local addresses. The local models are far
  from the tools students use; that is a stated limitation.
* **Why shape matching?** Without it a classifier that sees no code content at all reached AUROC 0.72.
* **Is the AI share rising?** We cannot say: the estimates are unvalidated, and the traces (a lower bound) are the only direct evidence: 53 traced commits, all in 2025.
* **Did the pre-2022 comparison change the conclusions?** The pre-2022 repositories look like 2023 and 2024; 2025 departs from them on severe share and complexity per line. They are tiny and not a cohort.
* **What was not done?** DetectCodeGPT and an end-to-end UniXcoder fine-tune; by-year public repositories; a validated detector on agent-written student code (none exists to test on).

## 14. Where things are

`scripts/ai_detect/binodroid.py` (model), `scripts/10c_binodroid.py` (fit/score), `scripts/10_ai_detect.py` (units, benchmark, score, validate, estimate), `docs/ai_detection.md`
(frozen design), `tests/test_binodroid.py`; results in `results/ai_*.csv`, `results/binodroid_*.csv`, `results/preai_*.csv`, `results/layer3_*.csv`; the metric audit is
`METRIC_DEFINITIONS_AUDIT.md`.

## 15. Glossary

* **AUROC** – chance that a random AI function scores above a random human one; 0.5 = guessing, 1 = perfect. **ROC** – the curve of AI caught vs humans wrongly flagged as the threshold moves.
* **TPR / FPR** – share of AI functions caught / share of human functions wrongly flagged at a threshold. "Detected at 5% FP" = TPR when FPR is 5%.
* **Zero-shot detector** – no training; turns a language model's token probabilities into a score. **Trained detector** – a classifier fitted on labelled code.
* **Benchmark** – human functions from before Copilot plus model-written counterparts. **Leak check** – a shape-only classifier must be at chance. **Shape matching** – keep only pairs with similar shape.
* **Gate** – the three pass/fail criteria fixed before results. **Supplementary check** – extra evidence reported next to the gate that can never change it.
* **Rogan–Gladen** – corrects a flagged share for the detector's misses and false alarms: (flagged − FPR) / (TPR − FPR).
* **Repository bootstrap** – resample whole repositories to get an interval, because functions from one repository are not independent.
* **Holm** – multiple-testing correction. **Cliff's δ** – effect size from −1 to 1. **IQR** – 25th to 75th percentile. **Skewness** – lopsidedness of a distribution.
* **ncloc / KLOC** – lines of code (non-blank, non-comment) / thousand of them. **MQR** – SonarQube's quality-impact model. **Trace** – a commit that declares AI authorship.
