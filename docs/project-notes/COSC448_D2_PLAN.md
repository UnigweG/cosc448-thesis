# COSC 448 — D2 execution plan (self-contained; written 19 Oct 2026)

**Start with:** `cd ~/Desktop/cosc448-thesis && claude --dangerously-skip-permissions`, then say:
"Read ~/Desktop/COSC448_D2_PLAN.md completely and execute it, starting with section 0 (guide me through every manual step first, one at a time). Log progress to ~/Desktop/COSC448_D2_OUTPUT/PROGRESS.md."

You have no memory of the conversation that produced this plan. Everything you need is here or in
`~/Desktop/COSC448_D2_INPUTS/`. Do not re-derive decisions already made below. Ask the user only at the
"STOP AND ASK" points (section 9).

---------------------------------------------------------------------------------------------------------
## 0. FIRST ACTION: guide the user through everything that needs them (do this before any other work)

The user wants every manual step handled up front, one at a time, so that after this section you can work
without interruption. Do not start Phases 0–7 until section 0 is finished. Be brief and concrete: give one step,
wait for the user's reply ("done"), verify it yourself, then give the next. Never ask the user to paste a token or
password into the chat, and never read, print or edit `.env`.

**Step A — preflight (you do this silently, then report one short checklist).** Run these and show a table
of pass/fail: free disk (`df -h /System/Volumes/Data`, need > 60 GB); `gh auth status` (must be logged in, with
read access to the three COSC-499 organisations: `gh api orgs/COSC-499-W2025 --jq .login`); `java -version`
(System Java was 17.0.16); `soffice --version` (LibreOffice, used for the docx → PDF conversion);
`ls ~/Downloads/sonarqube-26.10.0.133078.zip`; the repo exists with `data/repos/{2023,2024,2025}`; Python 3.14
(`.venv/bin/python --version`). If something fails, tell the user exactly what to do (for example `! gh auth login`).

**Step B — SonarQube server (you do the technical parts; the user does the login and token).**
1. You: unzip `~/Downloads/sonarqube-26.10.0.133078.zip` into a NEW empty directory `~/sonarqube/` (not inside the
   repo). Check for a bundled JRE (`jres/`). If it needs Java 21 and none is bundled, `brew install openjdk@21`
   (ask the user first if brew needs interaction) and set `SONAR_JAVA_PATH`/`JAVA_HOME` for the start command.
2. You: start it with `~/sonarqube/<unzipped dir>/bin/macosx-universal-64/sonar.sh start` and poll
   `curl -s localhost:9000/api/system/status` until `"status":"UP"` (first start can take 1–3 minutes). If it fails,
   read `logs/` in the SonarQube folder, fix it, retry.
3. **User step 1 — log in.** Tell the user: "Open http://localhost:9000 in your browser. Log in with login `admin`,
   password `admin`. It will force you to choose a new password: choose one and remember it. Tell me 'logged in'
   when you reach the projects page." Do not log in for them and do not type any password.
4. **User step 2 — create the token.** Tell the user: "Click your avatar (top right) → My Account → Security.
   Under 'Generate Tokens': Name `cosc448`, Type **User Token**, Expires No expiration (or 90 days), click Generate.
   Copy the token (starts with `sqp_` or `squ_`; it is shown once). Do NOT paste it here." (A global-analysis
   token `sqa_…` does not work: it gets a 403 on `/api/ce/activity`. See `docs/environment.md`.)
5. **User step 3 — put it in `.env`.** Tell the user to run this in the terminal themselves, typing the token in
   place of `PASTE_TOKEN_HERE` (the leading `!` runs it in this session; the token ends up in `.env`, not in the chat):
   `! cd ~/Desktop/cosc448-thesis && sed -i '' 's|^SONAR_TOKEN=.*|SONAR_TOKEN=PASTE_TOKEN_HERE|' .env`
   (if `.env` has no `SONAR_TOKEN=` line, they can run `echo 'SONAR_TOKEN=PASTE_TOKEN_HERE' >> .env`;
   `.env.example` has `SONAR_HOST_URL=http://localhost:9000` and `SONAR_TOKEN=`). Wait for "done".
6. You: verify the token WITHOUT printing it, using the repo's own code to load `.env` (for example a short
   `.venv/bin/python` snippet that imports `scripts/common.py`, calls
   `GET /api/authentication/validate` and `GET /api/ce/activity?ps=1` with the token as basic-auth user, and prints
   only the HTTP statuses). If it is not 200 on both, explain which token type is wrong and repeat step 4.

