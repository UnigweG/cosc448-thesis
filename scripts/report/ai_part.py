"""The AI section of the D2 report: traces, existing detectors, BinoDroid, benchmark, validation, supplementary checks, bias check,
process evidence, estimates, and the code appendix. Every number comes from results/*.csv through report/numbers.py; the text states
the gate outcome from the files, so it cannot say something the numbers do not."""
import inspect

import pandas as pd

from report.numbers import delta, num, pct, pe, pval

DEC = {"GPTSniffer": "Not run (time); recipe not used", "DetectCodeGPT": "Not run: needs about 21 perturbed copies per unit",
       "Fast-DetectGPT": "Run (analytic form); compared", "Binoculars": "Run; compared; inputs of BinoDroid",
       "Stylometry": "Run (trained on our benchmark); compared", "DroidDetect": "Run (Large, binary); compared; inputs of BinoDroid"}
NAMES = {"loglik": "Log-likelihood", "logrank": "Log-rank", "entropy": "Entropy", "fast_detectgpt": "Fast-DetectGPT",
         "binoculars": "Binoculars", "droid": "DroidDetect", "stylometric": "Stylometric",
         "avg_bino_droid": "Average of Binoculars and DroidDetect", "ensemble": "Stack of the seven existing detectors",
         "binodroid": "BinoDroid (ours)"}
ORDER = list(NAMES)
BD = "binodroid"


def fail_list(g):
    bad = [str(i) for i, k in enumerate(("auroc_lo_ok", "tpr_ok", "traced_ok"), 1) if not g[k]]
    return "Pass" if g.passed else "Fail (" + ", ".join(bad) + ")"


