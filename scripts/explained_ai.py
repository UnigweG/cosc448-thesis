"""The AI part of REPORT_EXPLAINED.md (imported by 19_build_explained.py)."""
import pandas as pd

from report.numbers import delta, num, pct, pe, pval


def f2(x):
    return f"{x:.2f}"


def ci(det, subset, N):
    return f"{N.det(det, subset, 'auroc'):.2f} [{N.det(det, subset, 'auroc_lo'):.2f}, {N.det(det, subset, 'auroc_hi'):.2f}]"


def part_ai(N, C):
    g = N.gate
    bd = "binodroid"
    cand = N.cand
    passed = bool(cand["passed_gate"])
    leak0, leak1 = N.leak.iloc[0], N.leak.iloc[1]
    des = N.design.set_index("variant")
    sup = N.supp
    sy = N.share_year
    tr = N.share_traces
    ai = N.ai_signals
    traced = int(ai.ai_traced_commits.sum())
    n_rep = int((ai.ai_traced_commits > 0).sum())
    pr = N.props.loc["Any AI trace"]
    fp_ctrl = N.det(bd, "external human control (false-positive rate)", "fpr")
    sc1 = sup[(sup.check == "SC1") & (sup.detector == bd)].iloc[0]
    sc2a = sup[(sup.check == "SC2") & (sup.detector == bd) & sup.subset.str.contains("AIDev")].iloc[0]
    sc2p = sup[(sup.check == "SC2") & (sup.detector == bd) & sup.subset.str.contains("trace-labelled")]
    sc6 = sup[(sup.check == "SC6") & (sup.detector == bd)].iloc[0]
    sc5 = sup[(sup.check == "SC5") & (sup.detector == bd)]
    gen = {r.subset.replace("generator=local:mlx-community/", "").replace("-Instruct-4bit", ""): r for r in sc5.itertuples()}
    verdict = "**passed**" if passed else "**did not pass**"
    return f"""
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
> 0.6). **BinoDroid {verdict} the gate**: criterion 1 {f2(g.loc[bd, 'auroc_lo'])} ({'pass' if g.loc[bd, 'auroc_lo_ok'] else 'fail'}),
criterion 2 {f2(g.loc[bd, 'tpr_at_5pct_fpr'])} ({'pass' if g.loc[bd, 'tpr_ok'] else 'fail'}), criterion 3 {f2(g.loc[bd, 'traced_auroc_lo'])}
({'pass' if g.loc[bd, 'traced_ok'] else 'fail'}). Estimates are therefore labelled **{'validated' if passed else 'unvalidated (gate failed)'}**.

**Traces, the only direct evidence.** {traced} commits in {n_rep} repositories declare AI authorship (co-author trailer, agent account,
explicit "generated with" line), all in 2025; repositories with any AI signal: {int(pr.count_2023)} of {int(pr.n_2023)} in 2023,
{int(pr.count_2024)} of {int(pr.n_2024)} in 2024, {int(pr.count_2025)} of {int(pr.n_2025)} in 2025. Traces are a **lower bound**: autocomplete,
chat and pasted code leave none.

## 7. How the AI pieces work

**Traces (`ai_signals.csv`).** A commit counts if its message has a co-author trailer naming Copilot/Claude/Codex/Cursor/OpenAI/ChatGPT/Gemini,
its author is an AI agent account, or a line starts with "generated/written/fixed with/by/using <tool>". Branches named copilot/, codex/,
claude/ or cursor/, agent config files and AI reviewers are counted as signals but not as traced commits. Product features that use an LLM
(a chatbot) do not count.

**Existing detectors (Table 10).** *Text* detectors (GPTZero and similar) are at chance on code, so not used. *GPTSniffer* is a fine-tuned
classifier; its recipe was not run. *DetectCodeGPT* needs about 21 passes per function; not run. *Fast-DetectGPT*, *Binoculars*,
log-likelihood/log-rank/entropy are **zero-shot**: no training, they turn a language model's token probabilities into one score (AI code
tends to be less surprising). *DroidDetect* is a **trained** model (ModernBERT, 1M+ samples, 43 generators) that we use as released.
*Stylometry* is a gradient-boosted model on style features (comment ratio, identifier length, line length…), trained on our benchmark.
Cross-reference: Suh et al. found every detector falls to about 50% accuracy on data unlike its training data, so published accuracy is only a
reason to try a detector; accuracy must be measured on code like ours. That is what the benchmark is for.

**The benchmark.** *Human* functions come from {C['bench_repos']} public student-style repositories created 2018–2021 (so not from our course),
keeping only functions whose every line was last changed before 21 June 2022 (GitHub Copilot general availability; `git blame`). For each
human function, a **local** model (Qwen2.5-Coder-7B or Llama-3.2-3B, both 4-bit) writes a counterpart one of three ways: *reimplement* from
the signature and docstring, *complete* from the first quarter, or *refine* the human code. Student code never goes to a remote service; the
generator code refuses any non-local address. Units are whole functions (Python by `ast`; JavaScript and TypeScript by tree-sitter). The split is
60/20/20 **by repository** (so a repository's style never sits on both sides), and a human function and its counterpart stay together:
{C['train']} / {C['val']} / {C['test']} pairs, {C['repos_train']} / {C['repos_val']} / {C['repos_test']} repositories. The test split has
{C['test_py']} Python pairs from only {C['test_py_repos']} repositories, {C['test_js']} JavaScript and {C['test_ts']} TypeScript.

**The leak check, and why it matters.** A detector can look accurate because human and AI examples differ in *shape* rather than in
being AI: length, bracket balance, how the last line ends, first-line indentation. v1 cut non-Python human code into 40-line windows
while AI replies were complete code. We train a shape-only classifier (no language model, no style) and require it to be at chance on
the test split (AUROC ≤ 0.55; **this limit was set after the first failure, not before**). On whole functions it reached
{leak0.test_auroc:.2f}, so the benchmark failed the check. The repair was **shape matching**: a cross-fitted shape model scores every
function, and a human/AI pair is kept only if the two scores are within 0.3 (chosen after trying 0.5, which left 0.62, and 0.4, which left 0.56; 0.3 gave
0.53; it uses shapes and labels only, never a detector score). {int(leak1.pairs_after)} of {int(leak1.pairs_before)} pairs survive and the
final shape-only AUROC on the test split is {leak1.test_auroc:.2f} (pass). **Cost:** the kept AI functions are those whose shape resembles the
human one, so the benchmark is a harder, narrower sample of AI output than all generator output.

**BinoDroid in plain words.** For each function we compute (a) from Binoculars' two Qwen2.5-Coder-1.5B models: how surprised each model is by the code
(log-perplexity), how much the two models disagree (cross-perplexity), their ratio (the Binoculars statistic), the mean uncertainty of the model's
guesses (entropy), how much the per-token surprise varies, and how many tokens were the model's first guess; (b) from DroidDetect: its log-odds
for "AI", and a 32-number summary (PCA) of its internal representation of the code. A logistic regression turns these into one probability.
**Why logistic regression:** few training rows (about {2 * C['train']}), correlated inputs, and we want to say what it does. The settings (how many
PCA components, how strongly to regularise) were picked by 5-fold cross-validation **inside the training split with whole repositories held out**;
the test split was not touched. Choice: {int(des.loc['LM + Droid', 'n_pca'])} components and C = {des.loc['LM + Droid', 'C']:g}, both at the edge of
the grid we fixed in advance (we did not widen it afterwards).

**Style features and the 0.03 rule.** Before scoring the test split we froze this rule: add 15 generic style features (comment ratio, identifier
statistics, line lengths…) only if they raise grouped-CV AUROC by at least 0.03 *and* do not lower AUROC on real agent code (AIDev). CV AUROC was
{des.loc['LM + Droid', 'cv_auroc']:.3f} without and {des.loc['LM + Droid + style', 'cv_auroc']:.3f} with them (AIDev {des.loc['LM + Droid', 'aidev_auroc']:.2f}
vs {des.loc['LM + Droid + style', 'aidev_auroc']:.2f}), so **style features stay out**. The weights in the table (`binodroid_weights.csv`) are not
interpretable one by one: the inputs are strongly correlated (log-perplexity, cross-perplexity and entropy move together).

**Honest description.** Say "a stacked detector built from Binoculars-derived and DroidDetect-derived inputs, with our own extraction code, selection
procedure and benchmark", not "a new detection method".

**The comparison (Tables 12 and 13, Figure 8).** All detectors are scored on the same test functions; thresholds are set on the validation humans so that
5% of them are flagged. AUROC = the chance that a random AI function scores higher than a random human one (0.5 guessing, 1 perfect). "Detected at 5% FP"
= share of AI functions caught at that threshold. Intervals resample **repositories**, so they are wide: the test split has {C['repos_test']} repositories.

**What each comparison row shows.** BinoDroid benchmark AUROC {ci(bd, 'all', N)}, detected at 5% FP {pct(g.loc[bd, 'tpr_at_5pct_fpr'], 0)}%. Python-only
(whole functions, the cleanest number): {ci(bd, 'lang=python', N)}, from only {C['test_py_repos']} test repositories.

## 8. Supplementary checks (not gating)

Defined in `docs/ai_detection.md` *before* scoring. They are shown next to the gate and **can never turn a failure into a pass**.

* **SC1 traced vs rest, by repository.** On our repositories, do the {C['traced_in_sample']} AI-traced function units rank above the other units of the
  same repositories? AUROC {sc1.auroc:.2f} [{sc1.lo:.2f}, {sc1.hi:.2f}] from {int(sc1.n_pos)} traced units in {int(sc1.n_repos)} repositories. This is
  criterion 3. With so few units and repositories the interval is wide; it is **underpowered**, which is why it is reported with the per-repository
  AUROCs ({sc1.note.replace('per-repository AUROC: ', '').replace('; underpowered', '')}).
* **SC2 labelled public AUROC.** AIDev agent code against the disjoint human control: AUROC {sc2a.auroc:.2f}, {pct(sc2a.tpr, 0)}% caught at 5% FP. {(
    f"Public functions from commits that declare AI authorship ({int(sc2p.iloc[0].n_pos)} functions, {int(sc2p.iloc[0].n_repos)} repositories): AUROC {sc2p.iloc[0].auroc:.2f}, {pct(sc2p.iloc[0].tpr, 0)}% caught." if len(sc2p) else "")}
* **SC3 known-human false-positive rate.** Per repository and per language on the 47 pre-2022 repositories (in-distribution because the benchmark used
  them) and on {C['oos_repos']} new repositories the benchmark never saw (out-of-sample).
* **SC4 control false-positive rate.** On {C['control']} human functions disjoint from the benchmark: {pct(fp_ctrl, 1)}% flagged.
* **SC5 per generator.** BinoDroid AUROC for counterparts from {', '.join(f"{k} {v.auroc:.2f}" for k, v in gen.items())}. Binoculars uses a Qwen model, so
  Qwen counterparts may look easier to it than a Claude, Cursor or Copilot rewrite would; this is a limitation.
* **SC6 Python only.** {sc6.auroc:.2f} [{sc6.lo:.2f}, {sc6.hi:.2f}], detected at 5% FP {pct(sc6.tpr, 0)}%.

## 9. Process evidence next to the traces (Layer 3)

Not detector inputs. Inside the {int(N.l3_prs.loc['size', 'repos_with_both'])} repositories that have AI-traced pull requests, traced pull requests ({int(N.l3_prs.loc['size', 'n_traced'])}) are much larger than the others
(median {num(N.l3_prs.loc['size', 'median_traced'])} vs {num(N.l3_prs.loc['size', 'median_untraced'])} lines changed; larger in {int(N.l3_prs.loc['size', 'repos_traced_higher'])} of
{int(N.l3_prs.loc['size', 'repos_with_both'])} repositories) with similar time to first review and time to merge. Their commit messages are about three times longer
once the trace text itself is removed. By year, commits get bigger (median lines changed per commit {num(N.l3_year_commits.loc['lines_per_commit', 'median_2023'])} →
{num(N.l3_year_commits.loc['lines_per_commit', 'median_2024'])} → {num(N.l3_year_commits.loc['lines_per_commit', 'median_2025'])}), Python docstrings appear in 2025 and Python function complexity
rises ({num(N.l3_year_code.loc['py_function_cc', 'median_2023'])} → {num(N.l3_year_code.loc['py_function_cc', 'median_2025'])}). Read all of this as "consistent with", never as proof: team,
stack and course guidance changed at the same time, and these p-values are uncorrected.

## 10. Estimates and the bias check

**How an estimate is made.** BinoDroid flags a function above its 5%-false-positive threshold (set on validation humans). The flagged share of *lines* is
corrected for the detector's misses and false alarms with the Rogan–Gladen formula, using BinoDroid's rates measured on the test split
(TPR {pct(cand['tpr'], 0)}%, FPR {pct(cand['fpr'], 1)}%); the interval resamples **repositories** and includes uncertainty in those rates. Status:
**{'validated' if passed else 'unvalidated (gate failed)'}**. Corrected share by year: {', '.join(f"{r.cohort_year}: {pct(r.ai_share, 1)}% [{pct(r.lo, 1)}, {pct(r.hi, 1)}]" for r in sy.itertuples())}.
Repository-level shares: Jonckheere–Terpstra {pe(N.share_tests.jt_p)}, Kruskal–Wallis {pe(N.share_tests.kw_p)}; Spearman correlation with traced commits
{tr.spearman_share_vs_traced_commits:.2f} ({pe(tr.p)}).

**Bias check (`17_bias_check.py`, Figure 11).** BinoDroid is built on public pre-2022 code. If it flagged student code from 2023 far more than public human code of
the same language, that would show a course-style bias. The figure compares flag rates per language for public pre-2022 repositories (in-distribution, control, new),
the three student years and public AI code. 2023 is not a clean human baseline (it started after ChatGPT), so a higher rate is an indicator, not proof.

## 11. Likely questions, short answers

* **Did the detector work?** {'It passed the gate.' if passed else 'No: it did not pass the gate, and the report says so with the numbers.'} It separates AI from human on the held-out benchmark
  (AUROC {ci(bd, 'all', N)}) but the gate also needs {'' if g.loc[bd, 'tpr_ok'] and g.loc[bd, 'traced_ok'] else 'the other two criteria; see the table. '}
* **Why is criterion 3 so hard?** Only {C['traced_in_sample']} AI-traced function units in {C['traced_sample_repos']} repositories exist in the scored sample; a repository-level interval on that is very wide.
* **Is BinoDroid new?** No. It is a stacked detector with our own extraction, selection and benchmark; say that.
* **Why not use Claude/GPT to make the AI side?** Student and public code must not leave the machine; the generator provider refuses non-local addresses. The local models are far
  from the tools students use; that is a stated limitation.
* **Why shape matching?** Without it a classifier that sees no code content at all reached AUROC {leak0.test_auroc:.2f}.
* **Is the AI share rising?** {'Validated estimate: see the table.' if passed else 'We cannot say: the estimates are unvalidated, and the traces (a lower bound) are the only direct evidence: ' + f"{traced} traced commits, all in 2025."}
* **Did the pre-2022 comparison change the conclusions?** The pre-2022 repositories look like 2023 and 2024; 2025 departs from them on severe share and complexity per line. They are tiny and not a cohort.
* **What was not done?** DetectCodeGPT and an end-to-end UniXcoder fine-tune; by-year public repositories; a validated detector on agent-written student code (none exists to test on).

## 12. Where things are

`scripts/ai_detect/binodroid.py` (model), `scripts/10c_binodroid.py` (fit/score), `scripts/10_ai_detect.py` (units, benchmark, score, validate, estimate), `docs/ai_detection.md`
(frozen design), `tests/test_binodroid.py`; results in `results/ai_*.csv`, `results/binodroid_*.csv`, `results/preai_*.csv`, `results/layer3_*.csv`; the metric audit is
`METRIC_DEFINITIONS_AUDIT.md`.

## 13. Glossary

AUROC, ROC, TPR/FPR, zero-shot, trained detector, benchmark, leak check, shape matching, gate, Rogan–Gladen, repository bootstrap, Holm, Cliff's δ, IQR, skewness, ncloc, KLOC, MQR, trace: see Appendix A of the report; each is defined once there.
"""