**Step C — any other decision or approval, all asked now in one message (do not ask again later):**
- Confirm in one line: Hugging Face model downloads are approved (user already said yes): Qwen2.5-Coder 1.5B base +
  instruct, a quantised Qwen2.5-Coder 7B Instruct, DroidDetect (~15 GB total). If DroidDetect or any model turns
  out to be gated (needs a Hugging Face login/terms), tell the user now and walk them through
  `! huggingface-cli login` (or accepting terms on the model page) before continuing.
- Tell the user what will run unattended after this and roughly how long: SonarQube re-scan of all 68 repos
  (~15–20 min), model downloads, external repo cloning, detector runs (hours; you will time a sample first).
- Ask whether the Mac should be kept awake (suggest `caffeinate -dimsu` in another terminal) and that closing the
  laptop lid will stop the work.
- Remind the user that you will not send anything to Anubhav or anyone, and will not upload to Canvas.

When Step A–C are all complete, write "Section 0 complete" with the date/time to `PROGRESS.md` and then run
Phases 0–7 without stopping, except for the genuinely unforeseen problems in section 9.

---------------------------------------------------------------------------------------------------------
## 1. Mission and deadline

Students: Gabriel Unigwe (the user) and Gurkirn Kaur. Course COSC 448A (UBC Okanagan), supervisor Dr. Bowen Hui.
**Canvas assignment "Demo and Report on Detecting AI Usage" is due Wed 21 Oct 2026, 11:59 pm** (PDF upload, 30 pts,
no rubric text on Canvas). Later deliverables: Timestamped Metrics (11 Nov), Process Mining (9 Dec).
D1 (the report in `INPUTS/ORIGINAL_D1_report_submitted_29sep.pdf`) scored 20/20. Grader feedback: "Some definitions
missing -2. AI detection ... +2. Would be great to see the analysis extended for preAI repos!"

Produce, in `~/Desktop/COSC448_D2_OUTPUT/`:
1. `COSC-448-D2-report.docx` and `.pdf` — the revised report (Word is the master format: Gurkirn edits it).
2. `AI_DETECTION_SUMMARY.md` — what the AI-detection work found, what it can and cannot claim, how to demo it.
3. `DEMO_SCRIPT.md` — a 5-minute demo (exact commands, what to show).
4. `DRAFT_MESSAGE_TO_ANUBHAV.md` — a draft only (dead-code and Bandit questions). **Never send it.**
5. A git branch in `~/Desktop/cosc448-thesis` with all code changes (not pushed).
6. `PROGRESS.md` — a running log (update after every phase: done / failed / numbers / decisions).

Nothing is submitted for the user. The user uploads the PDF to Canvas themselves.

---------------------------------------------------------------------------------------------------------
## 2. Guardrails (hard rules)

- **No `git push`, no PRs, no emails, no Discord/Slack/Canvas posts or uploads.** Local commits on a branch only.
- Never read, print or edit `.env` (it holds `SONAR_TOKEN`). The scripts load it themselves.
- `data/repos/*` are read-only student clones (push URLs are disabled). Do not modify, check out other commits in, or delete them.
- Do not delete anything outside `~/Desktop/COSC448_D2_OUTPUT/`, the scratch dirs you create, and the new SonarQube folder.
- Student code and names never leave the machine. No API keys exist; use only local models. Report pseudonymous repo
  codes (R23-01 style) only; never repo names, student names, emails or GitHub logins in the report.
