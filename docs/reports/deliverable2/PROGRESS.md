# COSC 448 D2 — progress log

## Section 0 — manual steps
- Step A preflight: PASS. Disk 184 GB free; gh logged in with access to COSC-499-W2023/W2024/W2025; Java 17.0.16; LibreOffice 26.8; SonarQube zip present; repos 22/26/20; Python 3.14.0; sonar-scanner 8.1.0.6389; `.env` exists.
- Note: repo is on branch `fix/codex-review` with 4 uncommitted modified files (docs/process_metrics.md, scripts/07_github_api.py, scripts/08_process_metrics.py, tests/test_process_metrics.py). Needs a decision before Phase 1 checks out `main`.
- Step B.1-2 (SonarQube install/start): DONE. Unzipped to ~/sonarqube/sonarqube-26.10.0.133078. The bundled JRE is trimmed (no jdk.attach, Elasticsearch fails), so I ran `brew install openjdk@21` and start with SONAR_JAVA_PATH=/opt/homebrew/opt/openjdk@21/bin/java. Status UP, version 26.10.0.133078.
- Step B.3-6: DONE. User logged in, created a User Token, stored it in .env. Verified: /api/authentication/validate 200 (valid), /api/ce/activity 200. Token never printed.
- Step C: DONE (stash approved, HF downloads approved, caffeinate running, no push/email/Canvas).

Section 0 complete — Mon 19 Oct 2026 20:04


## Decisions
- Local/remote `main` (71a470c) lacks the process-metrics work; commit 3a5ee4a is the tip of `dev`. Branch `d2-ai-detection-year-comparison` was created from 3a5ee4a. WIP from fix/codex-review is in `git stash@{0}` ("pre-d2 wip on fix/codex-review").
- Commits carry no Claude-Session / Co-Authored-By trailers (plan + commit-msg hook forbid them; overrides the default attribution reminder).

## Phase 0 — results (Mon 19 Oct)
- 26.10 re-scan: 68/68 scanned OK (logs/sonar_scan_run_2610.log), exported, merged (results/results.csv). 26.9 results kept in results/baseline_sonar269/. Committed 86e795b.
- Branch d2-ai-detection-year-comparison: Gurkirn's patch applied (README conflict resolved keeping both sides), author kept (Gurkirn Kaur), Co-Authored-By/Claude-Session trailers removed. 65 tests pass.
- **SonarQube version sensitivity (STOP rule 4 triggered).** Size measures identical (ncloc, lines, functions, complexity; vulnerabilities identical, Spearman 1.0). Everything rule-count-based changes a lot: median smells/KLOC 20.5/19.1/13.7 -> 1.4/1.7/0.8; issues/KLOC 26/21/14 -> 4.9/6.0/1.5; bugs/KLOC 1.25/1.19/0.53 -> 2.10/1.84/0.60; blocker+critical share 8.7/10.4/23.3 % -> 17.9/16.2/16.1 % (the D1 "2025 stands out" finding disappears); NB rate ratio 2025 vs 2023: smells 0.78 (p 0.19) -> 0.41 (p 0.0004); reliability (MQR) 0.55 (p 0.095) -> 0.33 (p 6e-7); severe issues 1.40 (p 0.098) -> 0.27 (p 8e-7). Per-repo Spearman 26.9 vs 26.10: bugs 0.67, smells 0.53, violations 0.46.
- Cause: all CE tasks succeeded and plugins are loaded; the 26.10 default quality profile is "Sonar way core" (python 232 rules, js 199, ts 198, java 274), leaner than D1's default; "Sonar way extended/comprehensive" (python 266/407) also exist.

## Decision (user): Option 1 — fetch SonarQube 26.9.0 and re-scan; keep 26.10 as a sensitivity analysis
- 26.9.0 zip downloading to ~/sonarqube-269/dl. After it is unzipped, 26.10 is stopped and 26.9 started on :9000; the user must log in and create a token again (fresh DB), then 03/04/06 re-run. The 26.10 results stay in results/sonar_2610/ (copy made before overwrite).

