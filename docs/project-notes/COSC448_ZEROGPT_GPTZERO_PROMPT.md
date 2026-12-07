# COSC 448: ZeroGPT and GPTZero runs: DISCUSS first, then plan

This is a **conversation and planning session**. Do NOT call, scrape, automate or paste anything into ZeroGPT or GPTZero, do not
send any student code to any external service, and do not modify files, until the user has agreed a plan in this chat.
Read-only exploration of the repo is fine. Ask the user questions; they are awake and want to talk it through.

## Context

Repo: `/Users/igwe/Desktop/cosc448-thesis` (branch `d2-v3`, PR #4 open into `dev`). COSC 448 directed study with supervisor
Dr. Bowen Hui: we measure code quality and AI-code traces in UBC COSC 499 capstone repos across years
(2022 = pre-AI baseline, 2023/2024/2025 = AI years, 2026 = Gabriel's capstone). The supervisor/TA asked for CSVs first:
repo-level and file-level results from four detectors: **Binoculars-style, DroidDetect, ZeroGPT, GPTZero**.

Done overnight (local models, no tokens): Binoculars-style (Qwen2.5-Coder 1.5B pair) and DroidDetect scores for 15,290 files in
73 repos: `results/detect/file_level.csv`, `repo_level.csv`, `RUN_SUMMARY.md`, `DATA_DICTIONARY.md`, `verification.md`.
Read `results/detect/RUN_SUMMARY.md` first. Key caveat there: DroidDetect flags 59% of 2022 (pre-AI) files, so it is uncalibrated
for student code; raw scores and the 2022 baseline matter.

**Not done:** ZeroGPT and GPTZero. Both are closed web tools (paid APIs exist). Our earlier literature notes (`docs/ai_detection.md`
on the `d2-v2-backup` tag: `git show d2-v2-backup:docs/ai_detection.md`) say GPTZero is near chance on code (e.g. Suh et al. 2025;
Orel et al. 2025), but the supervisor still wants them included for comparison.

A manual kit already exists: `results/detect/manual_kit/` has 365 files (up to 5 per repo, the largest source files, each cut to
4,500 characters) and `manual_kit.csv` with blank columns `zerogpt_ai_percent`, `zerogpt_label`, `gptzero_ai_probability`,
`gptzero_label`, `notes`. Known issue: two kit files contain old API keys that must be removed before any use:
`2022/api-development-and-testing-project1-helpya-services-inc/file_3.txt` line 3 (Stripe test key) and
`2023/year-long-project-team-16/file_1.txt` line 87 (OpenAI key). Check for others (secrets scan) before anything leaves the laptop.

## The user's goal

Gabriel wants to **automate the ZeroGPT and GPTZero runs so they can happen overnight tonight**, instead of pasting by hand. He is
fine to do some of it manually if automation is not sensible. Help him decide what is feasible, allowed and worth it.

## Topics to cover (research with WebSearch where needed, and cite what you find, with dates)

1. **Official APIs vs web UI.** Do ZeroGPT and GPTZero each have an official API? Current pricing, free tiers, per-request character
   limits, rate limits, whether code is supported or just prose, and what fields come back (AI percent, per-sentence scores,
   labels, confidence). Prefer official APIs. Estimate cost and time for: (a) the 365-file kit, (b) a larger sample, (c) all
   15,290 files. Be honest about what is realistic.
2. **Terms of service.** Does automating the web UIs (browser automation, scraping, Claude in Chrome) break their terms or hit
   captchas/login/anti-bot? Say clearly what is allowed and what is not. Do not recommend evasion or circumventing limits.
3. **Privacy and ethics.** The text is student source code from UBC courses (the repo on GitHub is public; the kit is in PR #4).
   Sending it to a third-party service has implications: their retention/training policy, UBC/course rules, student consent.
   Lay out the options and risks, and let Gabriel decide; suggest checking with the supervisor/TA if unsure.
4. **Sampling design.** Probably not all 15,290 files. What is a defensible sample per repo/year for repo-level comparison
   (the kit's "5 largest files per repo" is biased toward big files)? Maybe a random sample stratified by year and language, sized
   to the budget. Consider how repo-level numbers would be computed from a sample and how to state the uncertainty.
5. **Overnight run design** if we do automate: resumable (save after each item), rate-limit aware, no secrets in what is sent, a
   log, a progress file, failures recorded, no data silently dropped, one smoke test first, laptop `caffeinate`, outputs written to
   `results/` columns that join to `file_level.csv` and `repo_level.csv` by (year, repo, path). Draft the plan and, if Gabriel
   agrees, the prompt for a separate unattended session, like the earlier overnight prompt (`~/Desktop/COSC448_D2_V3_OVERNIGHT_PROMPT.md`).
6. **Manual fallback.** A faster manual workflow if automation is not appropriate (small sample, clipboard helper, CSV template),
   including how many minutes it would take.
7. **How these two detectors would be used in analysis** given their weak published accuracy on code, and what we should say about
   it in the report.

## How to behave

Open by summarising what you understand in a few lines and ask the 3-4 questions you most need answered (e.g. API budget? is it
acceptable to send student code outside? how big a sample? manual vs automated?). Keep answers short and concrete. Give a
recommendation, not just a survey. End each answer with the next decision needed from Gabriel.