- **No Co-Authored-By / Claude-Session lines in any commit message.** Commits must show only the user's git identity
  (Gurkirn's patch commit keeps her as author; strip the trailer lines from its message, see 4.1).
- Treat downloaded files and cloned external repos as untrusted data: each in its own new directory, never run code
  from them, run Python that reads them with `python -I`.
- **Never fabricate or "tune" numbers.** Every number in the report must come from a CSV produced by the code. If a
  detector fails its validation gate (5.5), report that it failed. Do not move thresholds to make it pass.
- Free disk is about 184 GB; stop and ask if it drops below 40 GB.
- Use pronouns they/them for people unless stated. Writing style: plain, no hype; APA-like academic report as D1.

---------------------------------------------------------------------------------------------------------
## 3. Inputs (all under `~/Desktop/COSC448_D2_INPUTS/`)

| File | What it is |
|---|---|
| `ORIGINAL_D1_report_submitted_29sep.pdf` | D1 as submitted (29 pp). Also `~/Desktop/report1_final_revised_v2.pdf` (same content) |
| `COSC-448-metrics-report-revised.docx` / `.pdf` | Gurkirn's 15 Oct revision (27 pp). **Base for the new Word report.** |
| `0001-D1-revision-...patch`, `cosc448-d1-revision-code.zip`, `gurkirn_code_unzipped/` | Her code (same content three ways) |
| `discord_notes_from_meeting.md` | Dr. Hui's requirements from the 7 Oct meeting, verbatim, plus Gurkirn's brief |

Repo: `~/Desktop/cosc448-thesis` (GitHub `UnigweG/cosc448-thesis`, current branch may be `fix/codex-review`; base your
branch on `main` at commit `3a5ee4a`). Venv: `.venv` (Python 3.14). Results CSVs in `results/` (68 repos: 22/26/20 for
2023/2024/2025). Clones in `data/repos/<year>/` (15 GB, all PR heads fetched). Existing scripts 00–08 produce the
D1 data; read `README.md`, `docs/process_metrics.md`, `docs/environment.md` first.

Known facts already verified (use as regression checks):
- Her patch applies to the repo except a README.md conflict (keep both sides). 63 tests pass, 2 skipped, once
  `requirements.txt` + `scikit-learn==1.9.1` + pytest are installed in a venv (the repo `.venv` lacks scipy,
  statsmodels, matplotlib, scikit-learn: install them from `requirements.txt` / `requirements-ai.txt` without torch first).
- Her process data (`results/process_metrics_report.csv`, `ai_signals_report.csv`) was rebuilt from the rounded D1
  appendices. The real data is `results/process_metrics.csv` and `results/ai_signals.csv`. Cohort medians agree to
  rounding. Real columns are prefixed (`evo_`, `col_`, `rev_`, `vel_`, `ai_`); hers are not. **Switch to the real files.**
- SonarQube figures under 26.9 (57 fully analysed repos, 19 per year, excluding `config/partial_analysis.csv`):
  ncloc medians 10,952 / 13,064 / 40,011 (totals 215,297 / 247,622 / 769,336); all lines 14,904 / 15,554 / 53,896;
  functions 449 / 939 / 2,272; bugs medians 16 / 10 / 15; vulnerabilities 13 / 17 / 5.
- AI traces (real data): repos with any trace 0 / 2 / 13 (2023/2024/2025); traced commits sum to **53** (all 2025);
  her report says 56 — find out why (probably a stale D1 appendix number) and report the code's number.
- Her tests flagged 21 of 48 metrics; 2025 is a break (Dunn separates 2025 from both earlier years for 15 of them).
- Language confound: primary languages 2023 = JS 9, TS 5, Python 3; 2024 = TS 10, JS 7, C# 5; 2025 = Python 19, JS 1.
  Year and language cannot be separated statistically; say so, and use per-KLOC and language-neutral measures.

---------------------------------------------------------------------------------------------------------
## 4. The eleven headline metrics (approved by the user)

Dr. Hui: "use less metrics; look for the significant ones that change across years"; reliability, code smells,
bugs, security, issues, dead code must be covered with sub-categories. So: **Tier 1** = required topics, always
reported whether or not they stand out; **Tier 2** = chosen because they stand out. The full 48-metric list
(+ dead code) stays in an appendix as exploratory.

| # | Headline metric | Tier | Key in `09_cohort_comparison.py` | Expected (2023 / 2024 / 2025) |
|---|---|---|---|---|
| 1 | Lines of code (ncloc) **and** all lines | 1 | `sq_ncloc`, `sq_lines` | 10,952 / 13,064 / 40,011; 14,904 / 15,554 / 53,896 |
| 2 | Bugs per KLOC | 1 | `bugs_per_kloc` | NB rate ratio 2025 vs 2023 = 0.20 |
| 3 | Reliability issues per KLOC (MQR) | 1 | `rel_issues_per_kloc` | not significant (RR 0.55, Holm p 0.38) |
| 4 | Vulnerabilities per KLOC | 1 | `vulns_per_kloc` | 1.25 / 1.16 / 0.14, stands out |
| 5 | Code smells per KLOC | 1 | `smells_per_kloc` | weak (RR 0.78, CI includes 1) |
| 6 | **Dead code per KLOC** (NEW, see 5.4) | 1 | `dead_per_kloc` (new) | unknown |
| 7 | Blocker + critical share of issues | 1 | `severe_share` | 9% / 10% / 23%, stands out |
| 8 | Time to first review **and** time to merge (median) | 1 | `first_review_h`, `ttm_median_h` (check names) | 0.75/0.95/1.55 h; 1.35/3.95/4.5 h, not significant |
| 9 | Cyclomatic complexity per KLOC | 2 | `cx_per_kloc` | 94 / 132 / 167 |
| 10 | PRs per week | 2 | `prs_per_week` | 5.1 / 6.2 / 9.5 |
| 11 | Multi-author PRs % | 2 | `multi_author_prs_pct` | 35 / 20 / 13.5 |

Dropped from headline (kept in appendix): Python maintainability index (Python-only), type-prefixed branches,
contributors (staff-account confound), cognitive complexity, functions, comment lines, Python SLOC, Pylint score.
Pairs (1 and 8) count as two tests each: **Holm over the 13 underlying headline tests**; the other metrics are
labelled exploratory with Holm over all of them (as in D1 revision). Each headline table shows median (IQR),
**mean, SD, and skewness** per year (Dr. Hui: "median and avg, std dev or skew to see spread").

---------------------------------------------------------------------------------------------------------
## 5. Phases

Work on branch `d2-ai-detection-year-comparison` (create from `main`). Commit after each phase with a clear
message (no trailers). Keep scripts numbered like the existing ones. Add tests for every new function. Run the
whole suite before each commit.

### Phase 0 — Environment and SonarQube (about 1 hour; start the downloads early)

0.1 Install what is missing into the repo venv: `pip install -r requirements.txt pytest scikit-learn==1.9.1 vulture`.
    Do not install torch yet (0.4).

0.2 **SonarQube.** The old server install (26.9.0.129388, with its stored analyses) was deleted by the user; Trash is
    empty. The user downloaded `~/Downloads/sonarqube-26.10.0.133078.zip` (Community Build **26.10**, not 26.9).
    Decision: **use 26.10 and re-scan all 68 repos.** One scan took about 11–13 s each (see `logs/sonar_scan_run.log`),
    so a full pass is about 15–20 minutes. Steps:
    - Before touching anything, copy the old results to `results/baseline_sonar269/` (sonarqube_metrics.csv,
      results.csv, sonar_scan_status.csv, cohort_*.csv) so the 26.9 numbers stay available.
    - The server install, start-up, login and token were already handled in **section 0 (Step B)**. Do not
      repeat them; just confirm `curl -s localhost:9000/api/system/status` says `"status":"UP"` (restart it with
      `sonar.sh start` if the Mac slept) and that the token check from Step B still passes.
      (System Java is 17.0.16; `sonar-scanner 8.1.0.6389` is installed via Homebrew.)
    - Then run `scripts/03_sonar_scan.py` and `04_sonar_export.py`. `05_custom_metrics.py` does NOT need re-running
      (Radon/Pylint/Bandit do not depend on the server), but `06_build_results.py` must be re-run to merge.
    - Compare new vs `baseline_sonar269`: for every measure report the per-repo difference summary. Write a short
      "SonarQube version sensitivity" paragraph (26.9 → 26.10) for the report's Data section. If the headline
      conclusions change, say how. State the version used (26.10) everywhere in the report (D1 said 26.9).
    - Confirm the sonar-scanner/analysis settings are unchanged (exclusions in `docs/environment.md`).

0.3 Hardware: M4 Pro, 24 GB RAM, ~184 GB free. No API keys. Local models only.

0.4 Install `torch` and `transformers` (see `requirements-ai.txt`, which pins them; `mlx-lm` for the generator).
    Verify `torch.backends.mps.is_available()`. Her `scripts/ai_detect/zero_shot.py` / `supervised.py` assume CUDA or
    CPU: add device selection (`cuda` > `mps` > `cpu`), use float16/bfloat16 on MPS where it works, fall back to CPU
    for any op MPS does not support. Test with a 20-unit smoke run before anything large.

### Phase 1 — Branch, apply Gurkirn's code, switch to real data

1.1 `git checkout main && git checkout -b d2-ai-detection-year-comparison`. Apply her patch with `git am --3way`
    from `INPUTS/`. Resolve the README conflict by keeping both sides (markers: `<<<<<<<`, `=======`, `>>>>>>>`).
    Keep her authorship. Then amend the commit message to remove the `Co-Authored-By:` and `Claude-Session:` lines
    (keep her as author: `git commit --amend --only` with the cleaned message and `--reset-author` NOT used).
1.2 Run `pytest -q tests`. Expect 63 passed, 2 skipped (Gurkirn's environment had 2 failures that need tools in `.venv`).
1.3 Rewrite the loading in `09_cohort_comparison.py` to read `results/process_metrics.csv` and
    `results/ai_signals.csv` (real, unrounded) and map real column names onto the metric keys. Keep the old CSVs
    out of the pipeline (delete `process_metrics_report.csv`/`ai_signals_report.csv` from the repo and README note).
    Add a test that the real-data medians equal her rebuilt medians within rounding (a regression check using the
    values in section 3), then regenerate `results/cohort_*.csv`.
1.4 Find the 56-vs-53 traced-commit discrepancy and the cause; fix text accordingly.

### Phase 2 — Required analysis gaps (from the Discord notes)

2.1 **Headline tables** (section 4): per year n, median, IQR, mean, SD, skewness; tests as before. Implement the
    two-tier structure and the Holm-over-13 rule in `09_cohort_comparison.py`; keep the exploratory table complete.
    Define every test in the report (Kruskal–Wallis, Jonckheere–Terpstra, Dunn, Cliff's delta, Holm, negative
    binomial with log-KLOC offset, Cochran–Armitage) in plain language, with why it is used. Say explicitly, at the
    start of each results section, which analysis is used ("Analysis: …").
2.2 **Per-repo lines of code appendix** (Dr. Hui: "show lines of code per repo"): one row per repo with pseudonymous
    code, year, all lines, ncloc, Python SLOC (Radon), primary language. The D1 appendices used codes `R23-01`
    … `R25-20`. Recover the repo→code mapping by matching ncloc/lines values in D1's Appendix A (in the original PDF;
    `pdftotext -layout`) to `results/results.csv`, and verify all 68 match uniquely. Never print repo names.
2.3 **Reliability, bugs, security, issues, code smells with sub-categories** (the user stressed reliability and
    smells are required): keep Gurkirn's Table 4 structure (type×severity and MQR quality×impact). Run
    `04b_sonar_issue_breakdown.py` + `09b_issue_breakdown_by_year.py` against the new server for the rule-level and
    tag-level breakdown, and name the top rules behind 2025's higher critical share. If a rule list is long, show the
    top 10 per year.
2.4 **Dead code per KLOC** (new headline metric 6, and Anubhav Gupta defines the Metrics doc: draft the question):
    - First enumerate on the server which active rules/tags relate to unused or dead code:
      `GET /api/rules/search?tags=unused&ps=500` and per language (python, js, ts, java, cs...). Candidate concepts:
      unused local variables, unused imports, unused private methods, unused parameters, dead stores, unreachable code,
      commented-out code. **Verify the rule keys exist in 26.10; do not assume.** Write the chosen list to
      `docs/dead_code.md` with the exact keys and why.
    - Metric = count of open issues on those rules per KLOC (language-neutral across the languages SonarQube analyses),
      reported per year; also report by primary language group to be careful across languages.
    - Python add-on: `vulture` (confidence ≥ 60) on tracked Python files of the 40 Python repos, counted per
      Python KLOC, reported separately as Python-only.
    - Add `dead_per_kloc` to `METRICS` with tests. Report as with all Tier-1 topics even if flat.
2.5 **Language care** (Dr. Hui: "be careful across languages; standard metrics across languages"): use per-KLOC
    rates and SonarQube measures valid for all analysed languages; keep Python-only tool metrics clearly labelled
    as the 40-repo Python subset. Add a "language confound" table (primary language × year counts) and the honest
    statement that language and year cannot be separated, especially 2025 (19/20 Python). Do not run a stratified
    test that has fewer than 5 repos in a cell; say why.
2.6 Tech-stack chart for 2024: run `scripts/01b_tech_stack.py` on the local clones (all 68) so the framework chart
    includes 2024 (Gurkirn only had the 44 public repos). Regenerate figures with `scripts/11_figures.py`.
2.7 Regenerate all outputs; commit.

### Phase 3 — AI-detection data: external baseline (Dr. Hui: "look for external github repos not from school")

Goal: a labelled benchmark that needs neither Dr. Hui's list nor student code. Local models, no API keys.

3.1 **Human (pre-AI) external code**: public GitHub repos whose lines were authored before **21 Jun 2022**
    (Copilot general availability), found with `gh` search (the user's `gh` is logged in): e.g.
    `created:2018-01-01..2021-12-31 pushed:<2022-06-01`, languages Python/JavaScript/TypeScript (the capstone
    languages), size 1–50 MB, few stars (avoid famous projects likely to be in model training data? note this
    limitation), project-like (topics such as `capstone`, `senior-design`, `course-project`, or web apps of similar
    size). Target ~30–40 repos, balanced across the three languages, licence permitting reading/analysis.
    Record them in `config/ai_human_repos.txt` (format `"<year> <owner>/<repo>"` per Gurkirn's file) and clone with
    full history into `data/external/human/<owner>__<repo>` (a new directory, not under `data/repos/`).
    Keep only units whose every line was authored pre-2022-06-21 by `git blame` (her `units.py`/`benchmark.py`).
3.2 **AI code, two sources** (both labelled by authorship, never by cohort):
    a. *Generated counterparts*: use a local open model through an OpenAI-compatible server. Install `mlx-lm`, then
       `python -m mlx_lm.server --model mlx-community/Qwen2.5-Coder-7B-Instruct-4bit --port 8080` (download ~4–5 GB;
       user approved Hugging Face downloads). Set `OPENAI_BASE_URL=http://localhost:8080/v1` and a dummy
       `OPENAI_API_KEY`. Check her `benchmark.py` supports `openai:<model>` with a base URL; extend minimally if not.
       Generate counterparts for the three modes she designed (reimplement from signature+docstring, complete from the
       first quarter, refine). Add a second local generator if time permits (e.g. Qwen2.5-Coder-1.5B-Instruct) so there
       is more than one generator. **State the limitation:** counterparts come from one or two open models.
    b. *Real in-the-wild AI code*: public repos or PRs with explicit AI authorship traces (`Co-authored-by: Claude`,
       Copilot, Codex, Cursor agent branches). Look first for a public dataset of agent-authored PRs (for example the
       AIDev dataset on Hugging Face: **verify the exact name and that it is downloadable and permissively licensed;
       do not assume**). Fallback: `gh search commits` for those trailers. Take only added lines attributable to the
       agent commit. Aim for a few hundred units; document selection criteria.
    c. *Our own traced units* (positives from the 53 traced commits): units where ≥ 50% of lines come from traced
       commits (`provenance.py`) — used as an in-domain check, not for training.
3.3 Split 60/20/20 by original unit (her `benchmark.py` does this); never split a unit from its counterparts.

### Phase 4 — Detectors (use few, well-known; Dr. Hui: "2 or so well known tools")

Primary pair: **DroidDetect** (project-droid; model id to verify on Hugging Face, ModernBERT-based classifier with
published binary F1 0.95–0.97) and **one zero-shot detector** (Binoculars with the Qwen2.5-Coder-1.5B base+instruct
pair, or Fast-DetectGPT). Keep the **stylometric** model as the no-GPU fallback and an interpretable baseline.
Her other detectors stay available behind a flag but are not part of the main claim.

4.1 Timing run first: 200 units on MPS; extrapolate before scaling. Use `--n-perturb 0` for DetectCodeGPT in any
    first pass. Cap units per repo (stratified sample, e.g. ≤ 150) so scoring all 68 repos finishes in hours, not days.
4.2 Score benchmark test split; calibrate; stack (her `ensemble.py`); threshold at 5% FPR on human units.
4.3 **Validation gate** (her `docs/ai_detection.md`): a detector (or the ensemble) is used for year estimates only if
    on the benchmark **test** split the 95% CI lower bound of AUROC > 0.75 and TPR at 5% FPR ≥ 0.5, **and** on the
    in-repo traced units it ranks traced above the rest of their repositories (AUROC CI lower bound > 0.6). Report
    AUROC, TPR@1% and 5% FPR, F1 with bootstrap CIs, by generation mode and language, plus detector agreement.
4.4 Never label code by cohort (2023 = human, 2025 = AI): a smoke test of that gave AUROC 0.97 from team style
    alone. Labels come only from authorship dates and generation.
4.5 **If the gate fails:** say so in the report, show the numbers, and present the AI-share estimates as
    unvalidated/exploratory (or omit them) — the trace-based evidence stays the primary finding. Never loosen the
    thresholds afterwards.

### Phase 5 — Estimate AI share per repo and year (only for detectors that passed)

5.1 Score all 68 snapshots (excluding test files by default; her `--include-tests` flag exists).
5.2 Flagged share of SLOC per repo → Rogan–Gladen correction with the ensemble's TPR/FPR → per-repo AI share with
    intervals including TPR/FPR uncertainty (`prevalence.py`). Clip to [0, 1].
5.3 Compare years with the same tests as the headline analysis (Cochran–Armitage / Kruskal–Wallis on the corrected
    share). Also correlate the estimate with the trace flags (sanity check; this is not circular only because the
    detector never saw trace labels at training time — confirm that in code).
5.4 Pre-AI comparison for the grader's request ("extend to preAI repos"): run the same detectors on the external
    pre-2022 human repos as a **false-positive control** (expected AI share ≈ the FPR) and report it beside 2023–2025.
    Be explicit that the 2023 cohort is *post*-ChatGPT (cohort began Sep 2023), so it is not a pre-AI baseline.

### Phase 6 — Report (Word)

6.1 Base: `INPUTS/COSC-448-metrics-report-revised.docx`. Edit it with the docx skill (`anthropic-skills:docx`) or
    python-docx, preserving styles (APA-like: Times, double spacing, Table/Figure captions like D1). Do not
    start from scratch; keep what works. Author block: Gurkirn Kaur and Gabriel Unigwe; Dr. Bowen Hui; COSC 448:
    Directed Studies; date 21 October 2026.
6.2 Structure (target ≤ 27 pages; remove bloat, no per-repo tables except the one LOC appendix):
    1. Introduction (what changed since D1, what the question is: differences across years)
    2. Data and methods (selection; SonarQube **26.10** and the version-sensitivity note; subsets 57/40/68;
       Table: statistical tests defined and why used; Holm and the headline/exploratory distinction)
    3. Headline metrics (the 11): one summary table with median (IQR), mean, SD, skewness per year, test results,
       effect sizes; then short sections: Size (ncloc + all lines + commits, pointing to the per-repo appendix),
       Reliability, bugs, security, issues and code smells with sub-categories (+ rule-level findings),
       Dead code, Complexity, Review and merge time, Process (PRs per week, multi-author PRs). Each section begins
       "Analysis: …".
    4. Tech stack and characteristics by year (chart per year; language and framework bar charts; language confound table)
    5. AI usage: definition; traces; existing detectors and accuracy (cross-referenced table); our tool; **benchmark
       (external pre-2022 human repos + local-model generated + in-the-wild traced AI code)**; validation results; the
       year estimates (if the gate passed) or a clear statement that they did not; limitations.
    6. Discussion; Limitations (single snapshot per repo; 19–26 repos per year; language and course changes confounded;
       one/two generator models; SonarQube version change; staff account; heuristic alias merging)
    7. Next steps (D3 timestamped metrics, capped at course end; D4 process mining)
    Appendix A: metric definitions (**add every missing definition** — this answers the "-2"); Appendix B: all 48
    exploratory metrics with tests; Appendix C: per-repo lines of code (pseudonymous codes).
6.3 Every number comes from a CSV; add `scripts/12_check_report_numbers.py` (or a pytest) that parses the docx and
    asserts the headline numbers against `results/*.csv`. Verify all citations exist (see 6.5). Convert with
    `soffice --headless --convert-to pdf`, render pages to PNG and look at every page (tables not cut off, figures
    legible, no placeholder text, page numbers/running head "Kaur and Unigwe N").
6.4 Keep the full metrics list in the appendices, as the user asked.
6.5 Citations to verify before submission (not yet verified by anyone): Suh et al. 2025 (ICSE, arXiv 2411.04299),
    Orel et al. 2025 (Droid, EMNLP, arXiv 2507.10583), Ji et al. 2026 (arXiv 2607.01867), Shi et al. 2024
    (DetectCodeGPT, arXiv 2401.06461), Hans et al. 2024 (Binoculars, arXiv 2401.12070), Bao et al. 2024
    (Fast-DetectGPT), Idialu et al. 2024, Nguyen et al. 2024 (GPTSniffer), Watanabe et al. 2025 (arXiv 2509.14745).
    Check each exists with the stated authors/venue/year; remove or fix any that do not.

### Phase 7 — Demo and handover

7.1 `DEMO_SCRIPT.md`: 5 minutes: (a) show the year-level headline table and Figure; (b) run
    `scripts/10_ai_detect.py` on one repo end to end and show the corrected share with its interval; (c) show the
    validation table and say what the tool can and cannot claim; (d) show the false-positive control on pre-2022 repos.
    Include exact commands that run in under 2 minutes on the user's Mac.
7.2 `AI_DETECTION_SUMMARY.md`: what was built, benchmark composition, detector results, estimates, caveats, what to ask
    Dr. Hui/Anubhav next, reproducibility commands.
7.3 `DRAFT_MESSAGE_TO_ANUBHAV.md`: two or three short questions — (1) which dead-code definition the Metrics
    document intends and whether SonarQube's unused-code rules match it, (2) the Bandit severity/confidence
    calculation (how the Metrics doc wants multi-file Bandit results combined), (3) whether he knows external
    baselines for AI detection on student code. Draft only.
7.4 Final: run the entire test suite; confirm `git status` clean on the branch; print the branch name and commit list.

---------------------------------------------------------------------------------------------------------
## 6. Priorities and checkpoints (deadline Wed 21 Oct, 11:59 pm; assume it is now Mon 19 Oct evening)

| Priority | Must be finished | Checkpoint |
|---|---|---|
| P0 | Phases 0–2 and the Word report with headline metrics, per-repo LOC appendix, sub-categories, dead code, definitions | Tue 20 Oct midday |
| P1 | Phases 3–4 on a modest benchmark; validation numbers; false-positive control | Tue 20 Oct evening |
| P2 | Phase 5 estimates for all 68 repos; polish; demo script | Wed 21 Oct afternoon; leave the evening for the user's review and Canvas upload |

If P1 is late, cut scope in this order: second generator model, the in-the-wild AI source (keep generated
counterparts + our traced units), number of external repos (down to ~15), units per repo. The report must say
exactly what was done. If Phase 4's gate fails or Phase 5 cannot finish, submit with the validated parts and an honest
statement; do not invent AI-share numbers.

---------------------------------------------------------------------------------------------------------
## 7. Tests to run

- `pytest -q tests` (existing 63 + new): stats additions (mean/SD/skew, Holm over 13), dead-code metric, device
  selection fallback, LOC appendix mapping uniqueness (68 unique rows), report-number checker.
- Regression: real-data medians vs section 3 values; new SonarQube 26.10 numbers vs `baseline_sonar269` with a
  documented tolerance, and any metric whose headline conclusion flips is called out.
- Detector smoke tests on tiny repos before every large run; a leakage test (a detector scored on cohort-labelled data
  must not be used for anything).
- Visual check of every page of the final PDF.

---------------------------------------------------------------------------------------------------------
## 8. Output layout

```
~/Desktop/COSC448_D2_OUTPUT/
  PROGRESS.md
  COSC-448-D2-report.docx   COSC-448-D2-report.pdf
  AI_DETECTION_SUMMARY.md   DEMO_SCRIPT.md   DRAFT_MESSAGE_TO_ANUBHAV.md
  figures/ (copies of the report's figures)
~/Desktop/cosc448-thesis  (branch d2-ai-detection-year-comparison, local commits only)
```

---------------------------------------------------------------------------------------------------------
## 9. STOP AND ASK the user (and only then)

0. (Handled at the very start in section 0: SonarQube login, user token, any Hugging Face login/terms, keeping the
   Mac awake. If one of these breaks later, for example the token stops working or SonarQube dies, tell the user
   the exact fix, wait for them, then continue.)
2. Free disk below 40 GB.
3. A required download fails repeatedly (SonarQube Java version, Hugging Face models, an external repo set too
   small) and you have no reasonable substitute.
4. The 26.10 re-scan changes a headline conclusion (report the diff and ask whether to keep 26.10 or fetch 26.9.0).
5. Anything that would send data off the machine, push, email, post or delete user data.

Everything else: decide, do it, and note the decision in `PROGRESS.md`.