## Phase 1.4 — 56 vs 53 traced commits
- Re-running the committed `scripts/08_process_metrics.py` reproduces `results/ai_signals.csv` exactly: traced commits 0 / 0 / 53 (2023/2024/2025), 12 repos with traced > 0. The D1 appendix (and Gurkirn's `ai_signals_report.csv`) sums to 56: the per-repo values for three 2025 repos are +1 (appendix 9,9,8,7 vs code 9,8,7,6 for the four largest). The appendix is therefore stale; the report uses the code's 53.
- Re-running 08 changed 8 process_metrics rows slightly (rev_rounds_mean, col_authors_per_pr, ...: second decimals; no headline metric). Reverted to the committed D1 data to stay consistent with it.
- 26.9.0 started at 20:28 on :9000 (fresh DB). Waiting on user: log in, new User Token, store in .env.
- Phase 1.3 done (real process_metrics/ai_signals via common.load_process; HEADLINE tiers + Holm over 13; sd/skew in summary; report CSVs removed). Phase 2.4 code done: config/dead_code_rules.csv, 04c_dead_code.py, 05b_vulture.py (40 py repos), docs/dead_code.md; rule keys verified on 26.9.0; S125/S1172 excluded from headline because off for JS/TS in default profile. Tests: 76 pass.

## Phase 0/2 — SonarQube 26.9.0 rescan DONE (Mon 19 Oct)
- 26.9.0 rescan (68/68 ok) reproduces the original D1 data exactly: all 70 numeric measures identical for all 68 repos. 26.10 results kept in results/sonar_2610/ (sensitivity analysis: default quality profile "Sonar way core" is leaner than 26.9 "Sonar way"; Spearman per repo 0.44-0.67 for rule-count measures; severe-share finding disappears under 26.10).
- Headline tests (Holm over 13): stand out = ncloc, all lines, bugs/KLOC (RR 0.20; Holm p .042), vulns/KLOC, dead code/KLOC (2.81/2.48/0.56 per KLOC), severe share (8.7/10.4/23.3 %), cx/KLOC, PRs/week, multi-author PRs; moderate = reliability MQR/KLOC (Holm .041 on KW; NB model p .38 Holm), time to merge (Holm .045 over 13; not significant under Holm over all 49); weak/none = smells/KLOC, first review.
- NOTE time to merge: plan expected "not significant"; with Holm over the 13 headline tests KW p_holm = 0.045. Reported as it is, with the all-49 Holm column also shown.
- 2025 severe share: 77.6 % of blocker+critical issues are 2 Python rules (python:S3776 cognitive complexity 50.2 %, python:S1192 duplicated string literals 27.4 %); 19/20 2025 repos are Python => language confound.
- 12_repo_codes.py: 68 codes recovered from D1 Appendix A; verified 68/68 against Appendix C (commits+span). Primary language = largest GitHub language excluding HTML/CSS/notebooks/shell (differs from GitHub's raw primary_language for 6 repos).
- 01b_tech_stack on all 68 local clones: 21/26/20 repos with technologies (2024 now complete). Fixed UTF-16 manifest crash.
- Phase 0.4: torch 2.14.1 + transformers 5.20.0 + mlx-lm installed; MPS available. ai_detect/device.py (cuda>mps>cpu, fp16 on mps, PYTORCH_ENABLE_MPS_FALLBACK=1). Smoke: Binoculars pair fp16/MPS vs fp32/CPU corr>0.9998, 4x faster (20 units 26 s incl. load). DroidDetect Base-Binary and Large-Binary load (2 classes); Large scores 20 units in 1.7 s.
- Note: a Node dev server (user's, pid 30617) listens on IPv6 *:8080; mlx servers use 127.0.0.1:8080 (Qwen2.5-Coder-7B-Instruct-4bit) and 127.0.0.1:8081 (Llama-3.2-3B-Instruct-4bit, non-Qwen generator for diversity). Always address them as http://127.0.0.1:PORT/v1. ~30-35 tok/s each.

## Phase 3 — benchmark data (in progress, Mon 19 Oct evening)
- Human (pre-2022) source: 47 external public repos (15 Python, 16 JavaScript, 16 TypeScript; see config/ai_human_repos.txt; 106/154/60 search hits for Py/JS/TS, 16 drawn per language with random.seed(448); 1 failed to clone), cloned with full history to data/external/human/ (untracked). 4,771 units whose every line was authored before 2022-06-21 (git blame). 27 of 47 have no licence (read locally, nothing redistributed).
- AI counterparts: Qwen2.5-Coder-7B-Instruct-4bit (mlx) and Llama-3.2-3B-Instruct-4bit (non-Qwen, for diversity), modes reimplement/complete/refine (reimplement only for functions), T=0.7, 800 human units (<=30 per repo, <=80 SLOC) -> up to 800 counterparts; generations cached in data/ai/generations.jsonl.
- Real in-the-wild AI code: AIDev (hao-li/AIDev, CC-BY-4.0, ungated; verified). Added lines from commits authored by the agent's own bot account (Copilot, Devin, Cursor, Jules; Codex and Claude Code left out because their commits carry human names), permissive-licence repos, Py/JS/TS, no tests: 540 window units, 4 agents x 150 cap (results/ai_wild_selection.csv).
- Leakage guard: every text is dedented/tab-expanded/rstripped (benchmark.normalize_text) before any detector, so leading indentation of class methods cannot separate human from model output.
- Pipeline additions: sample stage (<=120 random student units per repo + traced-only extras flagged in_random=False), held-out external human control set, gate (ev.gate: AUROC CI lo > .75, TPR@5%FPR >= .5, traced AUROC CI lo > .6; written to results/ai_validation_gate.csv), estimate refuses to write 'validated' shares if the gate fails (--exploratory labels them unvalidated).

## Phase 6.5 — citations verified (Mon 19 Oct)
- arXiv abs pages checked (titles, authors, dates match): Suh 2411.04299 (Nov 2024; ICSE 2025 research track per conf.researchr.org, 5 authors), Orel 2507.10583 (Droid; EMNLP 2025 main, DOI 10.18653/v1/2025.emnlp-main.1593), Ji 2607.01867 (Jul 2026), Shi 2401.06461 (ICSE 2025 research track too: update reference from "arXiv" to ICSE 2025), Hans 2401.12070, Bao 2310.05130, Watanabe 2509.14745 (arXiv preprint only).
- Crossref: Idialu et al., MSR 2024, doi 10.1145/3643991.3644926 OK; Nguyen et al., GPTSniffer, J. Systems and Software 2024, doi 10.1016/j.jss.2024.112059 OK.
- Not individually re-verified: Hans (ICML 2024) and Bao (ICLR 2024) venue lines (well-known; titles/authors verified via arXiv); the older statistics references were carried over from D1/Gurkirn's revision unchanged.

## Phase 3 — DONE (Mon 19 Oct, evening). Stopped here on request; Phase 4 not started.
- Benchmark `data/ai/benchmark.jsonl.gz`: 1,600 units = 800 human + 800 AI (one counterpart per human unit). Split by group (original unit): train 480+480, val 160+160, test 160+160; 800 groups, 0 groups cross a split; every AI unit has its human original; 47 source repos (<= 20 human units each). Languages (per class): JS 267, Python 253, TS 252, C# 20, PHP 4, Rust 4. AI by generator x mode: Qwen2.5-Coder-7B 236 complete / 133 refine / 31 reimplement; Llama-3.2-3B 134 / 234 / 32 (reimplement is rare because only function units qualify). Median unit length after normalisation: human 33 lines, AI 29 (similar, so length is not a giveaway).
- Real AI: `data/ai/wild.jsonl.gz` 540 units (AIDev: Copilot, Cursor, Devin, Jules; 12 generator x language cells; results/ai_wild_selection.csv).
- Student sample `data/ai/sample.csv`: 7,949 random + 25 traced-only units from 67 repos (64,872 units in all; test files excluded). Traced units: 58 units in 4 repos (all 2025), 29 of them in the sample => the in-repo check is low-powered.
- Control `data/ai/control.jsonl.gz`: 800 held-out external pre-2022 human units (not in the benchmark) from 47 repos.
- MLX servers stopped (the node processes now on 8080/8081 are the user's own, untouched). SonarQube 26.9.0 is still running on :9000 (not needed any more; `~/sonarqube-269/sonarqube-26.9.0.129388/bin/macosx-universal-64/sonar.sh stop` with SONAR_JAVA_PATH=/opt/homebrew/opt/openjdk@21/bin/java).
- Tests: 102 pass. Git: branch d2-ai-detection-year-comparison, tree clean, no trailers, nothing pushed. `git stash@{0}` still holds the user's WIP from fix/codex-review.

## PICK UP HERE
Always: `cd ~/Desktop/cosc448-thesis`; keep the Mac awake (`caffeinate -dimsu`). Python is `.venv/bin/python`. The detectors run on MPS in float16 automatically (AI_DEVICE=cpu forces CPU).
Decided before seeing any result (do not change after): DroidDetect = project-droid/DroidDetect-Large-Binary; zero-shot = Binoculars with Qwen2.5-Coder-1.5B (observer) + 1.5B-Instruct (performer) plus loglik/logrank/entropy/Fast-DetectGPT from the same pass, `--n-perturb 0` (no DetectCodeGPT); stylometric = interpretable no-GPU baseline; gate = AUROC 95% CI lower bound > 0.75, TPR at 5% FPR >= 0.5, traced-vs-rest AUROC CI lower bound > 0.6 (results/ai_validation_gate.csv).

### Phase 4 — score (about 3 h, mostly the zero-shot detector; run in this order)
```
.venv/bin/python scripts/10_ai_detect.py score --detectors stylometric                          # ~1 min, CPU
.venv/bin/python scripts/10_ai_detect.py score --detectors droid                                # ~15-20 min for all ~10.9k units
.venv/bin/python scripts/10_ai_detect.py score --detectors zeroshot --n-perturb 0 --sets benchmark   # TIME THIS FIRST: 1,600 units, expect ~25-30 min
.venv/bin/python scripts/10_ai_detect.py score --detectors zeroshot --n-perturb 0 --sets wild,control  # 1,340 units, ~25 min
.venv/bin/python scripts/10_ai_detect.py score --detectors zeroshot --n-perturb 0 --sets repos        # 7,974 units, ~2-2.5 h  (run last; resumable only per set, so run it in the background with nohup)
.venv/bin/python scripts/10_ai_detect.py validate                                               # ~5 min; writes results/ai_detector_accuracy.csv, ai_validation_gate.csv, ai_detector_agreement.csv, data/ai/ensemble.pkl
```
Existing score files are skipped (add `--force` to redo). If the zero-shot timing is much worse than ~1 s/unit, cut the student sample (`10_ai_detect.py sample --cap 60`, then re-score the `repos` set) rather than loosening anything. If `validate` fails on real data expect small fixes: this stage has unit tests but has not yet been run end to end on real scores.
### Phase 5 — estimate (~10 min)
```
.venv/bin/python scripts/10_ai_detect.py estimate               # refuses unless the ensemble passed the gate
.venv/bin/python scripts/10_ai_detect.py estimate --exploratory # if the gate failed: writes the shares labelled "unvalidated (gate failed)"; report them that way or omit them
```
Writes results/ai_share_by_repo.csv, ai_share_by_year.csv (includes the external pre-2022 control row), ai_share_by_year_language.csv, ai_share_tests.csv, ai_share_vs_traces.csv. Never move a threshold to make the gate pass.
### Left after that
- Phase 6, the report (~4-5 h): write `scripts/13_build_report.py` using `scripts/report/docx_kit.py` (already renders the D1 formatting) on the base `INPUTS/COSC-448-metrics-report-revised.docx`; sections per plan 6.2; every number from results/*.csv; add `scripts/12_check_report_numbers.py` (parse the docx, assert headline numbers vs CSVs); `soffice --headless --convert-to pdf`, render every page to PNG and look at it; copy figures to OUTPUT/figures. Facts already established: see "Phase 0/2" and "Phase 6.5" above (SonarQube 26.9.0 reproduces D1; 26.10 sensitivity in results/sonar_version_comparison.csv; 53 traced commits not 56; time to merge Holm-13 p = .045; severe share driven by python:S3776/S1192; language confound table; citations verified).
- Phase 7 (~1.5 h): `DEMO_SCRIPT.md` (5 min, commands under 2 min each), `AI_DETECTION_SUMMARY.md`, final full test run, `git status` clean, print branch and commits. `DRAFT_MESSAGE_TO_ANUBHAV.md` is already written (draft only).
- Rough total remaining: about 3 h scoring (unattended) + 1 h validate/estimate checks + 4-5 h report + 1.5 h handover; the report's non-AI sections can be written while scoring runs.

## Phase 4 partial (2026-10-19)
Scored with the pre-registered choices unchanged (DroidDetect-Large-Binary, Binoculars Qwen2.5-Coder-1.5B + 1.5B-Instruct, `--n-perturb 0`). `caffeinate -dimsu` was already running. Logs in `logs/score_*.log`. Student code stayed on the machine; no validate/estimate run; report untouched.

| Detector | Sets | Time |
|---|---|---|
| stylometric | benchmark 1600, wild 540, control 800, repos 7974 | ~8 s total |
| droid (MPS) | benchmark 1600 / wild 540 / control 800 / repos 7974 | 103 s / 24 s / 38 s / 430 s |
| zeroshot (n-perturb 0) | benchmark 1600 / wild 540 / control 800 | 496 s / 159 s / 236 s |

Zero-shot timing on 50 benchmark units: 15.6 s = **3.2 units/s** (model load ~12 s). Far faster than the plan's ~1 s/unit worst case, so the `repos` set (7,974 units) should take about 40-45 min, not 2-2.5 h. No need to cut the student sample.

Files written (`data/ai/scores/`): `stylometric__{benchmark,wild,control,repos}.csv`, `droid__{benchmark,wild,control,repos}.csv`, `zeroshot__{benchmark,wild,control}.csv`. Row counts match the set sizes (1600 / 540 / 800 / 7974); no all-NaN columns, no NaNs at all.

Code change: `unit_id` is a content hash, so identical text repeats (47 repeated ids in repos, 8 in wild; same text, same score). `merged_scores` did an outer merge on `unit_id`, which would have multiplied those rows in validate/estimate. It now keeps one row per id; the downstream left/inner merges onto the unit tables still give one row per unit. Test: `test_merged_scores_keeps_one_row_per_repeated_unit_id`. Full suite: `.venv/bin/python -m pytest tests` = 103 passed (plain `pytest` from the repo root also collects the student repos under data/repos and errors; use `tests`).

### Remaining
```
cd ~/Desktop/cosc448-thesis
nohup .venv/bin/python scripts/10_ai_detect.py score --detectors zeroshot --n-perturb 0 --sets repos > logs/score_zeroshot_repos.log 2>&1 &
.venv/bin/python scripts/10_ai_detect.py validate
.venv/bin/python scripts/10_ai_detect.py estimate        # or --exploratory if the gate failed
```

## Phase 4 complete (2026-10-20)
`zeroshot__repos.csv` written: 7974 units, 2648 s (~3.0 units/s), no NaNs. All 12 score files now exist. `validate` ran without errors (log: `logs/validate.log`); wrote `results/ai_detector_accuracy.csv`, `ai_validation_gate.csv`, `ai_detector_agreement.csv`, `data/ai/ensemble.pkl`. Nothing changed in code; thresholds and gate untouched.

**Gate FAILED** (ensemble: AUROC 0.854, CI lower 0.815 passes >0.75; TPR@5%FPR 0.488 < 0.5; traced-vs-rest AUROC 0.438, CI lower 0.176 < 0.6). Per detector: stylometric AUROC 0.848 / TPR 0.456 / traced 0.429; binoculars 0.669 / 0.156 / 0.500; droid 0.638 / 0.244 / 0.602 (traced CI lo 0.080); loglik/logrank/entropy AUROC ~0.59, traced ~0.75 (traced check passes only for these, which fail the benchmark AUROC check). Pattern: detectors separate the synthetic benchmark moderately but do not transfer to the traced in-repo AI units.
Per plan, estimate must be run with `--exploratory` (shares labelled "unvalidated (gate failed)") or omitted from the report. Phase 5 not run.

## Phase 5 complete (2026-10-20) — exploratory, UNVALIDATED
`estimate --exploratory` ran (log: `logs/estimate.log`); all outputs carry status "unvalidated (gate failed)". Wrote results/ai_share_by_repo.csv, ai_share_by_year.csv, ai_share_by_year_language.csv, ai_share_tests.csv, ai_share_vs_traces.csv.
Corrected AI share by year (95% CI): 2023 0.000 [0, 0.014]; 2024 0.067 [0, 0.133]; 2025 0.049 [0, 0.115]; external pre-2022 control 0.000 [0, 0]. Raw flagged share: 3.2% / 7.8% / 7.0% / 1.9%.
Tests (repo-level): Kruskal-Wallis p = .076; Jonckheere increasing p = .046; Cliff's delta 2025 vs 2023 = 0.34; no Dunn pair significant after adjustment (min p = .139).
These must be reported only as unvalidated (CIs include 0, gate failed, detectors do not recognise traced AI commits). Report/Phase 6 not started.

## Phase 6 and 7 complete (2026-10-20)
- Report: `COSC-448-D2-report.docx` (master) and `.pdf`: 33 pages = 27 body (through Next Steps) + 2 references + 4 appendices. Plan target was <= 27; the body meets it, the total does not (appendix B is 51 metrics, appendix C 68 repositories). Built by `scripts/13_build_report.py` on the D1-revision base (running head, styles kept); every number goes through `scripts/report/numbers.py` from `results/*.csv`; `scripts/12_check_report_numbers.py` reads the docx back and asserts the 13 headline rows, the AI facts, no placeholder text (tested, including a negative case). Every page of the PDF was rendered and looked at; fixes made for blank gaps, split tables, tiny figure text, figure legend overlap.
- Decisions: cohort CSVs were written at 4 significant digits (medians 10,950 instead of 10,952); changed 09 to 6 digits, re-ran (max relative change 5e-4, all text columns identical). Figure 3 (frameworks) now uses all repositories (manifests come from the local clones), 2023/2024/2025. Shi et al. reference updated to ICSE 2025; added Hui et al. (Qwen2.5-Coder, arXiv 2409.12186) and Li et al. (AIDev, arXiv 2507.15003), both checked on arXiv; vulture added. Report states the gate failed and that DetectCodeGPT and the UniXcoder classifier were not run.
- Headline numbers in the report: 24 of 51 tested metrics stand out, 9 moderate, 18 weak/none; time to merge Holm p .045 over 13 (.30 over all 51); severe share stands out under 26.9, not 26.10; 53 traced commits (0/2/13 repos); AI estimates unvalidated.
- Also written: `AI_DETECTION_SUMMARY.md`, `DEMO_SCRIPT.md` (commands timed, each < 20 s), `scripts/10b_ai_demo.py` (one repository by code), `figures/` copies (fig1-9), README and docs/ai_detection.md updates. `DRAFT_MESSAGE_TO_ANUBHAV.md` unchanged (draft only, not sent).
- Final: `pytest tests` = 106 passed; `git status` clean on d2-ai-detection-year-comparison; commits d54d9db, 97278d5 (and 7154e6f); nothing pushed; no trailers. `git stash@{0}` (WIP from fix/codex-review) untouched. Nothing uploaded or sent. The user uploads the PDF to Canvas.

## Review round (2026-10-20): two independent read-only reviews, fixes applied
- **Critical, fixed:** the "held-out" false-positive control overlapped the benchmark (681 of 800 units identical; the benchmark was rebuilt after the control was drawn; verified independently). `sample --control-only` now redraws the control excluding every benchmark unit id and text (`draw_control`), `validate` refuses an overlapping control (`control_overlap`), tests added. Control redrawn (800 units, 36 repos, overlap 0), rescored (stylometric, DroidDetect, zero-shot), `validate` and `estimate --exploratory` rerun: gate, ensemble weights, agreement and share tests identical; ensemble false-positive rate on the control 1.5 % (0.6-2.5 %), was 2.0 %; other detectors 2.4-4.6 %; control flagged share 1.3 %, was 1.9 %. Old control and old result CSVs kept in `data/ai/superseded/`.
- **Benchmark artefact, reported:** non-Python human units are 40-line windows cut mid-file (49 % unbalanced braces vs 7 % of AI units; 53 % exactly 40 lines vs 3 %; brace balance alone AUROC 0.70 on JS/TS test units); Python-only ensemble AUROC 0.84 (0.76-0.91). Benchmark AUROC 0.85 is partly an artefact. Not rebuilt (no time); stated in the report, summary, demo and docs.
- **Report corrections:** traced positives are 29 (of 58 existing; 4 random + 25 added), not 58; "validated" -> "tested"; "pre-registered" -> "pre-specified"; the control is described as a false-positive control only (not a pre-AI metrics comparison, stated as a limitation and next step); three detection rates explained; Rogan-Gladen over-correction (assumed FPR 5 % vs measured 3.1 % / 1.5 %) disclosed; Appendix B shows both Holm families; tier-2 metrics marked and the selection bias stated; language-effect and "solo effort" claims softened; DroidDetect claim made specific; all 7 uncited references now cited; every table and figure referenced in the text; definitions added (skewness, IQR, SD, Spearman, bootstrap, permutation, likelihood ratio, ROC/AUROC, log-rank/entropy, kappa, tools); F1 scales unified; Table 16 note fixed; Python share definitions reconciled; Table 2 other-language count.
- **Not done / open:** report is 35 pages (body 28 + 2 refs + 5 appendices; plan target 27); some blank gaps from non-splitting figures; no pre-AI code-metric comparison (external repos not scanned with SonarQube); DetectCodeGPT and UniXcoder fine-tune not run; the number checker compares the report to CSVs produced by the same pipeline (it cannot catch a wrong CSV); intervals for AI shares resample units not repositories.
- Tests: 107 passed. Commit: see `git log`. Nothing pushed.

## Plan v2 (Sonnet agent)
- Section 1 done: tagged d2-v1-backup at e6de07b, branch d2-v2 cut from it.

## Plan v2 final
### S0 (20 Oct, done)
Moved v1 scores (12 files), benchmark.jsonl.gz, ensemble.pkl(+json), stylometric.pkl to data/ai/superseded/v1/; copied results/ai_*.csv to data/ai/superseded/v1/results/ (results CSVs are tracked in git, so copied, not moved; they get regenerated). Left in place as inputs: units, sample.csv, traced_units.csv, wild.jsonl.gz, human_units.jsonl.gz, generations.jsonl, control.jsonl.gz (control to be redrawn after the benchmark is rebuilt). Fixed stale "COSC 499 cohorts" wording in docs and code docstrings (human code = 47 public repos).
### S1 (20 Oct, done) — METRIC_DEFINITIONS_AUDIT.md written
Checked against code, the live 26.9 server and the SonarQube metrics page. Findings: (A) per-KLOC denominator includes CSS/HTML/XML (34% of 2023 ncloc vs 5% of 2025); (B) bugs and reliability issues are different partitions (bugs+vulns+smells = violations exactly in 68/68 repos; MQR quality counts overlap); (C) high_impact_share numerator can double count; (D) dead code: no typescript:S1481 rule, python:S1128 in no profile, S1763 overlaps bugs; (E) cohort medians of per-repo medians, first review covers reviewed PRs only; (F) comments_per_pr includes bot comments; (G) statistics.md said 48 tests, is 51; (H) comment_lines_density on the server is comment/(ncloc+comment), the public doc page says lines. No computation was wrong; docs corrected (statistics, dead_code, metrics_mapping). Two fetched doc pages carried embedded instructions to send HTTP requests; ignored.
### S2/S3/S4/S5 first pass (20 Oct evening)
- Benchmark v2 leak check on the first draft FAILED (shape-only classifier test AUROC 0.71; limit 0.55): non-Python human units are mid-file 40-line windows whose first line stays indented and whose braces are unbalanced; truncating AI replies to the human length did not remove it (brace gap, indentation). Fix chosen: use whole functions in all three languages (tree-sitter JS/TS extraction added to units.py, tested), drop windows from the benchmark. Draft kept at data/ai/superseded/benchmark_v2_draft_leaky.jsonl.gz. v1 units, human units, sample, traced and control moved to superseded/v1 and regenerated.
- Added: local-only generator provider (refuses non-loopback URLs; v1 cache entries named openai: map to local:), split by repository, leak_check on normalised text, BinoDroid (scripts/ai_detect/binodroid.py, scripts/10c_binodroid.py), bd_* features in the zero-shot pass, DroidDetect logit+embedding export. 18 new tests.
- S5 done: 47/47 pre-2022 public repos scanned with SonarQube 26.9 (same exclusions/profile): results/preai_baseline.csv; comparison results/preai_vs_cohorts.csv, preai_languages.csv (14b). Pre-AI median ncloc 2,319 (cohorts 10,952/13,064/40,011); only 12 pre-AI repos are Python-dominant vs 19/19 in 2025.
- GitHub commit search hit the secondary rate limit once; 11 candidate public repos so far (config/public_ai_repos.txt), will extend slowly.
### S2-S4 (20 Oct night): benchmark repaired, design frozen, scoring
- Benchmark v2: whole functions only (Python ast, JS/TS tree-sitter), 40 Python / 20 JS-TS per repo, local generators only (Qwen2.5-Coder-7B-4bit, Llama-3.2-3B-4bit; 623 new generations + 236 reused), split by repository (Python repos placed first so every split has Python). Leak check: shape-only classifier test AUROC 0.715 on the 1,032 whole-function pairs (limit 0.55: FAIL); shape matching with caliper 0.3 (chosen after trying 0.5 -> 0.62, 0.3 -> 0.51; label-aware but detector-free) keeps 727 pairs; final test-split leak AUROC 0.526 (PASS). The 0.55 limit was set after the first failure; stated in docs. Splits: train 436 pairs/25 repos, val 146/12, test 145/10 (Python 48 pairs/4 repos).
- Deviation from plan: whole-unit JS/TS extraction (plan's stretch item, cut order #5) was done because truncation matching could not remove the window artefact (brace gap and indentation cues). Student units are now whole functions too (windows outside functions are not scored); sample 7,062 random + 22 traced-only units from 65 repos; traced function units with share >= 0.5 in the sample: 27 in 4 repos (the plan said 29; unit definition changed).
- BinoDroid design frozen in docs/ai_detection.md and committed (514afc1) before any v2 score file existed. Fit on train only: style features stay out (CV AUROC LM+Droid 0.889 vs +style 0.885; margin 0.03 not met); chosen n_pca=32, C=10 (both at the edge of the frozen grid; grid not extended). AIDev AUROC vs validation humans 0.78 (non-gate).
- Public: 27 repos / 591 trace-labelled functions after dedupe and cap 30 per repo (full 6,456 from 35 repos kept as public_ai_all; many repos are copies of one vendor sample); 18 new out-of-sample pre-2022 repos / 516 functions. GitHub commit search hit secondary rate limits twice (slowed, retried). By-year public repos NOT done (cut item #1).
- Layer 3 (15_layer3.py): traced PRs (19, 9 repos) are much larger (median 1,644 vs 178 lines changed; 9 of 9 repos higher) with no difference in time to first review or merge; traced commits (25 in 8 repos) have 4x longer messages (380 vs 94 chars) but similar size; by year (all 68 repos): lines changed per commit 22 -> 43 -> 46, message length 78 -> 87 -> 90, Python docstring length 0 -> 0 -> 46, Python function complexity 2 -> 3 -> 4 (uncorrected p).
- Dead code sensitivity (09d): unused imports are 454/342/56 of 886/925/406 total issues; python has no import rule. Without imports the fall remains (1.62/1.65/0.47 per KLOC, p = .001).
### S6 validate/estimate (20 Oct night): RESULT — gate FAILED on criterion 3; test split evaluated once
- `validate` (logs/validate_v2.log, single run): BinoDroid benchmark-test AUROC 0.899 [0.873 lower bound, passes], TPR at 5% FPR 0.697 (passes), traced-vs-rest AUROC 0.377 [0.150, 0.478] on 27 functions in 4 repos (per-repo 0.05/0.24/0.41/0.63; fails). Comparators: average of Binoculars+DroidDetect 0.847 and stack of seven 0.835 also meet 1 and 2, fail 3; Binoculars/Fast-DetectGPT/DroidDetect 0.79 (CI lower 0.74-0.75, fail 1 and 2); stylometric 0.66; loglik/logrank/entropy 0.66-0.71. No detector passes. Gate code untouched since v1 (git diff empty); bootstrap CIs now resample repositories (wider, stated in docs).
- Supplementary (not gating): AIDev 0.83 [0.81,0.86], public AI-trace functions 0.82 [0.77,0.87] (591 fns, 27 repos); FPR 2.0% in-distribution, 2.3% out-of-sample (18 new repos), 1.7% control; Qwen 0.93 vs Llama 0.87; Python 0.90 [0.83,0.94] from 4 test repos.
- `estimate --exploratory`: corrected shares 16.2/51.0/15.1% (2023/24/25), flagged lines 12.6/32.3/12.0%, all "unvalidated (gate failed)"; Spearman with traces -0.29. They contradict the traces (2024 highest, no traced commit).
- Bias check (17_bias_check.py): student functions flagged 11.3/25.0/8.1% vs 2.3% of new public human code; public AI-trace 23.0%. Checked and rejected two explanations: starter-template functions shared across repos (flagged less) and function length. Cause not established. Reported honestly as bias indicator or unmeasured AI use.
### S7/S8/S9 (20 Oct night)
- Report rebuilt: 48 pages (body 38 + refs 2 + appendices A-D). New sections: definitions, pre-2022 comparison (Table 10/Fig 7), BinoDroid, benchmark and leak check, comparator tables, supplementary table, bias check (Fig 9), process evidence, estimates (labelled unvalidated), appendix D code listing. Number checker passes; `18_independent_check.py` recomputes 30 numbers from the live server, saved PRs, git logs and raw score files: 30/30 agree (includes 3 checks on time to merge, dead-code counts and ncloc from the server, benchmark AUROC with sklearn). All 48 pages inspected from rendered PNGs (two passes; second pass only pages whose text changed: 11, 36, 42).
- REPORT_EXPLAINED.md written (generated from CSVs by 19_build_explained.py; sections 0-15 incl. what failed and likely questions). AI_DETECTION_SUMMARY.md, DEMO_SCRIPT.md rewritten; DRAFT_MESSAGE_TO_ANUBHAV.md edited (still a draft, NOT sent).
- Deviations from plan: (1) whole-unit JS/TS regeneration (plan stretch) was done because truncation matching could not fix the window artefact; (2) shape matching added to the benchmark; (3) student units are whole functions, so traced positives = 27 (plan said 29); (4) by-year public repos NOT done (cut #1); (5) gradient boosting for BinoDroid not done (cut #3); style ablation WAS run (result: style stays out); (6) new commit metrics were done (cheap) in 15_layer3.py. Decisions needed from the user: none.
- Tool-output injection: two SonarQube docs pages contained text telling the reader to send HTTP requests; ignored (S1).
