# Audit of the COSC 448 final report (draft v1, 1 Dec 2026)

Report under review: `$S/report.txt` (the docx Gurkirn sent at 23:20 on 1 Dec; rendered as 38 PDF pages).
Audit date: 2 Dec 2026. Everything was read-only. Scripts and extracted copies are in `$S/audit/scripts/`, `$S/audit/gk/`, `$S/audit/d2v2/` and `$S/audit/d1rev/`. `$S/audit/d2report.txt` is the text of the D2 report.
`$S` = `/private/tmp/claude-501/-Users-igwe-Desktop/eeb05f76-e8c6-4640-a00c-4f1861f2041a/scratchpad`. `REPO` = `~/Desktop/cosc448-thesis`.

---

## 0. Executive summary

**Numbers.** Almost every result number I could recompute matches its source to the precision printed. This covers Table 1, Tables 6–11 and 13, and the in-text numbers in Sections 6.2–6.8. There are five real problems:

1. **Table 13, Table 6 and the process numbers in 6.1 come from Gurkirn's 15 Oct D1-revision commit `654fdf8`.** In that commit the per-repository process data were *rebuilt from the D1 report's rounded appendices*. Gabriel's later rerun on the raw GitHub data (`d2-v2:results/cohort_tests.csv`, used in the D2 report) differs in 25 of 48 rows, though only slightly. Examples: commits/day 3.09/3.86/5.18 against 3.10/3.85/5.15; time-to-merge 2023 1.32 h against 1.35 h, which the text rounds to "1.4 h"; top-author share Holm p 0.243 against 0.207. No conclusion flips, but the final paper should use the reproducible numbers.
2. **AI traces: 56 traced commits / 22 agent commits are not reproducible.** `results/ai_signals.csv` (the output of `scripts/08_process_metrics.py`) gives **53 traced commits and 19 agent commits**. The D2 PROGRESS log (`~/Desktop/COSC448_D2_OUTPUT/PROGRESS.md`, "Phase 1.4 — 56 vs 53") already established that the D1 appendix's 56 is stale, and the D2 report used 53. The "Clawdbot added by hand" explanation in 6.2 is not in any script that produced the CSV.
3. **Equation (4) is wrong.** The code computes `100 * comments / sloc` (`scripts/05_custom_metrics.py:71`, matching the supervisor's Metrics document). The report prints comments/(comments + source lines).
4. **The 200-file and 165-file results are mixed up in 6.7 and Figure 7.** The text quotes −0.020 (strip) and −0.156 (swap, 31% flipped), which are the 200-file values. Figure 7 (left) and its note show the 165 files that have comments, where the values are −0.024, −0.189 and 37.6%.
5. **The dead-code numbers in 6.1 (≈4.2 → 0.65 per KLOC, ρ = −0.52) disagree with the D2 analysis of the same RQ1 SonarQube set (2.81 / 2.48 / 0.56 per KLOC, rate ratio 0.14).** I could only roughly reproduce 6.1 from file-level data: pooled 5.58 / 4.28 / 0.66, ρ = −0.46.

**Completeness and accuracy of the history (the biggest problem).** The report is built on Gurkirn's 15/20 Oct D1-revision report and silently drops almost the whole of Gabriel's D2 work (19–20 Oct, branches `d2-ai-detection-year-comparison` and `d2-v2`, report `COSC-448-D2-report.pdf` dated 21 Oct). Dropped:
- the BinoDroid detector;
- benchmark v2 (727 human/local-model function pairs from 47 public pre-2022 repos, with a leak check);
- the three-criterion validation gate across 10 scorers: Binoculars, DroidDetect, Fast-DetectGPT, log-likelihood, log-rank, entropy, stylometric, average, stack and BinoDroid. Every scorer failed on AI-traced student code;
- the bias check;
- the "unvalidated" AI-share estimates;
- the pre-2022 public-repository comparison, which answers the D1 grader's "extend to pre-AI repos";
- the SonarQube 26.9 vs 26.10 sensitivity analysis. **Under 26.10 the 2025 blocker+critical finding disappears.**
- the dead-code and vulture analysis;
- the language-confound table;
- Layer-3 process evidence for traced PRs;
- the cut to 11 headline metrics that the 7 Oct feedback asked for ("Don't use 19 metrics, use less").

Because of these omissions, several statements in the report are **false**:
- Change 2: "the benchmark depended on pre-2022 COSC 499 code, which was … never received".
- Change 2: "Following the 21 October meeting, the project instead ran two available detectors". The two-detector decision was made on 19 Oct, and D2 ran ten scorers.
- Table 3: "Fast-DetectGPT … Not run"; "Stylometric … not deployed"; "Nothing in the Not run rows was executed on student data". Fast-DetectGPT and stylometry were scored on student functions in the validation gate.
- Change 1 says the 7 Oct feedback was answered by going *up* to 48 tests. The meeting notes say to use fewer.

Also done but missing from the report:
- From the 29 Oct meeting: test vs src, the git-history/blame features, SDs, threshold graphs, and per-file graphs per year. All exist in `results/feedback/` and `results/feedback2/figs/`. Future Work wrongly implies the git-history work hasn't been analysed.
- From the 21 Oct meeting: the GPTZero/ZeroGPT code "manual kit" (365 files) was prepared but never filled. The report doesn't mention it.

**Statistics and claims.** The methods are generally sound and carefully caveated. Issues:
- Degenerate bootstrap CIs ([+1.00, +1.00]).
- Epsilon-squared is listed in Table 4 but never reported.
- "All changes are significant" is used for trivially small effects.
- A non-significant Mann–Whitney is read as "do not differ" (13 vs 7 repos).
- "Traces … far too sparse to explain a threefold increase" is a logical overclaim, because traces are a lower bound.
- The 2022 "pre-AI" baseline partly overlaps Copilot GA (21 Jun 2022). One 2022 repo started 19 Jul 2022.
- The 26.10 rule-set sensitivity is missing.

**Citations.** In-text and reference list match one-to-one, except that PyCQA and Pylint Contributors are listed but never cited in author–date form. I checked the 2025–2026 references online. All exist and the details match:
- Ji et al. 2026 (arXiv 2607.01867; now accepted at JSS, so update the reference);
- Watanabe et al. 2025 (567 PRs, 157 projects, 83.8% vs 91.0%: confirmed in the paper body);
- Cotroneo et al. 2025 (ISSRE, pp. 252–263, DOI correct);
- Orel et al. 2025 (EMNLP, pp. 31263–31289, DOI correct);
- Suh et al. 2025 (ICSE, pp. 859–871, DOI correct).

Nothing looks fabricated. Three things should change:
- "Hui (2026) Metrics" is probably mis-attributed. The 7 Oct notes say Anubhav Gupta wrote Metrics.pdf, and the PDF has no author.
- Chowdhury et al. (2022) is paraphrased in a way that inverts its finding.
- Fast-DetectGPT, ATC, CodeGPTSensor, CoDet-M4, Ghostbuster, Qwen2.5-Coder, ModernBERT, ZeroGPT and GPTZero are named but not cited.

**Polish and compliance.**
- Front matter: the contents spills onto a second page with only 5 lines, numbering restarts at 1 after the contents, and the TOC page numbers are stale in the render (References shows 25, actual 28).
- Figures are small, and Figure 1 has overlapping data labels.
- The abstract is about 330 words.
- Missing entirely: acknowledgements, author contributions, ethics/consent statement, AI-use disclosure, data availability.
- Appendix D lists real repository names, some of which contain possible personal names.
- Privacy contradictions:
  - The report says result files hold "no names", but `results/feedback/history_commit_level.csv` (tracked in git on the unpushed `feat/feedback-python-analysis` / `feat/feedback3` branches) has an `author` column with 294 committed author names.
  - Student comment text was submitted to ZeroGPT/GPTZero through browser automation (`partD/tracking.csv`: `scored_by = chrome`, "text set via DOM"), while the report says the scores were "entered by hand".

**25 Nov experiments.** No results exist. Nothing in `REPO` (excluding `.git`, `.venv` and clones), on Desktop or in Downloads was modified after 25 Nov; the latest commit is `3dae5b0` from 24 Nov. The report correctly says they were not done. Section 6 below explains how to slot them in if they are run today.

---

## 1. Number verification

Method: parse the report text and recompute from the CSVs in `REPO/results` (current branch `feat/feedback3`), from other branches via `git show`, and from the D1/D2 documents. Scripts are in `$S/audit/scripts/` (`t13b.py`, `t6.py`, `s64.py`; the remaining checks were run inline).

### 1.1 Verified (match to printed precision)

| Item | Source | Result |
|---|---|---|
| Table 13 (48 rows × median 2023/24/25, H, Holm p, trend p, δ, evidence label) | `654fdf8:results/cohort_tests.csv` (= `COSC448_D2_INPUTS/gurkirn_code_unzipped/results/cohort_tests.csv`) | **All 48 rows match.** The only differences are thousands-separator formatting. |
| "21 stand out, 10 moderate, 17 weak/none"; "15 of 21: 2025 vs both" | same | ✓ (21 / 10 / 5 + 12; 15 / 5 / 1 patterns) |
| Table 6 (14 rows incl. δ CIs and Dunn pattern) | same | ✓ |
| Rate ratios: bugs 0.20 (0.11–0.34), vulns 0.10 (0.06–0.18), high+blocker 1.70 (1.18–2.45, Holm 0.015) | `cohort_rate_models.csv` | ✓ |
| Rel. D/E 53→79%, CA p 0.081; any AI trace z = 5.0, Holm < 0.001 | `cohort_proportions.csv` | ✓ |
| Critical share 6.8% → 19.8% | `d2-v2:results/cohort_issue_subcategories.csv` (319/4714, 2406/12179) | ✓ |
| 3.7×, 1.9× commits, 36 vs 18 LOC per commit | medians | ✓ (3.65, 1.87, 36.2, 18.5). "PRs 2.1×" not recomputed; traced to the D1-revision text. |
| Python ≥5% share: 45% (2023) vs 100% (2025); React 90%, FastAPI 85% vs 5%, pytest 95% vs 14%, Docker 75% | `tech_stack*.csv` (gk) | ✓, but see 1.3(f) |
| 6.2 trailers 34 (Claude 24, Copilot 9, Cursor 1); 17 branches; 11 Copilot reviews; 1 explicit; 1 AGENTS.md; 13/20 repos; ≤0.5% (max 0.488%); 13 repos with ≥5 LLM-feature commits | `results/ai_signals.csv` | ✓ |
| Within 2025: 5.4 vs 3.6 commits/day, Mann–Whitney p = 0.31 | `process_metrics.csv` + `ai_signals.csv` | ✓ (5.41 vs 3.58, p = 0.311) |
| Table 7 (all cells) and 73–83%, 31% release PRs, ratio 1.08–1.46, validation 78.0% / 86.8% | `results/pr_overlap/year_comparison.csv`, `FINDINGS.md`, `RUN_SUMMARY.md` | ✓ |
| Overlap vs detector medians ρ = 0.13 / −0.21 | recomputed (72 repos) | ✓ (0.128, −0.207) |
| Table 1 file counts 448/3,682/5,500/4,911/749 (= 15,290); Python 76/252/422/2,916/235; band 55/122/309/1,973/133 (= 2,592); merged PRs 211/3,213/4,079/5,262/206; 74,098 − 58,808 = 15,290; Python SLOC 1–4,869 | `detect/file_level.csv`, `file_inventory.csv`, `pr_overlap/pr_level.csv` | ✓ |
| 6.4: Binoculars medians .863/.905/.872/.915/.933; DroidDetect medians .614/.868/.953/.805/.716; Droid label 2022 59%; 90th-pct thresholds 0.665 / 0.988; both-flagged 2.5/2.7/3.1/0.7/0.3%; ρ = −0.25 (within years −0.16 to −0.41); both-flagged median 33 vs 64 lines; language mix (2022 62% PHP, 2025 59% Python) | `file_level.csv` | ✓ (overall median 63.5 → "64") |
| Figure 2 bars / Table 12 "47–60%" | recomputed: Bino < 0.8536 = 46.7%, < 0.9015 = 60.5%, Droid ≥ 0.5 = 59.2% | ✓ |
| Table 8 (7 languages, counts and medians) | `file_level.csv` | ✓ |
| \|ρ\| ≤ 0.06 for smells / complexity / dead code | `file_level.csv` | ✓ (max 0.051) |
| 6.5 numbers (ρ 0.45 vs 0.22; 2.05 / −1.05; 0.96; 29/33/10%; feature ρ; AUC 0.69/0.63/0.48–0.56; 64/80/95/80/42%; 0.912/0.813 and both flag rows; 43% vs 89.5%) | `results/feedback/README.md` + CSVs (verified there by `28_verify_feedback.py`, 60 checks) | ✓ (README level; not re-derived) |
| Table 9 (all 18 cells), "All" column 0.717/0.807/0.789, 2,590 stripped, n = 231 with mean change −0.007 | `results/feedback2/file_level_variants.csv` | ✓ (recomputed: −0.0067, n = 231) |
| KS distances 0.40/0.70/0.27/0.26 and 0.37/0.55/0.39/0.37 | `feedback2/ecdf_summary.csv` | ✓ |
| 6.6 (medians 71.5/40/66/118/101; ρ 0.03…0.71, pooled 0.22; p 0.007/0.001; 2024 rank p 0.51; ≤0.07 shift; partial ρ; R² 0.210/0.130/0.148; 77.3/13.0/9.8%; ICC 0.158; 79.7/9.7/10.6%) | `feedback3/README.md`, `partB/variance_repo_vs_year.csv` | ✓ |
| Table 10 (all cells), 6.7 text (0.665; 0.13; 0.5–0.8; 0.81–0.93; slopes; 61–79%; 3/4 in one step; 5,014 / 78%; 1,185 / 98%; 8,440; 15/15) | `feedback3/README.md`, `partC/*` | ✓ |
| Comment mixing: −0.156, 31%, ≈−0.22, 46.5%, AI comments −0.018…+0.007, Wilcoxon all < 0.05 | `partC/comment_mix_summary.csv` | ✓ for the **200-file** scope (see 1.2) |
| Source breakdown TheVault −0.20 to −0.23; Codeforces/TACO −0.05/−0.06 | `partC/breakdown_by_group.csv` | ≈✓ (−0.196 to −0.225; −0.046 / −0.063). LeetCode (+0.005, n = 5) is actually the least sensitive. |
| Table 11 and 6.8 text (37/40; ρ 0.56, p 0.0002; 0.54; 26 agree, 14 disagree, 7 in 2022; 0.49–0.84) | `partD/zerogpt_by_year.csv`, README | ✓ |
| 2026 issues 2.6/KLOC vs ≥14.7 | `sonar_2026.csv`, `sonarqube_metrics.csv` | ✓ (2.61; 25.8/20.9/14.7) |
| App. C: 7.6 h, 19.9 M tokens, seed 448; 60 checks / 5 errors | `detect/RUN_SUMMARY.md`, `feedback/README.md` | ✓ |
| Tool versions Pylint 4.0.9, Bandit 1.9.4, Radon 6.0.1 | `.venv`, `requirements.txt` | ✓ |
| Published Binoculars thresholds 0.8536 / 0.9015 | Binoculars code constants | ✓ |
| Data handling: push URL disabled + pre-push hook | sampled clone `data/repos/2025/<repo>` | ✓ (one clone checked) |

### 1.2 Mismatches (report vs source)

| # | Where | Report | Source value | File / note |
|---|---|---|---|---|
| M1 | Table 13, Table 6, 6.1 text (process rows) | e.g. commits/day 3.10/3.85/5.15, Holm 0.180, δ +0.50; TTM 1.35/3.95/4.50, "1.4 → 4.5 h"; top-author Holm 0.207; first review 0.75/0.95/1.55; issue closing 8.70/8.30; prefixed branches 1.0/3.0/17.5 | Raw-data rerun: 3.09/3.86/5.18, Holm 0.181, δ 0.51; TTM 1.32/3.96/4.50; top-author Holm 0.243; first review 0.77/0.94/1.54; issue closing 8.73/8.32; branches 0.94/3.17/17.4 | Report = `654fdf8:results/cohort_tests.csv`, built from `process_metrics_report.csv` "rebuilt from the D1 report's appendices" (Gurkirn, 15 Oct message). Reproducible = `d2-v2:results/cohort_tests.csv` (51 tests). 25 of 48 rows differ; no verdict changes for the 48 shared metrics. |
| M2 | 6.2, Table 12 basis | 56 traced commits, 22 agent commits, Clawdbot "added by hand" | 53 and 19 | `results/ai_signals.csv`; D2 PROGRESS "Phase 1.4: appendix is stale; report uses the code's 53"; D2 summary "53 traced commits in 12 repositories". 56/22 come from the 29 Sep D1 appendix (`gk/ai_signals_report.csv`). |
| M3 | Eq. (4) | comment % = comment/(comment + source) × 100 | `100 * comments / sloc` | `scripts/05_custom_metrics.py:71`; Metrics.pdf defines comments/SLOC. Report-Guide.md repeats the wrong denominator. |
| M4 | 6.7 para "Comments behave differently" vs Figure 7 note | strip −0.020; swap −0.156, 31% flipped (presented alongside a figure of 165 files) | 165 files with comments: strip −0.024, swap −0.189, 37.6% flipped. The 200-file values include 35 files with no comments, where a swap does nothing. | `partC/comment_mix_summary.csv` |
| M5 | 6.1 Issues para | dead code ≈4.2/KLOC (2023, 2024) → 0.65 (2025), "in every language", ρ = −0.52 | D2 on the RQ1 SonarQube set: 2.81/2.48/0.56 per KLOC (Holm < 0.001, RR 0.14). My file-level recomputation (73 repos, Sonar-analysed files): pooled 5.58/4.28/0.66, repo medians 3.54/3.29/0.76, ρ(size, rate) = −0.46 | `d2report.txt` lines 565–600; `detect/file_level.csv`. Source of 4.2 / 0.65 / −0.52 not found; "in every language" not verified. Use the D2 numbers (same subset as RQ1). |
| M6 | 6.4 | comment density ρ 0.20 (Binoculars); duplication −0.22 | 0.134 (Bino), −0.045 (Droid); duplication −0.207 (Bino, n = 1,498), −0.131 (Droid) | `detect/file_level.csv`, Sonar-analysed files. Possibly a different filter; state the subset or correct. |
| M7 | App. B "Nov 18 stripper" / "Nov 18 values" | 18 Nov | Comment-variant round committed and shared 17 Nov (`59a7831`, `b4cf484`; meeting pack 2 at 12:33 on 17 Nov) | minor |
| M8 | 6.8 / App. C "ZeroGPT scores were entered by hand" | by hand | `partD/tracking.csv`: `scored_by = chrome`, notes "text set via DOM (no typing)" | Browser automation entered the text; scores were then recorded. Reword, and disclose that third-party services were used (see §5). |
| M9 | 6.1 "Among public repositories" (tech stack) | 2024 omitted, implicitly | The D2 rerun (`85acdfd`) covers all 68 local clones: React 50%, FastAPI 15%, pytest 23%, **Docker 92%** in 2024 | `d2-v2:results/tech_stack.csv`. The "2025 converged on Docker (75%)" framing is weaker once 2024 (92%) is shown. |
| M10 | Change 1 / Table 5 | first D1 "29 September" | Handed in 30 Sep 17:03 (messages 09-30 17:03; final file `report1_final_revised_v2.pdf` 30 Sep 15:13); the document itself is dated 29 Sep | minor: say "dated 29 Sep, submitted 30 Sep" |

### 1.3 Not verified / partly verified

- (a) Table 6 and 13 bootstrap CIs and the Dunn patterns were checked against the stored CSV, not re-bootstrapped.
- (b) SonarQube Python comment density 18.8% → 15.2%, "PRs 2.1×", "Clawdbot" commit identities: traced only to the D1-revision text (`att/448-edited-report.txt` line 490).
- (c) 6.5 feature correlations and AUCs: README / VERIFICATION level only.
- (d) Figures were checked by eye against the numbers. Figures 1–3 and 5 are consistent. Figures 4 and 6–8 are too small at render resolution to read every value.
- (e) "Three randomly chosen files rescored identically", "unit tests for … detection tool": from RUN_SUMMARY / verification.md, not rerun (rerunning would write into the repo).
- (f) Report-Guide.md is a guide to the D1-revision report and states no requirements for the final report. Its numbers agree with Table 13.
- (g) "73% to 83% of PRs have ≥ half their files in the recent set": FINDINGS only.
- (h) Prather et al. "20 countries", Idialu F1 0.91, Hans pp. 17519–17537, Nguyen JSS article number: not checked online.

---

## 2. Completeness

### 2.1 Timeline (Sep – Dec 2026)

| Date | Event / work | Evidence | In report? |
|---|---|---|---|
| 3–10 Sep | Students decide on DS; Gurkirn emails Dr. Hui (9 Sep); form submitted (10 Sep) | messages | no (not needed) |
| 14–18 Sep | Course outline received; SonarQube setup begins (15 Sep); course in Workday | messages; GoodNotes folder (outline only) | no |
| 25 Sep | First pipeline commits, PR #1 merged; `COSC448_D1_non_python_repos.pdf` | git log; Desktop | Stage 1 dates "9 Sep–" OK |
| 26–29 Sep | Docs PRs (#2); 29 Sep: process metrics and AI-signal scripts 07/08 (PR #3); fact-check of the D1 draft, which found time-to-merge measured from first commit; private 2024 repos added; 23 false-positive "explicit attributions" removed | git; messages 09-29 | Not mentioned (worth one line: the D1 time-to-merge correction) |
| 29–30 Sep | D1 drafts (fixed, final, revised, simplified, v2); **submitted 30 Sep** | Desktop `report1_*`; messages | yes ("29 Sep") |
| 2 Oct | D1 graded 20/20: "Some definitions missing −2 … extend for preAI repos!" | `COSC448_D2_INPUTS/discord_notes_from_meeting.md` | **no** |
| 7 Oct | Meeting (Gurkirn attended; Gabriel absent). Requests: see 2.2 | discord notes; message 10-20 13:41 | partly |
| 9 Oct | Anubhav Gupta (author of Metrics.pdf) added to Discord | discord notes | **no** (acknowledge) |
| 15 Oct | Gurkirn's D1 revision (via Claude): 48 tests, issue breakdown, tech stack, AI-tool design (`10_ai_detect.py`), commit `654fdf8` | patch; messages 10-15 | yes |
| 19 Oct | Gabriel: decision "2 detectors instead of 5"; SonarQube rescans 26.9 / 26.10; tech stack for all 68; dead code; language confound; real process data | messages 10-19; commits `86e795b`…`7154e6f` | **no** |
| 20 Oct | D2: BinoDroid, benchmark v2 (47 public pre-2022 repos, 727 pairs, local Qwen-7B/Llama-3B generators), leak check, validation gate (10 scorers, all fail criterion 3), bias check, pre-AI public comparison, Layer 3, D2 report (dated 21 Oct). Same evening Gurkirn sends `448-edited-report.pdf` (D1 revision, 20 Oct) + Report-Guide | `COSC448_D2_OUTPUT/*`; branches `d2-ai-detection-year-comparison`, `d2-v2` (local only) | **no**. Which of the two 20/21 Oct documents was submitted as D2 is not recorded; check. |
| 21 Oct | Meeting (notes IMG_8821/8822) | img | partly |
| 23 Oct | Discord: TA observation via Dr. Hui; file-overlap/git-blame approach proposed by "eeyore"; Dr. Hui: "try one approach and identify assumptions" | img 8923/8924 | yes (as "TA observation"; date not given) |
| 28 Oct | Overnight run on `d2-v3`: 73 repos, 15,290 files, 0 failures; Sonar 2022/2026; per-file Sonar; manual kit (365 files) for GPTZero/ZeroGPT; PR overlap (`feat/pr-overlap`); PRs #4/#5 merged to `origin/dev`; Gurkirn's `capstone_repo_comparison_2022-2026.pdf` | git; messages 10-28 | yes (Stage 2); manual kit **no** |
| 29 Oct | Gurkirn's `ai-detection-official/simple.pdf`; meeting 3 pm (notes screenshot, 2 Nov) | messages | yes |
| 2 Nov | Gurkirn asks whether invites to "all the new repos from Bowen" were accepted | messages 11-02 11:13 | **no**. What were these repos? The report says no older data was ever received. |
| 4 Nov | Meeting pack 1: Python-only analysis, threshold link, drivers, strict-code rescore, **git history**, **test vs src**, 60-check verification (`e1462f0`) | `results/feedback/README.md` | partly (history and test-vs-src missing) |
| 5 Nov | Gurkirn: `what_ai_detectors_miss.md` | att | indirectly |
| 6 Nov | Meeting (notes in message 11-17 10:57) | messages | yes |
| 17 Nov | Gurkirn writes comment-variant code plus `binoculars_alt.py` (DeepSeek pair), `33_check_bino_alt.py`, `34_droidcollection_eval.py` (not run); Gabriel runs DroidDetect-only variants; CODE_DETECTORS.md (incl. Ghostbuster); meeting pack 2 | feedback2/README.md | partly (prepared-but-not-run alternatives not mentioned) |
| 18 Nov | Meeting (IMG_9521) | img | yes |
| 23 Nov | Gabriel asks Gurkirn to update the report "after each meeting" | messages | n/a |
| 24 Nov | Round 3 (Parts A–D), ZeroGPT on 40 texts, commit `3dae5b0`; round3_share zip | feedback3 | yes |
| 25 Nov | Meeting (A6248FE2): docstrings vs inline (all files, equal n per year, by length); human-first mixing; "overall story" | img | listed as not done (correct) |
| 1 Dec | Report v1 sent 23:20 | messages | — |
| 2 Dec | Planned: the two 25 Nov experiments. **No outputs found.** | file mtimes | — |

### 2.2 Supervisor-request matrix

Status: D = done, P = partly, N = not done. "Rep" = where it appears in the report.

**7 Oct (Gabriel's Discord notes, plus Gurkirn's brief)**

| Request | Status | Rep |
|---|---|---|
| SLOC and all lines, not just commits | D | Tables 6, 13 |
| State and define each analysis / test | D | §4.5, Table 4 |
| "Don't use 19 metrics, use less; find the significant ones" | **Contradicted.** D2 cut to 11 headline metrics; the report uses 48 | Change 1 misreports the request |
| Check whether correction is needed | D | Holm |
| 2 or so well-known AI-in-code tools | D | §4.4 |
| **External GitHub repos not from school to compare** | **D in D2 (47 pre-2022 public repos), omitted** | missing |
| Sub-categories for bugs / reliability / security / issues / smells | P | "reported in the D1 revision", not in this report |
| Summary table | D | Table 6 |
| Median **and mean**; SD / skew | D in D2 (`faf5c37` mean/SD/skew), omitted; report shows medians only | missing |
| Careful across languages; standard metrics across languages | D in D2 (language-confound table, Python-only 2023 vs 2025) | missing for RQ1 |
| Check dead code | D (D2 dead code + vulture) | 6.1 uses different, unreproduced numbers |
| Time to merge / review | D | 6.1 |
| Chart of characteristics per year; tech-stack bar | D | Fig. 1; tech-stack figure **not included** (text only) |
| Ask Anubhav for clarifications | P (draft message in D2 output, "not sent") | no |

**21 Oct (IMG_8821/8822)**

| Request | Status | Rep |
|---|---|---|
| DroidCollection, GPTZero, ZeroGPT results per model per repo | P: detectors per repo (`repo_level.csv`); GPTZero/ZeroGPT **code** kit prepared, never filled | kit not mentioned |
| % AI code per repo, file by file; then style conventions | P: file-level scores; 16 text features (4 Nov); no per-repo % (rightly) | 6.4–6.5 |
| Weighted equation with chosen weights | N (BinoDroid's learned weights predate it) | no |
| CSV per model / repo / style parameter | D | App. C (implicit) |
| Dead code via SonarQube; add reliability / maintainability / security / bugs per file | D (`sonar_file_measures.csv`) | 6.4 ("unrelated") |
| Script through bots file by file; "why use llama?" | P (Llama-3.2-3B was a D2 generator; not explained) | no |
| Older repos alongside current | P (2022 only) | yes |
| SonarQube data into another CSV | D | — |
| Small labelled sample (50 human / 50 AI, DroidCollection) as ground truth | **N as an accuracy test.** DroidCollection was used only for mixing, with pools chosen by DroidDetect's own score | not stated as unmet |
| Repo as a whole across years 2018, 2023–2026 | P (2018 missing) | yes |
| Upload CSVs to GitHub and OneDrive | GitHub: P (`d2-v3` / `pr-overlap` merged to origin/dev; later work unpushed); OneDrive: unknown | App. C (partly) |

**23 Oct (Discord)**

| Request | Status | Rep |
|---|---|---|
| Capture PR rework as a style feature | D (file overlap) | 6.3 |
| Git blame / rewritten-within-weeks | N for rework; git-history features exist (4 Nov) | Future Work |
| PR count over term / burn-up | P (half-ratio, weekly slope) | 6.3 (one line) |
| Baseline; separate fixes / refactors from AI re-do | P (2022 baseline; no separation) | yes |
| "Identify assumptions / cases it can't handle" | D (`pr_overlap/ASSUMPTIONS.md`) | one sentence only |

**29 Oct (notes screenshot)**

| Request | Status | Rep |
|---|---|---|
| Email Scott / Gema for 2018–21 and summer 2026 | Blocked (emailed) | yes |
| How detectors work, feature by feature | D | 4.4, 6.5 |
| Change thresholds to match; intersection | D | 6.4–6.5 |
| .py files with set size | D | yes |
| What tools miss / how to manipulate | D | 6.5, 7.4 |
| 2022 reads as 0 | P | 6.5 |
| **Testing vs src** | **D, omitted** (`test_vs_src_*.csv`: no consistent direction) | missing |
| **Git blame / history pre vs post AI** | **D, omitted** (lines per commit 55 → 260; existing-file touches 0.81/0.63/0.67/0.80/0.86; deleted/added; duplication not higher post-AI) | Future Work wrongly implies not analysed |
| Means, medians, **SDs** | D in CSVs; SDs not in report | partly |
| Enumeration before filters | D | Table 1 note |
| Formulas; **threshold graphs** | D (`figs/threshold_curves_*`); graphs not in report | partly |
| File level per year | D | yes |
| Two line plots (comments / strict), inverted Binoculars | D | Fig. 3 |
| Why old repos are classed as AI | P | 6.5 |

**6 Nov**

| Request | Status | Rep |
|---|---|---|
| Different Binoculars model? Is it Qwen? | P: Gurkirn's DeepSeek-pair script written, not run | not mentioned |
| Don't invert; comment-variant graphs (3 versions) | D | 6.5, Table 9, Fig. 4 |
| What is Ghostbuster? Is Binoculars for text or code? | D in CODE_DETECTORS.md | Ghostbuster not mentioned; Binoculars yes |
| Run DroidCollection through both detectors | **N** (script prepared, not run) | stated honestly |
| Other open-source code detectors | D (research only) | Table 3 (uncited) |
| Per-file graph per year, .py only, three clusters | D (`feedback2/figs/droid_per_file_*`) | **not shown** |
| Cumulative graphs (overall + per comment style); understand ECDF | D | Fig. 4, eq. 14 |

**18 Nov:** all 8 notes done (Parts A–D) and reported. The SLOC boxplot / histogram was requested but appears only as medians in the text; add `partA/figs/sloc_boxplot_by_year.png`.

**25 Nov:** docstrings vs inline (N); human-first mixing (N); "report updated throughout / overall story" (P: Section 5 does this, but it omits D2 and misdates / misattributes some changes).

### 2.3 False or inaccurate statements about what was done and when

1. **Change 2** says the ensemble "was written and unit-tested … The benchmark depended on pre-2022 COSC 499 code, which was … never received". In fact D2 built the benchmark from 47 public pre-2022 repos with local generators (`d2-v2` commits `9024e5f`, `514afc1`, `619f7b2` "describe the human benchmark source as public repos"), ran the gate, and the gate failed. The AUROC 0.97 "design rule" is from Gurkirn's 15 Oct end-to-end test and is fine to keep as an aside.
2. **Change 2:** "Following the 21 October meeting, the project instead ran two available detectors." The two-detector choice was made on 19 Oct (message 10-19 18:54), and both were already run in D2. What the 21 Oct meeting changed was the *unit* (every file, per repo, with Sonar per file).
3. **Table 3** rows for Fast-DetectGPT, the stylometric classifier, and "Nothing in the Not run rows was executed on student data" are false. Log-likelihood, log-rank and entropy scorers are missing from the table.
4. **Change 1** says the 7 Oct feedback was answered by going to 48 tests. The notes say "use less".
5. **§1.3:** "RQ1 and RQ2 were the original scope (course Deliverables 1 and 2)". The course outline's D2 is "Implement and compare techniques to detect AI usage", which is RQ3. D3 (timestamped metrics) and D4 (process mining) are not addressed except as future work; say so explicitly.
6. **Appendix C:**
   - "Scripts 00–11 build the cohort comparison": scripts 09–19 (cohort comparison, AI tool, figures, report builder, pre-AI, layer 3, bias check) exist only on the **local, unpushed** branches `d2-ai-detection-year-comparison` and `d2-v2`. They are not on `feat/feedback3`, `dev` or origin.
   - "Work after 4 November is on local branches … not pushed" is true, but incomplete. The D2 branches are also unpushed, and local `dev` is 19 commits behind `origin/dev`.
   - Scripts 31, 33 and 34 do not exist in the repo (33 and 34 were Gurkirn's, not copied in). The ranges are fine but should say so.
7. **Future Work:** "Only Python git-history features exist so far" implies they were not analysed. They were analysed on 4 Nov and should be reported.
8. **"Binoculars … dropped 6 Nov":** correct (feedback2 README). Also say that a DeepSeek-pair replacement and the DroidCollection evaluation were prepared by Gurkirn but not run.
9. **Stage dates:** Stage 4 "6–18 Nov" is OK. The comment variants were *finished* on 17 Nov, which App. B calls 18 Nov.
10. **"Earlier cohorts … requested … but never received":** consistent with the 4 Nov and 24 Nov READMEs. Reconcile it with the 2 Nov "invites to all the new repos from Bowen".
11. **"Hui (2026) Metrics":** Discord notes (7 Oct) say Anubhav Gupta wrote it. The PDF (`~/Downloads/Metrics.pdf`, dated 20 May 2026) has no author and is a methods section from an LLM-code study, not a "course document".

---

## 3. Internal consistency, methods, statistics, overclaims, equations

**Equations** (extracted from OMML in `docx/word/document.xml`):
- (1), (2), (5)–(17) are correct.
- (3) MI: correct form. Note that Radon takes C as the comment percentage converted to radians, and that with `multi=True` docstrings count as comments, which contradicts "Radon counts only # comments" for MI.
- (4) is **wrong**: see M3.
- (8) matches the official Binoculars implementation (performer log-PPL over cross-PPL). The paper's own notation puts the observer in the numerator; a footnote would help.
- (17): ICC excludes the year variance from the denominator. This is consistent with "once year is accounted for", but say that the year shares come from the SS decomposition while the ICC comes from the mixed model.

**Inconsistencies**
- The abstract's five stages (cohort / traces / detectors / Python / mixing) do not match Table 5 and the §6 headings (Stage 2 = traces + detectors; 3 = Python band; 4 = comment variants; 5 = size, mixing, comment text).
- Table 4 lists epsilon-squared, which is never reported.
- Table 1 places "Extended set … PR overlap", but Table 7 uses 3 repos for 2022 (the `database` repo has one PR).
- 6.1 "Among public repositories" contradicts the D2 rerun covering all 68 (M9).
- Figure 3 shows inverted Binoculars while Change 5 says the supervisor asked for non-inverted plots. That is fine historically, but say so in the caption.
- Table 8 includes HTML and CSS, which the run flagged as `detector_language_supported = no`; add that to the note. HTML's 0.988 is meaningless.
- 7.4 "2.6 issues per KLOC against 14.7 or more": 14.7 is the median over all 68 repos, not the 57-repo set used elsewhere.

**Statistics**
- Degenerate bootstrap CIs [+1.00, +1.00]. Report "δ = 1 (complete separation; percentile bootstrap degenerate)".
- Decision rule "moderate = KW and trend both < 0.05 uncorrected" is ad hoc. Fine, but call it a team convention and note that trend p is uncorrected in Table 13.
- 6.2 / 7.1: "repositories with and without traces do not differ" is based on 13 vs 7 repos with p = 0.31. Say "no detectable difference (low power)".
- 6.7: "All changes are significant (Wilcoxon p < 0.05)" with n = 200 includes +0.0008. Report effect sizes; drop the blanket significance claim.
- File-level KS, AUC and Spearman are already flagged as optimistic. AUC "2022 vs later" in the band is one 2022 project, so it confounds project with year.
- The mixing pools were selected by DroidDetect's own score. 22% of the "AI" base files are human-labelled in DroidCollection, so part of the stickiness may be the detector's prior on those files. Report the MACHINE-labelled subset (116 files) separately; the breakdown CSV has it.
- 6.6 "project explains about as much as its year": 2022 and 2026 confound year with project. Lead with the 2023–2025 shares.

**Overclaims and wording**
- 6.2 "far too sparse to explain a threefold increase in code" and 7.1 RQ2 "too few commits to account for the cohort differences": traces are a declared lower bound, so their sparsity cannot bound AI's contribution. Replace with: "Traces are too sparse to measure how much of the 2025 code was AI-assisted; they show presence, not extent."
- "pre-ChatGPT 2022" is correct, but parts of the text read "before AI tools became available" (6.3, RQ3 wording). The 2022 summer repos ran 25 May – 21 Aug 2022, spanning Copilot GA (21 Jun 2022, free for students); `hot-desking-deploy` started 19 Jul 2022. Say "pre-ChatGPT" consistently and add this threat to §8.
- 6.7 "DroidCollection test split, which DroidDetect was not trained on" is right but needs the limitation clause next to it, not only in §8.
- 2.3: "relationship depends strongly on context and on code size (Chowdhury et al., 2022)". Chowdhury et al. found metrics informative *beyond* size. Suggested wording: "Code metrics predict maintenance effort beyond size alone (Chowdhury et al., 2022), but they can disagree with developers' own judgement (Pantiuchina et al., 2018)."
- 6.1 "fewer bugs … per line": bugs per KLOC is *moderate* (Holm 0.218) in the 48-test family. Only the NB rate model is significant. The abstract should say "lower bug and vulnerability rates in a size-adjusted model".
- **Missing sensitivity:** the D2 report showed that under SonarQube 26.10 the blocker+critical share result (8.7 / 10.4 / 23.3%) becomes 17.9 / 16.2 / 16.1%. The abstract's "more critical-severity issues" therefore depends on the rule set. Add one sentence and Table 1 of D2 to an appendix.

**Terminology:** "AI-era", "post-AI", "pre-AI" and "pre-ChatGPT" are mixed. Fix one term. "Big comment" is defined well. Use "probability" vs "score" consistently for DroidDetect.

---

## 4. Citations

- **In-text ↔ list:** all 32 author–date citations have entries. PyCQA (n.d.) and Pylint Contributors (n.d.) are listed but never cited in author–date form; cite them in Table 2's note.
- **Verified online:**
  - Ji et al. 2026: title and authors match. Now accepted to *Journal of Systems and Software*; update when the DOI exists. The claim "proxy studies cannot verify labels" matches the abstract. "Comments and code need to be treated separately" (7.3) is a mild stretch: they report them separately and find different trends.
  - Watanabe et al. 2025: 567 PRs, 157 projects, 83.8% vs 91.0% (body text) ✓.
  - Cotroneo et al. 2025: ISSRE pp. 252–263, DOI ✓; claims match the abstract.
  - Orel et al. 2025: EMNLP pp. 31263–31289, DOI ✓; "over one million, 43 models, seven languages" ✓.
  - Suh et al. 2025: ICSE pp. 859–871, DOI ✓.
- **Plausible, not checked online:** Prather 2023 (the "20 countries" claim), Hans 2024 (pages), Shi 2025 (cited via arXiv; give ICSE pages/DOI), Nguyen 2024, Idialu 2024 (F1 0.91), Gitinabard 2020, Kalliamvakou 2014, Campbell 2018, Romano 2006 (the 0.147 / 0.33 / 0.474 thresholds are standard), and the classical statistics references.
- **Nothing appears fabricated.**
- **Attribution:** "Hui, B. (2026). Metrics": see 2.3(11). Confirm the author with Dr. Hui (probably Gupta, A.) and describe it as an unpublished manuscript.
- **Missing references** for named tools and methods: Fast-DetectGPT (Bao et al., 2024), ATC, CodeGPTSensor, CoDet-M4, Ghostbuster (Verma et al., 2024), Qwen2.5-Coder (Hui, Binyuan et al., 2024), ModernBERT (Warner et al., 2024), DroidDetect model card, ZeroGPT, GPTZero, Terpstra (1952), Cochran (1954), vulture. If D2 is included, also AIDev, Antinyan et al. (2017) and Börstler et al. (2023).
- **Style:** APA 7 author–date throughout is consistent. SE venues (MSR, ICSE-SEET, EMSE) use numeric IEEE/ACM style. Pick based on the target venue.

---

## 5. Publication polish, compliance and privacy

**Layout** (LibreOffice render; check in Word before acting on these):
- The contents spills onto a second page with five lines. Tighten it or use one page.
- Front-matter pages are numbered 2–3, and the body restarts at 1. Use roman numerals (i–iii) for the front matter.
- TOC page numbers are stale in the render: References is listed at 25 but is at 28; Appendix A at 28 vs 30; §8 at 24 vs 26. Update fields in Word (F9) and recheck.
- The Appendix B heading is orphaned at the bottom of p. 32.
- Tables 13 and 15 break across pages. The repeat header row works for 13; check 15.
- 38 pages in total.

**Figures:** Figures 4 and 6–8 have axis and legend text around 5–6 pt at print size. Figure 1 has overlapping value labels in several panels. There is no tech-stack figure even though the 7 Oct feedback asked for one. Export at ≥ 300 dpi with ≥ 8 pt text, and use full width for 4/6/7/8.

**Front and back matter missing:**
- Acknowledgements: Dr. Hui; Anubhav Gupta; course staff (Scott, Gema) for data requests; TAs for the PR-rework observation.
- Author contributions (CRediT). Gabriel did the pipeline, scoring and most analyses; Gurkirn did the D1 draft, D1 revision, comment-variant code, meeting notes and this draft. Agree the wording together.
- Ethics statement: the 29 Sep review already asked whether REB approval or an exemption is needed for mining student coursework. State the basis (course-owned organisations, supervisor access, pseudonymisation, no individual-level reporting), or that REB status is pending with Dr. Hui.
- AI-use disclosure: required in spirit, and ironic to omit in a paper about AI detection. Pipeline code, reports and this draft were produced with Claude (commits, message logs). The D1 "Acknowledgement of AI Assistance" section was removed on 29 Sep. Check UBC Okanagan / course policy and add a short statement.
- Data and code availability: repo URL (private?), which branches, and what can or cannot be shared (student code).
- List of abbreviations (optional).

**Length and venue:**
- The abstract is about 330 words; trim to ≤ 250.
- For a venue paper (8–10 pp.), move Table 13, Appendix B and Section 5's change narrative into supplementary material, and merge Tables 2–4.

**Privacy:**
- Appendix D maps pseudonyms to real repository names. Several names contain possible personal names or nicknames, and the 2022 names identify an external client project. Keep the key as a **separate file for the supervisor**, not in the report, even in the supervisor copy, since reports get forwarded.
- `results/feedback/history_commit_level.csv` (tracked on unpushed branches) contains committed author names (294 unique). This contradicts §3.2. Hash or drop the column before any push.
- `results/feedback3/partD/texts/*.txt` (tracked) hold verbatim student comments; 9 contain "@" or "author". Keep them out of any public push.
- Student comment text was submitted to ZeroGPT and GPTZero (third-party commercial services) through browser automation. Disclose this in §3.2 / Ethics; it is a data-handling decision that the supervisor should have approved.
- The `variant_failures.csv` and partD notes include repo names. That is fine internally.

---

## 6. Prioritised suggestions

### Must fix before submitting

| # | Fix | Effort |
|---|---|---|
| 1 | **Restore the D2 work.** Add a short §6.x "Stage 1b: Building and validating a detector (D2, 19–21 Oct)": BinoDroid, benchmark v2, leak check, gate table (from `d2-v2:results/ai_validation_gate.csv`), outcome "every scorer failed criterion 3 (AI-traced student code); estimates unvalidated", and the bias check (2.3% public human vs 11.3 / 25.0 / 8.1% student functions). Rewrite Change 2 and Table 3. Suggested Change 2 opener: "The revised Deliverable 1 designed an ensemble detector. For Deliverable 2 (20 Oct) we built it (BinoDroid), trained and tested it on 727 pairs of functions from 47 public repositories written before June 2022 and their local-model counterparts, and applied a three-part validation gate to ten scorers. All ten separated the benchmark to some degree (AUROC 0.66–0.90) but none ranked AI-traced student code above other student code (AUROC 0.32–0.56), so no AI-share estimate was reported. After the 21 October meeting, the project moved from function-level validation to scoring every file …" | 3–4 h |
| 2 | Add the **pre-2022 public-repository comparison** (D2 Table 10 and Figure 7) to RQ1, plus the **SonarQube 26.10 sensitivity** sentence. This answers the D1 grader's comment. | 1.5 h |
| 3 | Resolve the **48 vs 11 metrics** conflict with the 7 Oct feedback. Either present D2's 11 headline metrics with the rest as exploratory, or explicitly justify 48. Then rebuild Tables 6 and 13 from the raw-data rerun (`d2-v2:results/cohort_tests.csv`, 51 tests, or the 48-test subset). Update "1.4 h" → "1.3 h" and Holm values (M1). | 2–3 h |
| 4 | AI traces: use **53 / 19** (reproducible), or add Clawdbot to `08_process_metrics.py`, rerun, and cite the commit. Never mix the two. | 30 min |
| 5 | Fix **Eq. (4)** to `comment % = comment lines / SLOC × 100` (and Report-Guide). | 5 min |
| 6 | Fix §6.7 comment numbers to the **165-file** values, or relabel Figure 7 to 200 files (M4). Replace "All changes are significant" with effect sizes. | 20 min |
| 7 | Replace the dead-code sentence with D2's SonarQube-set numbers (2.81 / 2.48 / 0.56 per KLOC; RR 0.14 [0.07, 0.25]; the unused-import / Python-rule caveat), or document the source of 4.2 / 0.65 / −0.52 (M5). | 30 min |
| 8 | Correct false process statements: Change 2 date/decision, Table 3 "Not run", §1.3 deliverable mapping, App. C script and branch statement (09–19 on unpushed `d2-v2` / `d2-ai-detection-year-comparison`), "entered by hand", "Nov 18". | 1 h |
| 9 | Add **ethics, AI-use disclosure, author contributions, acknowledgements, data availability**. Remove Appendix D from the document and send the key separately. Disclose the third-party detector use. | 1.5 h |
| 10 | Reword the trace overclaims (6.2, 7.1) and the 2022 "pre-AI" wording; add the Copilot-GA overlap threat to §8. | 30 min |
| 11 | Fix the Hui (2026) attribution after asking Dr. Hui; fix the Chowdhury paraphrase. | 15 min |

### Should fix

| # | Fix | Effort |
|---|---|---|
| 12 | Add the **git-history** results (4 Nov table: lines per commit 55/84/111/155/260; existing-file share; deleted/added; duplication) as §6.3b, and **test vs src** (one paragraph: no consistent direction). Update Future Work. | 1.5 h |
| 13 | Add the SLOC boxplot (`partA/figs/sloc_boxplot_by_year.png`), a tech-stack figure (D2 `fig3_frameworks`, all 68 repos; note Docker 92% in 2024), one threshold-curve figure, and a per-file-per-year figure (or put them in an appendix). | 1 h |
| 14 | Add means and SDs next to medians (Table 13 or a supplement), as asked on 7 Oct and 29 Oct. | 1 h |
| 15 | Mention unmet requests explicitly in §9 / §8: GPTZero/ZeroGPT on code (kit never filled), 50/50 labelled DroidCollection accuracy check, weighted equation, alternative Binoculars pair (script prepared), Ghostbuster (researched, text-only), git-blame rework. | 30 min |
| 16 | Align the abstract's stage numbering with Table 5; trim the abstract to ≤ 250 words; drop "epsilon-squared" or report it; report degenerate δ CIs honestly; add the HTML/CSS "unsupported" note to Table 8. | 45 min |
| 17 | Add missing references (Fast-DetectGPT, Ghostbuster, Qwen2.5-Coder, ModernBERT, Terpstra, Cochran, vulture, ZeroGPT/GPTZero as software) and update Ji et al. to JSS. | 45 min |
| 18 | Clarify "requested but never received" vs the 2 Nov "new repos from Bowen". | 10 min |
| 19 | Mixing: report the MACHINE_GENERATED-label subset (116 base files) alongside all 200. | 30 min |
| 20 | Before any push: strip `author` from `history_commit_level.csv` and keep `partD/texts` out of public remotes. | 20 min |

### Nice to have

- Roman-numbered front matter; one-page TOC; update fields; ≥ 8 pt figure text; fix Figure 1 label overlap; keep Appendix B heading with its table.
- A one-paragraph "Mapping to course deliverables" box (D1–D4 → sections; what of D3/D4 was not done).
- Credit the 23 Oct Discord exchange (the file-overlap design and the "identify assumptions" instruction) and summarise `ASSUMPTIONS.md` in 4.2.
- Decide on target-venue style (numeric citations, ≤ 10 pages, supplementary appendix).
- Run Binoculars (a *prose* detector, already local) on the comment-only texts as a second, automatable comment detector. This answers "run all files" for the 25 Nov comment split without manual ZeroGPT entry.

---

## 7. The two 25 Nov experiments (planned for 2 Dec)

**Status:** no outputs exist. Nothing under `REPO` (excluding `.git`, `.venv` and clones), on Desktop, in Downloads or in the GoodNotes Drive folder changed after 25 Nov. The newest commit is `3dae5b0` (24 Nov). The report's Future Work statement ("neither has been done") is currently accurate. If they are run today:

1. **Human-first mixing** ("start with all human code and then add AI code … compare both ways").
   - Base: about 200 files from the human pool (≤ 0.05, ideally also `HUMAN_GENERATED` by label).
   - Add AI material from the AI pool, preferably the `MACHINE_GENERATED`-labelled subset to avoid circularity, at 10/25/50/75% of final SLOC, append and splice.
   - Reuse `52`/`55` with the roles swapped (new scripts `57_dc_reverse_mixes.py` / `58_dc_reverse_analysis.py`).
   - Slot in:
     - add columns or a Table 10b "Mean p(AI) as AI code is added to human files" and a second panel in Figure 6;
     - one paragraph at the end of §6.7 comparing the two directions. The key quantity is the asymmetry: how fast the score jumps when a little AI code is added. That directly tests "presence vs proportion";
     - add a Stage 6 row in Table 5 (25 Nov – 2 Dec) and a "Change 7" paragraph;
     - update the abstract sentence, RQ4 in 7.1, Table 12 "not a proportion", and delete the Future Work bullet.
2. **Docstrings vs inline comments, separately** ("run all files → smallest # common across all years; … how big the files are").
   - Extract docstrings and inline comments as separate texts.
   - Sample n = the smallest per-year count with both types present. The 2022 Python set has 76 files, so n is probably ≤ 50 per year.
   - Score each with the comment detector. ZeroGPT is manual; local Binoculars on prose is automatable for all files.
   - Stratify by text length (short / long).
   - Slot in as Table 11b and a paragraph in §6.8 ("Docstrings and inline comments scored separately"), and update the abstract's ZeroGPT sentence and the RQ3 answer. Keep the existing caveat that the most-commented-file sample is non-random.

If either is not finished by submission, leave the current Future Work bullet. Do not describe partial runs as results.