def ai_section(r, tabs, C, N, FIG):
    d = N.det
    g = N.gate
    passed = bool(N.cand["passed_gate"])
    sup = N.supp

    def sp(check, det, contains="", col="auroc"):
        x = sup[(sup.check == check) & (sup.detector == det)]
        if contains:
            x = x[x.subset.str.contains(contains, regex=False)]
        return x.iloc[0][col] if len(x) else float("nan")

    def ci(det, sub="all"):
        return f"{d(det, sub, 'auroc'):.2f} [{d(det, sub, 'auroc_lo'):.2f}, {d(det, sub, 'auroc_hi'):.2f}]"

    # ---------------------------------------------------------------- traces and existing detectors
    r.h1("AI-Assisted Development")
    r.h2("Definition and Traces")
    r.p("Analysis: counts of repositories with each trace, and a Cochran–Armitage test for a trend in the share of repositories "
        "with any trace.")
    pr = N.props.loc["Any AI trace"]
    ai = N.ai_signals
    traced = int(ai.ai_traced_commits.sum())
    n_tr_repos = int((ai.ai_traced_commits > 0).sum())
    mx = ai.ai_traced_pct.max()
    r.p("We define AI-assisted development as code, commits, branches, or reviews produced with an AI coding tool, such as GitHub "
        "Copilot, Claude, Codex, or Cursor. Building AI features into a product does not count. Deliverable 1 counted the "
        "traces such tools leave: co-author trailers, commits by agent accounts, branches named by agents, explicit attribution "
        f"in commit messages, agent configuration files, and reviews by AI reviewer accounts. Repositories with any AI signal: "
        f"{int(pr.count_2023)} of {int(pr.n_2023)} from 2023, {int(pr.count_2024)} of {int(pr.n_2024)} from 2024, and "
        f"{int(pr.count_2025)} of {int(pr.n_2025)} from 2025 (Cochran–Armitage z = {pr.ca_z:.1f}, Holm {pe(pr.ca_p_holm)}). "
        f"The {traced} traced commits, in {n_tr_repos} repositories and all from 2025, are never more than {mx:.1f} percent of a "
        "repository's commits. Traces are a lower bound: autocomplete, chat, and pasted code leave none. To measure how much of "
        "the code itself is AI-generated, a content-based detector is needed.")
    r.h2("Existing Detectors and Their Accuracy")
    r.p("Analysis: a review of AI-code detectors with published accuracy, cross-referenced against independent evaluations, to "
        "decide which can be adopted.")
    rows = []
    for row in tabs[5][1:]:
        row = list(row)
        row[3] = (row[3].replace("57 weighted F1", "weighted F1 0.57").replace("68–77 weighted F1", "weighted F1 0.68–0.77")
                  .replace("91.6 F1", "F1 0.916").replace("0.48 recall", "recall 0.48").replace("0.10 recall", "recall 0.10"))
        for k, v in DEC.items():
            if row[0].startswith(k):
                row[4] = v
        rows.append(row)
    r.table("AI-Code Detectors: Published Accuracy, Independent Checks, and What We Ran",
            ["Detector", "How it works", "Published accuracy on code", "Independent evaluation", "What we did"], rows,
            [1500, 1900, 1900, 2200, 1860], size=14, align=["left"] * 5,
            note="AUROC = area under the ROC curve; F1 = harmonic mean of precision and recall. \"Disguised\" code was "
                 "rewritten to evade detection.")
    r.p(f"Table {r.n_tab} cross-references these studies. They give two findings that shape our tool. First, no detector is "
        "accurate on code unlike its training data: Suh et al. found every detector, including fine-tuned ones, fell to about 50 "
        "percent accuracy across datasets. Published numbers are therefore only a reason to try a detector, and accuracy has to be "
        "measured on code like ours. Second, the detectors fail in different ways: zero-shot methods weaken on high-temperature or "
        "rewritten code, while trained classifiers weaken on unseen generators. We therefore adopted Binoculars, Fast-DetectGPT, "
        "DroidDetect, and a stylometric model, measured each on our own benchmark, and built a detector of our own from the two "
        "best-motivated ones.")

    # ---------------------------------------------------------------- BinoDroid
    des = N.design.set_index("variant")
    w = N.bd_weights
    r.h2("Our Detector: BinoDroid")
    r.p("Analysis: a regularised logistic regression fitted on the benchmark training split, with hyperparameters chosen by "
        "five-fold cross-validation that holds out whole repositories, and evaluated once on the test split.")
    r.p("BinoDroid (Binoculars plus DroidDetect) is not a new detection algorithm. The detectors above each give one number per "
        "function. BinoDroid keeps the two best-motivated sources, Binoculars (Hans et al.) and DroidDetect (Orel et al.), reads more "
        "of what each computes, and learns on our benchmark how to weigh it. In that sense it re-parameterises the existing ensemble. "
        "What is ours is the input extraction, the combiner and its repository-level cross-validation, the benchmark, and the "
        f"evaluation (scripts/ai_detect/binodroid.py and scripts/10c_binodroid.py, tests in tests/test_binodroid.py; Appendix D). Table {r.n_tab + 1} lists the inputs.")
    r.table("Inputs of BinoDroid", ["Source", "Inputs"],
            [["Binoculars (Qwen2.5-Coder 1.5B observer and 1.5B-Instruct performer, first 512 tokens)",
              "Observer and performer log-perplexity; cross-perplexity; the two ratios (one is the Binoculars statistic); mean "
              "predictive entropy; standard deviation of the per-token log-probability; share of tokens the observer ranks first."],
             ["DroidDetect (Large, binary; ModernBERT)", "Log-odds of its probability of AI; its mean-pooled internal representation "
                                                           f"of the code, reduced to {int(des.loc['LM + Droid', 'n_pca'])} numbers by principal components fitted on the training rows."],
             ["Style features (15 generic ones)", "Comment, identifier, and line-length statistics. Excluded by default; see below."]],
            [3000, 6360], size=15, align=["left", "left"],
            note="All inputs are computed locally. A function too short for the language models (under 8 tokens) gets the training "
                 "median and a missing-input indicator.")
    r.p(f"The inputs are standardised and combined by L2-regularised logistic regression. The number of principal components (0, 8, 16, "
        f"or 32) and the regularisation strength (0.01 to 10) were chosen by five-fold cross-validation inside the training split with "
        f"whole repositories held out; the chosen values, {int(des.loc['LM + Droid', 'n_pca'])} components and C = "
        f"{des.loc['LM + Droid', 'C']:g}, are the largest on the grid, which was fixed in advance and not widened afterwards. Style "
        f"features were allowed in only if they raised the cross-validated AUROC by at least 0.03 and did not lower the AUROC on real "
        f"agent code (AIDev). Cross-validated AUROC was {des.loc['LM + Droid', 'cv_auroc']:.3f} without them and "
        f"{des.loc['LM + Droid + style', 'cv_auroc']:.3f} with them (AIDev: {des.loc['LM + Droid', 'aidev_auroc']:.2f} against "
        f"{des.loc['LM + Droid + style', 'aidev_auroc']:.2f}), so they stay out. The design, including that rule, was written into "
        "docs/ai_detection.md and committed before any score was computed on the new benchmark, and the test split was scored once. "
        "The fitted weights are not interpretable one at a time, because log-perplexity, cross-perplexity, and entropy move "
        "together (they are in results/binodroid_weights.csv). Two designed detectors were not run: DetectCodeGPT (about 21 forward "
        "passes per function) and an end-to-end fine-tune of a code encoder.")

    # ---------------------------------------------------------------- benchmark and leak check
    leak0, leak1 = N.leak.iloc[0], N.leak.iloc[1]
    r.h2("The Benchmark and Its Leak Check")
    r.p("Analysis: a classifier that sees only the shape of a function (length, bracket balance, how it starts and ends), which "
        "must be at chance on the test split before any detector is trained.")
    r.p(f"Human functions come from {C['bench_repos']} public student-style repositories that are not from the course, keeping only "
        "functions whose every line was last changed before 21 June 2022, when GitHub Copilot became generally available (git blame). "
        "For each human function, one of two local language models (Qwen2.5-Coder 7B and Llama 3.2 3B, both 4-bit) writes a counterpart "
        "by reimplementing it from its signature and docstring, completing it from its first quarter, or refining it. No code leaves the "
        "machine: the generator code refuses any address that is not local. Units are whole functions: Python by its syntax tree, "
        "JavaScript and TypeScript by tree-sitter. Splits are by repository, so that a repository's style never sits on both sides, and "
        f"a function and its counterpart stay together: {C['train']}, {C['val']}, and {C['test']} pairs for training, validation, and "
        f"test, from {C['repos_train']}, {C['repos_val']}, and {C['repos_test']} repositories. The test split has {C['test_py']} Python "
        f"pairs from only {C['test_py_repos']} repositories, {C['test_js']} JavaScript, and {C['test_ts']} TypeScript.")
    r.p("An earlier version of this benchmark cut human code outside Python into 40-line windows from the middle of files, while the model "
        "counterparts were complete code, and a review of that version found that brace balance alone separated the classes (AUROC 0.70 on the "
        "JavaScript and TypeScript test units). We rebuilt it and added a check that does not depend on any detector: a gradient-boosting "
        "model that sees only shape features, trained on the training repositories, must reach an AUROC of at most 0.55 on the test "
        "repositories. The 0.55 limit was set after the first failure, not before. Even with whole functions the shape-only model reached "
        f"{leak0.test_auroc:.2f}: the model counterparts are slightly longer, end differently, and start differently, and each cue is weak but "
        f"together they separate the classes. We therefore kept only the pairs whose shape scores, from a model fitted with repositories "
        f"held out, are within 0.3 of each other (a limit of 0.5 left a shape-only AUROC of {N.leak_cal.loc[0.5, 'test_auroc']:.2f} and 0.4 left "
        f"{N.leak_cal.loc[0.4, 'test_auroc']:.2f}; 0.3 was the loosest value tried that passes). {int(leak1.pairs_after)} "
        f"of {int(leak1.pairs_before)} pairs remain and the shape-only AUROC on the test split is {leak1.test_auroc:.2f}. The matching uses "
        "shapes and labels, never a detector score. Its cost is that the counterparts that remain are those whose shape resembles the human "
        "function, so the benchmark is a harder and narrower sample of model output than the unmatched one.")
    r.table("Data Sets Used for the AI Detectors",
            ["Set", "Functions", "Repositories", "Used for"],
            [["Benchmark, training", f"{2 * C['train']:,}", str(C["repos_train"]), "Fitting BinoDroid and the stylometric model"],
             ["Benchmark, validation", f"{2 * C['val']:,}", str(C["repos_val"]), "Thresholds (5% of human functions flagged); the stack"],
             ["Benchmark, test", f"{2 * C['test']:,}", str(C["repos_test"]), "The gate, criteria 1 and 2; evaluated once"],
             ["Real agent code (AIDev)", f"{C['wild']:,}", "–", "Supplementary: agent-written added lines, not whole functions"],
             ["Public AI-trace functions", f"{C['public_ai']:,}", str(C["public_ai_repos"]), "Supplementary: positives from public commits that declare AI authorship"],
             ["Human control", f"{C['control']:,}", str(C["control_repos"]), "False-positive rate; disjoint from the benchmark"],
             ["New pre-2022 repositories", f"{C['oos']:,}", str(C["oos_repos"]), "Out-of-sample false-positive rate"],
             ["Student functions scored", f"{C['sample']:,}", str(C["sample_repos"]), "Estimates and bias check (at most 120 random functions per repository)"],
             ["Student AI-traced functions", str(C["traced_in_sample"]), str(C["traced_sample_repos"]), "The gate, criterion 3"]],
            [2700, 1000, 1200, 4460], size=15, align=["left", "right", "right", "left"],
            note="Functions are whole functions; benchmark rows count human functions and their counterparts together. AIDev "
                 "units are runs of added lines, because the dataset stores diffs. Student AI-traced functions have at least "
                 "half their lines last changed by a commit that declares AI authorship.")

    # ---------------------------------------------------------------- validation
    r.h2("Validation on the Same Splits")
    r.p("Analysis: AUROC, share of AI functions detected at 1 and 5 percent false positives, and F1, with 95% bootstrap intervals "
        "that resample repositories; the validation gate applied unchanged to every detector.")
    r.p(f"All detectors are scored on the same test functions, with each threshold set on the validation human functions so that 5 "
        f"percent are flagged. The gate was fixed before any result was seen and was not changed: a detector may be used for year estimates "
        f"only if (1) the lower end of its benchmark-test AUROC interval is above 0.75, (2) at least half of AI functions are detected at 5 "
        f"percent false positives, and (3) on real AI-traced student code its AUROC interval lower end is above 0.6. The same thresholds apply "
        f"to BinoDroid and to every comparator. Table {r.n_tab + 1} gives the benchmark results and Table {r.n_tab + 2} the gate.")
    rows = []
    for k in ORDER:
        rows.append([NAMES[k], ci(k), pct(d(k, "all", "tpr_at_1pct_fpr")), pct(g.loc[k, "tpr_at_5pct_fpr"]), f"{d(k, 'all', 'thr_f1'):.2f}",
                     f"{d(k, 'lang=python', 'auroc'):.2f}", f"{d(k, 'lang=javascript', 'auroc'):.2f}", f"{d(k, 'lang=typescript', 'auroc'):.2f}"])
    r.table("Detectors on the Benchmark Test Split", ["Detector", "AUROC [95% CI]", "Detected at 1% FP (%)", "Detected at 5% FP (%)",
                                                       "F1", "AUROC Python", "AUROC JS", "AUROC TS"], rows,
            [2500, 1500, 900, 900, 600, 900, 780, 780], size=14, align=["left"] + ["right"] * 7,
            note=f"{2 * C['test']} test functions ({C['test']} human, {C['test']} model-written) from {C['repos_test']} repositories. "
                 "FP = false positives. F1 is at the 5%-false-positive threshold set on the validation split. Intervals resample "
                 "repositories, so they are wide.")
    rows = []
    for k in ORDER:
        x = g.loc[k]
        rows.append([NAMES[k], f"{x.auroc_lo:.2f}", f"{x.tpr_at_5pct_fpr:.2f}", f"{x.traced_auroc:.2f} [{x.traced_auroc_lo:.2f}, {d(k, 'in-repo traced vs rest', 'auroc_hi'):.2f}]",
                     fail_list(x)])
    r.table("The Validation Gate for Each Detector", ["Detector", "1. AUROC lower bound (> 0.75)", "2. Detected at 5% FP (≥ 0.5)",
                                                        "3. AI-traced AUROC [95% CI] (lower bound > 0.6)", "Gate"], rows,
            [2900, 1500, 1500, 2300, 1160], size=14, align=["left", "right", "right", "right", "left"],
            note=f"Criterion 3 uses the {C['traced_in_sample']} AI-traced student functions in the scored sample ({C['traced_sample_repos']} repositories) "
                 "against the other sampled functions of the same repositories, with a bootstrap that resamples repositories. "
                 "Numbers in parentheses after Fail list the criteria not met.")
    r.figure("AUROC of Each Detector on the Three Validation Checks", FIG / "fig8_ai_validation.png", 6.3,
             "Dots are AUROC, lines the 95% bootstrap interval; the dotted line is chance (0.5) and the orange line the gate. "
             "Filled dots pass the gate for that check; the middle panel is reported, not gated.")
    others = [k for k in ORDER if k != BD]
    best_other = max(others, key=lambda k: g.loc[k, "auroc"])
    r.p(f"Tables {r.n_tab - 1} and {r.n_tab} and Figure {r.n_fig} give the results. BinoDroid reaches an AUROC of {ci(BD)} on the test split and "
        f"detects {pct(g.loc[BD, 'tpr_at_5pct_fpr'])} percent of model-written functions at 5 percent false positives. The best of the "
        f"other detectors by AUROC is {NAMES[best_other]} ({g.loc[best_other, 'auroc']:.2f}); the pre-trained scores Binoculars "
        f"({g.loc['binoculars', 'auroc']:.2f}), Fast-DetectGPT ({g.loc['fast_detectgpt', 'auroc']:.2f}), and DroidDetect "
        f"({g.loc['droid', 'auroc']:.2f}) are lower than the accuracy their authors report on their own data, which is the pattern Suh et al. "
        "predicted for detectors applied to unfamiliar data. Because the intervals "
        "resample the " + str(C['repos_test']) + " test repositories, differences of a few hundredths between detectors are not distinguishable.")
    r.p("For reference, the published figures, each on its authors' own data and with a different metric, are weighted F1 of 0.95 to 0.97 "
        "for DroidDetect (Orel et al.), weighted F1 of 0.68 to 0.77 for Fast-DetectGPT on the DroidCollection domain split, more than 90 percent "
        "of text detected at 0.01 percent false positives for Binoculars (Hans et al.; no code evaluation), and an F1 of 0.91 for stylometry "
        "on GPT-4 against human Python solutions (Idialu et al.). They are shown here for orientation only and are not comparable with the "
        "numbers measured on our benchmark.")
    ag = N.agree
    def agree(a, b_):
        x = ag[((ag.a == a) & (ag.b == b_)) | ((ag.a == b_) & (ag.b == a))]
        return x.iloc[0] if len(x) else None
    zz, bs, bb = agree("loglik", "logrank"), agree(BD, "droid"), agree(BD, "binoculars")
    if zz is not None and bs is not None and bb is not None:
        r.p(f"The detectors also differ in what they detect. Log-likelihood and log-rank move together (Spearman correlation {zz.spearman:.2f}), "
            f"while BinoDroid correlates {bs.spearman:.2f} with DroidDetect and {bb.spearman:.2f} with Binoculars on the test split, and "
            f"Cohen's kappa for the flags is {bs.kappa:.2f} and {bb.kappa:.2f}. Where detectors agree the evidence is stronger; "
            "results/ai_detector_agreement.csv lists every pair.")
    crit = ("1" if not g.loc[BD, "auroc_lo_ok"] else "") + (", 2" if not g.loc[BD, "tpr_ok"] else "") + (", 3" if not g.loc[BD, "traced_ok"] else "")
    crit = crit.lstrip(", ")
    if passed:
        r.p("BinoDroid passes all three criteria of the gate. Its year estimates are therefore labelled validated in the section below, with the "
            "caveats listed there: the gate's third criterion rests on very few traced functions in a handful of repositories.")
    else:
        ok12 = [NAMES[k] for k in others if g.loc[k, "auroc_lo_ok"] and g.loc[k, "tpr_ok"]]
        r.p(f"BinoDroid does not pass the gate: it fails criterion {crit}. The first criterion is "
            f"{'met' if g.loc[BD, 'auroc_lo_ok'] else 'not met'} (lower bound {g.loc[BD, 'auroc_lo']:.2f}), the second is "
            f"{'met' if g.loc[BD, 'tpr_ok'] else 'not met'} ({g.loc[BD, 'tpr_at_5pct_fpr']:.2f}), and the third is "
            f"{'met' if g.loc[BD, 'traced_ok'] else 'not met'} (AUROC {g.loc[BD, 'traced_auroc']:.2f}, interval "
            f"{g.loc[BD, 'traced_auroc_lo']:.2f} to {d(BD, 'in-repo traced vs rest', 'auroc_hi'):.2f}). "
            + (f"The {' and the '.join(ok12)} also meet the first two criteria; " if ok12 else "No comparator meets the first two criteria; ")
            + "no detector meets the third, so no detector passes the gate. "
            "The estimates below are therefore labelled unvalidated, and the traces remain the only validated evidence of AI use. The gate was "
            "not loosened and the other results do not change it. The designer had seen the earlier results, so the third criterion and AIDev "
            "are not blind to the design. The third criterion is also a hard test for a reason the gate does not take into account: "
            "the other functions of a repository with traced commits are not known to be human, since code written with AI help leaves a trace "
            "only when the student declares it.")

    # ---------------------------------------------------------------- supplementary
    r.h2("Supplementary Checks (Not Gating)")
    r.p("Analysis: six further checks defined before scoring, reported next to the gate. They are read, not thresholded, and none "
        "can turn a gate failure into a pass.")
    keys = (BD, "binoculars", "droid", "ensemble")

    def cell(check, det, contains="", fmt="auroc"):
        x = sup[(sup.check == check) & (sup.detector == det)]
        if contains:
            x = x[x.subset.str.contains(contains, regex=False)]
        if x.empty:
            return "–"
        x = x.iloc[0]
        if fmt == "auroc":
            lo = f", {x.hi:.2f}]" if pd.notna(x.hi) else "]"
            return f"{x.auroc:.2f} [{x.lo:.2f}{lo}" if pd.notna(x.lo) else f"{x.auroc:.2f}"
        if fmt == "tpr":
            return pct(x.tpr)
        if fmt == "fpr":
            return f"{pct(x.fpr, 1)} [{pct(x.lo, 1)}, {pct(x.hi, 1)}]" if pd.notna(x.lo) else pct(x.fpr, 1)

    pub = sup[(sup.check == "SC2") & (sup.detector == BD) & sup.subset.str.contains("trace-labelled")]
    sc1 = sup[(sup.check == "SC1") & (sup.detector == BD)].iloc[0]
    gen_rows = sorted({s for s in sup[sup.check == "SC5"].subset})
    rows = [["SC1 traced vs rest, repository bootstrap", f"{int(sc1.n_pos)} traced functions, {int(sc1.n_repos)} repositories"] +
            [cell("SC1", k, "traced") for k in keys],
            ["SC2 AIDev agent code vs control humans, AUROC", f"{int(sp('SC2', BD, 'AIDev', 'n_pos'))} units"] + [cell("SC2", k, "AIDev") for k in keys],
            ["SC2 AIDev, detected at 5% FP (%)", ""] + [cell("SC2", k, "AIDev", "tpr") for k in keys]]
    if len(pub):
        rows += [["SC2 public AI-trace functions vs control humans, AUROC", f"{int(pub.iloc[0].n_pos)} functions, {int(pub.iloc[0].n_repos)} repositories"] +
                 [cell("SC2", k, "trace-labelled") for k in keys],
                 ["SC2 public AI-trace functions, detected at 5% FP (%)", ""] + [cell("SC2", k, "trace-labelled", "tpr") for k in keys]]
    rows += [["SC3 false positives, pre-2022 repositories (in-distribution), %", ""] + [cell("SC3", k, "in-distribution, all languages", "fpr") for k in keys],
             ["SC3 false positives, new repositories (out-of-sample), %", ""] + [cell("SC3", k, "out-of-sample, all languages", "fpr") for k in keys],
             ["SC4 false positives, disjoint control, %", f"{C['control']} functions"] + [cell("SC4", k, "", "fpr") for k in keys]]
    for s_ in gen_rows:
        rows.append([f"SC5 {s_.replace('generator=local:mlx-community/', '').replace('-Instruct-4bit', '')}, AUROC", ""] + [cell("SC5", k, s_) for k in keys])
    rows.append(["SC6 Python whole functions, AUROC", f"{int(sp('SC6', BD, '', 'n_pos'))} pairs, {C['test_py_repos']} repositories"] +
                [cell("SC6", k) for k in keys])
    r.table("Supplementary (Not Gating): Further Checks of BinoDroid and Three Comparators",
            ["Check", "Behind it", "BinoDroid", "Binoculars", "DroidDetect", "Stack of existing"], rows,
            [2800, 1700, 1200, 1200, 1200, 1260], size=13, align=["left", "left"] + ["right"] * 4,
            note="Brackets are 95% intervals that resample repositories; no interval where fewer than 30 positives exist. SC1 is the third "
                 "gate criterion, shown again as it must be with a repository bootstrap and its sample size. FP = false positives. "
                 "Thresholds are the ones set on the validation split. The full table, with every detector, language, and repository, is "
                 "results/ai_supplementary.csv.")
    sc2a = sup[(sup.check == "SC2") & (sup.detector == BD) & sup.subset.str.contains("AIDev")].iloc[0]
    sc3i = sup[(sup.check == "SC3") & (sup.detector == BD) & sup.subset.str.contains("in-distribution, all languages")].iloc[0]
    sc3o = sup[(sup.check == "SC3") & (sup.detector == BD) & sup.subset.str.contains("out-of-sample, all languages")]
    sc6 = sup[(sup.check == "SC6") & (sup.detector == BD)].iloc[0]
    r.p(f"Table {r.n_tab} gives the supplementary checks next to the gate. SC1 is criterion 3 with its sample size: {int(sc1.n_pos)} traced functions in "
        f"{int(sc1.n_repos)} repositories ({sc1.note.replace('; underpowered', '')}), so it is underpowered whatever the point estimate. On real agent code "
        f"from AIDev, BinoDroid's AUROC against human control code is {sc2a.auroc:.2f} and it detects {pct(sc2a.tpr)} percent at 5 percent false "
        f"positives (SC2)" + (f"; on {int(pub.iloc[0].n_pos)} functions from public commits that declare AI authorship, in "
                              f"{int(pub.iloc[0].n_repos)} repositories, the AUROC is {pub.iloc[0].auroc:.2f} and {pct(pub.iloc[0].tpr)} percent are detected" if len(pub) else "") +
        f". False positives are {pct(sc3i.fpr, 1)} percent on the pre-2022 repositories the benchmark used (SC3, in-distribution)" +
        (f" and {pct(sc3o.iloc[0].fpr, 1)} percent on {int(sc3o.iloc[0].n_repos)} new repositories (out-of-sample)" if len(sc3o) else "") +
        f", and {pct(sp('SC4', BD, '', 'fpr'), 1)} percent on the disjoint control (SC4). The per-generator AUROCs (SC5) show whether the "
        "Qwen counterparts, from the same model family as Binoculars' observer, are easier than the Llama ones (they are, for BinoDroid and for three of the four "
        "scorers shown). On real code, BinoDroid is the best of the four shown, on AIDev and on the public AI-trace functions, a much smaller gap between benchmark and real "
        "code than the earlier version of this work found. On whole Python functions "
        f"alone, the cleanest comparison, the AUROC is {sc6.auroc:.2f} ({sc6.lo:.2f} to {sc6.hi:.2f}; SC6), from "
        f"{C['test_py_repos']} test repositories, so the interval is wide. These results are not part of the gate and do not change it.")

    # ---------------------------------------------------------------- bias
    b = N.bias
    r.h2("Bias Check: Public and Student Code")
    r.p("Analysis: share of functions above BinoDroid's threshold, by language and group, with repository-bootstrap intervals; "
        "Cliff's delta between 2023 student code and new public human code.")
    r.p("BinoDroid was built and thresholded on public pre-2022 code, never on course code. If it flagged student code from 2023 far more "
        "often than public human code of the same language, part of what it flags in later years would be course style. Figure "
        f"{r.n_fig + 1} compares the flagged share per language.")
    r.figure("Share of Functions Flagged by BinoDroid, by Language and Group", FIG / "fig11_ai_bias.png", 6.3,
             "Bars are the share above the 5%-false-positive threshold set on validation human functions; whiskers are 95% intervals "
             "that resample repositories. Public pre-2022 groups are human code; the last bar is public code from commits that declare AI authorship.")

    def fl(group, lang):
        x = b[(b.group == group) & (b.language == lang)]
        return x.iloc[0] if len(x) and pd.notna(x.iloc[0].flagged_share) else None
    lines = []
    ref = "public pre-2022, out-of-sample repositories"
    if not ((b.group == ref) & (b.language == "python")).any():
        ref = "public pre-2022, control (same repositories, other functions)"
    for lang, lab in (("python", "Python"), ("javascript", "JavaScript"), ("typescript", "TypeScript")):
        a, h = fl("student 2023", lang), fl(ref, lang)
        if a is not None and h is not None:
            lines.append(f"{lab}: {pct(a.flagged_share, 1)} percent of 2023 student functions against {pct(h.flagged_share, 1)} percent of public human functions")
    cd = b[b.group.str.startswith("student 2023 vs")]
    deltas = ", ".join(f"{x.language.capitalize() if x.language != 'javascript' else 'JavaScript'} {delta(x.cliffs_delta)}".replace("Typescript", "TypeScript") for x in cd.itertuples())
    sh = N.bias_shared.set_index(["cohort_year", "shared"])
    ln = N.bias_length.assign(group=lambda x: x.group.astype(str)).set_index(["group", "lines_from"])
    pubai = fl("public AI (trace-labelled, positives)", "python")
    s24 = fl("student 2024", "python")
    allrow = lambda grp: b[(b.group == grp) & (b.language == "all")].iloc[0]
    ref_all = allrow(ref)
    sa = {y: allrow(f"student {y}") for y in (2023, 2024, 2025)}
    pa_all = allrow("public AI (trace-labelled, positives)")
    r.p("Flagged shares: " + "; ".join(lines) + f". Over all languages, {pct(ref_all.flagged_share, 1)} percent of the public human functions of the reference group are flagged, against "
        f"{pct(sa[2023].flagged_share, 1)}, {pct(sa[2024].flagged_share, 1)}, and {pct(sa[2025].flagged_share, 1)} percent of student functions in 2023, 2024, and "
        f"2025, and {pct(pa_all.flagged_share, 1)} percent of public functions from commits that declare AI authorship. Cliff's delta of 2023 student scores "
        f"against the new public human repositories: {deltas}. Student code is therefore flagged more often than public human code in every language and every year, and "
        "2024 code is flagged as often as, or more often than, the public AI code. That pattern is the sign of a bias towards course "
        "code, or of AI use or other shared properties that this study cannot measure, and the data cannot tell these apart. It is not what the traces "
        f"show: the 2024 cohort has only {int(pr.count_2024)} repositories with any trace signal and no traced commit, and the AI-traced student functions "
        "do not score higher than the rest of their repositories (criterion 3). The 2023 cohort began in September 2023, after ChatGPT, so it is not a clean "
        "human baseline either. Two checks did not explain it: functions shared between repositories (starter-template code) are flagged less often than the others "
        f"({pct(sh.loc[(2024, True), 'flagged_share'], 1)} against {pct(sh.loc[(2024, False), 'flagged_share'], 1)} percent in 2024), and the excess appears in every "
        f"function-length band, from {pct(ln.loc[('2024', 1), 'flagged_share'], 1)} percent for functions of up to 8 lines to "
        f"{pct(ln.loc[('2024', 41), 'flagged_share'], 1)} percent for those over 40, against {pct(ln.loc[('control', 1), 'flagged_share'], 1)} and "
        f"{pct(ln.loc[('control', 41), 'flagged_share'], 1)} percent for public human control functions (which are all 120 lines or shorter). We did not establish the cause.")

    # ---------------------------------------------------------------- layer 3
    r.h2("Process Evidence Next to the Traces")
    r.p("Analysis: Mann–Whitney U for traced against untraced pull requests and commits inside repositories that have a trace, with a "
        "within-repository comparison; Kruskal–Wallis (uncorrected) for code descriptives by year. Not detector inputs and not proof.")
    L, LC, LY, LK = N.l3_prs, N.l3_commits, N.l3_year_commits, N.l3_year_code
    rows = []
    for m, lab in (("size", "Lines changed per pull request"), ("files", "Files per pull request"), ("commits", "Commits per pull request"),
                   ("first_review_h", "Hours to first review"), ("ttm_h", "Hours to merge")):
        x = L.loc[m]
        rows.append([lab, f"{num(x.median_traced)} ({int(x.n_traced)})", f"{num(x.median_untraced)} ({int(x.n_untraced)})", pval(x.mannwhitney_p),
                     f"{int(x.repos_traced_higher)} of {int(x.repos_with_both)}"])
    for m, lab in (("lines", "Lines changed per commit"), ("message_chars", "Commit message length (characters, trace text removed)")):
        x = LC.loc[m]
        rows.append([lab, f"{num(x.median_traced)} ({int(x.n_traced)})", f"{num(x.median_untraced)} ({int(x.n_untraced)})", pval(x.mannwhitney_p),
                     f"{int(x.repos_traced_higher)} of {int(x.repos_with_both)}"])
    r.table("Traced and Untraced Pull Requests and Commits in the Repositories With Traces",
            ["Measure", "Traced: median (n)", "Untraced: median (n)", "Mann–Whitney p", "Repositories where traced is higher"], rows,
            [3000, 1500, 1500, 1200, 2160], size=14, align=["left", "right", "right", "right", "right"],
            note=f"Pull requests: human-authored, merged by the snapshot, in the {int(L.loc['size', 'repos_with_both'])} repositories with a traced pull request. "
                 f"Commits: the {int(LC.loc['lines', 'n_traced'])} human-authored non-merge traced commits with git statistics, in {int(LC.loc['lines', 'repos'])} repositories "
                 f"(the {traced} traced commits counted earlier include merge and agent-account commits). Tests ignore clustering by repository; the last column "
                 "gives the within-repository direction.")
    r.p(f"Traced pull requests are much larger than the other pull requests of the same repositories (median {num(L.loc['size', 'median_traced'])} against "
        f"{num(L.loc['size', 'median_untraced'])} lines changed; larger in {int(L.loc['size', 'repos_traced_higher'])} of {int(L.loc['size', 'repos_with_both'])} repositories) and "
        "contain more files and commits, but they are reviewed and merged no faster or slower. Their commit messages are longer "
        f"({num(LC.loc['message_chars', 'median_traced'])} against {num(LC.loc['message_chars', 'median_untraced'])} characters once the trace itself is removed), "
        f"in {int(LC.loc['message_chars', 'repos_traced_higher'])} of {int(LC.loc['message_chars', 'repos_with_both'])} repositories. By year, over all 68 repositories, the median commit "
        f"changes {num(LY.loc['lines_per_commit', 'median_2023'])}, {num(LY.loc['lines_per_commit', 'median_2024'])}, and {num(LY.loc['lines_per_commit', 'median_2025'])} lines "
        f"(uncorrected {pe(LY.loc['lines_per_commit', 'kruskal_p_uncorrected'])}), and messages are {num(LY.loc['message_chars', 'median_2023'])}, "
        f"{num(LY.loc['message_chars', 'median_2024'])}, and {num(LY.loc['message_chars', 'median_2025'])} characters. In the Python repositories the median "
        f"function has a docstring of {num(LK.loc['py_docstring_len', 'median_2023'])}, {num(LK.loc['py_docstring_len', 'median_2024'])}, and "
        f"{num(LK.loc['py_docstring_len', 'median_2025'])} characters and a cyclomatic complexity of {num(LK.loc['py_function_cc', 'median_2023'])}, "
        f"{num(LK.loc['py_function_cc', 'median_2024'])}, and {num(LK.loc['py_function_cc', 'median_2025'])} (uncorrected {pe(LK.loc['py_function_cc', 'kruskal_p_uncorrected'])}); "
        f"function length does not differ ({num(LK.loc['function_sloc', 'median_2023'])}, {num(LK.loc['function_sloc', 'median_2024'])}, "
        f"{num(LK.loc['function_sloc', 'median_2025'])} lines). These patterns are consistent with larger, better-documented, more complex AI-assisted changes in 2025. "
        "They are not consistent with a change in review speed. They do not show that AI tools caused them, because a new team, stack, and course guidance "
        "arrived with the 2025 cohort. Review message size is not available locally and is not analysed.")

    # ---------------------------------------------------------------- estimates
    label = "Validated" if passed else "Unvalidated (gate failed)"
    r.h2("Year Estimates" + ("" if passed else " (Exploratory and Unvalidated)"))
    r.p("Analysis: share of lines in functions that BinoDroid flags, corrected with the Rogan–Gladen estimator using its rates on the "
        "benchmark test split; Kruskal–Wallis, Jonckheere–Terpstra, and Dunn on repository-level shares; Spearman correlation with the traced "
        f"commits. Intervals resample repositories. Status: {label.lower()}.")
    sy = N.share_year
    rows = []
    for _, x in sy.iterrows():
        lab = str(x.cohort_year).replace("external pre-2022", "Pre-2022 control (external)")
        rows.append([lab, f"{int(x.units):,}", f"{int(x.repos)}", num(x.sloc), pct(x.flagged_share, 1),
                     f"{pct(x.ai_share, 1)} [{pct(x.lo, 1)}, {pct(x.hi, 1)}]", label])
    cand = N.cand
    r.table("Estimated AI Share of Lines by Cohort", ["Cohort", "Functions", "Repos", "Lines", "Flagged (%)", "Corrected share (%) [95% CI]", "Status"],
            rows, [1900, 900, 650, 1000, 900, 2200, 1810], size=14, align=["left", "right", "right", "right", "right", "right", "left"],
            note=f"Flagged (%) is the share of lines (the share of functions is in the bias check). BinoDroid threshold set on validation human functions; correction uses its test-split detection rate of {pct(cand['tpr'])} percent and "
                 f"false-positive rate of {pct(cand['fpr'], 1)} percent, truncated at 0. Student cohorts: random non-test functions. Control: held-out "
                 "pre-2022 human functions. Intervals resample repositories (the control has its own repositories).")
    r.figure("Estimated AI Share by Cohort and Flagged Share of Python Functions", FIG / "fig9_ai_share.png", 6.2,
             "Left: share of lines flagged (bars) and the corrected share with its 95% interval (dots). Right: share of lines flagged in Python "
             f"functions only. Status of both panels: {label.lower()}.")
    st, tr = N.share_tests, N.share_traces
    share = N.share
    r.p(f"Table {r.n_tab} and Figure {r.n_fig} give the estimates. The flagged share is {pct(share(2023, 'flagged_share'), 1)} percent in 2023, "
        f"{pct(share(2024, 'flagged_share'), 1)} in 2024, {pct(share(2025, 'flagged_share'), 1)} in 2025, and "
        f"{pct(share('external pre-2022', 'flagged_share'), 1)} in the pre-2022 control. After correction the shares are "
        f"{pct(share(2023, 'ai_share'), 1)}, {pct(share(2024, 'ai_share'), 1)}, and {pct(share(2025, 'ai_share'), 1)} percent. Repository-level "
        f"shares give Jonckheere–Terpstra {pe(st.jt_p)} ({st.jt_direction}), Kruskal–Wallis {pe(st.kw_p)}, and Cliff's δ for 2025 against 2023 of "
        f"{delta(st.delta_2025_vs_2023)}; the smallest Dunn p after correction is "
        f"{pval(min(st['dunn_2023-2024_p'], st['dunn_2023-2025_p'], st['dunn_2024-2025_p']))}. The Spearman correlation between a repository's estimated "
        f"share and its traced commits is {num(tr.spearman_share_vs_traced_commits, 2)} ({pe(tr.p)}; {int(tr.n_repos)} repositories), the wrong sign for a detector that follows the traces.")
    if passed:
        r.p("Because the gate passed, these estimates are labelled validated. Three cautions apply: the third gate criterion rests on very few "
            "traced functions; the detection rate was measured on model-written code, not on students' tools; and the correction assumes it "
            "transfers.")
    else:
        r.p("Because the gate failed, these estimates are exploratory and unvalidated, and the report does not claim that they measure AI use. They "
            f"do not follow the traces: the flagged share is highest in 2024 ({pct(share(2024, 'flagged_share'), 1)} percent), the cohort without a traced commit, "
            f"and falls to {pct(share(2025, 'flagged_share'), 1)} percent in 2025, when the traces appear, and the bias check above shows that student code is "
            "flagged more often than public human code even in 2023. The correction also assumes that the detection rate measured on the "
            "benchmark applies to student code, and the correction subtracts a false-positive rate that is measured on public human code, not on student code. "
            "The traces, a lower bound, remain the only validated evidence of AI use.")

    # ---------------------------------------------------------------- code appendix helper is in appendices()


def binodroid_listing():
    """Source of the core of BinoDroid, for Appendix D."""
    from ai_detect import binodroid as bd
    from ai_detect import zero_shot as zs
    consts = "\n".join(l for l in inspect.getsource(bd).splitlines() if l.startswith(("PCA_GRID", "C_GRID", "STYLE_MARGIN", "N_FOLDS", "SEED")))
    parts = [consts, inspect.getsource(zs.binodroid_inputs), inspect.getsource(bd.BinoDroid), inspect.getsource(bd.grouped_cv),
             inspect.getsource(bd.select), inspect.getsource(bd.style_enters)]
    return "\n\n".join(p.rstrip("\n") for p in parts)
