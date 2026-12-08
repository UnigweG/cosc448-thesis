# Code Quality in COSC 499 Capstone Repositories

COSC 448 Directed Studies, UBC Okanagan.
Gurkirn Kaur and Gabriel Unigwe, supervised by Dr. Bowen Hui.

This project mines the COSC 499 capstone repositories from three cohorts and asks two questions:

1. **How good is the code, and how did the teams work?** Code quality comes from the supervisor's metrics document ([`docs/references/Metrics.pdf`](docs/references/Metrics.pdf)) plus SonarQube, Radon, Pylint, Bandit and vulture. Process metrics (review, collaboration, velocity) come from the git history and the GitHub API.
2. **How much of the code was written with AI tools?** Explicit traces in the history (co-author trailers, agent accounts, config files), plus AI-code detectors (DroidDetect, Binoculars and our own BinoDroid), checked against a pre-2022 human baseline and public AI-labelled repos.

| Cohort | GitHub organisation |
|--------|---------------------|
| 2023   | `COSC-499-W2023`    |
| 2024   | `COSC-499-W2024`    |
| 2025   | `COSC-499-W2025`    |

The 2022 cohort (`UBCO-COSC-499-Summer-2022`, pre-AI) and one 2026 capstone repo are used as extra comparison points in the detector work.

## Layout

    config/        repo lists (cohorts, pre-AI baseline, public AI repos), pylintrc, dead-code rules, repo codes
    scripts/       pipeline scripts, numbered in run order
      ai_detect/   detector code (zero-shot, DroidDetect, BinoDroid, stylometric, benchmark)
      report/      helpers that build and check the D2 Word report
    tests/         pytest suite (fixture repos, mocked SonarQube)
    results/       CSV outputs (see results/CSV_GUIDE.md)
      feedback*/   analyses for each round of supervisor feedback
    figures/       report figures (from 11_figures.py)
    docs/          metric definitions, SonarQube mapping, AI detection, dead code, statistics
    data/, logs/   clones, GitHub API data, detector databases and logs (git-ignored)

## Setup

Prerequisites: `git`, GitHub CLI (`gh`) logged in with read access to the organisations, `sonar-scanner`, and a SonarQube server on `localhost:9000` (version 26.9.0 was used for the report).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt       # code quality and process metrics
.venv/bin/pip install -r requirements-ai.txt    # AI detectors (torch, transformers); a GPU helps
cp .env.example .env                            # set SONAR_TOKEN (a SonarQube *user* token)
```

`requirements.txt` pins every package, including transitive ones, and everything in `results/` was produced with Python 3.14.0. The detector models are downloaded from Hugging Face on first run. `ANTHROPIC_API_KEY` is only needed to regenerate the benchmark in `10_ai_detect.py`.

All GitHub access is read-only: every clone has its push URL set to `DISABLED` and a pre-push hook that refuses to push.

## Pipeline

Scripts are numbered by stage. Each script's docstring states its inputs, outputs and options; run with `.venv/bin/python scripts/<name>`. Every script is safe to re-run, and a re-run measures the same commit (fetching does not move a clone's `HEAD`).

| Scripts | Stage | Main outputs |
|---------|-------|--------------|
| `00`–`02b` | SonarQube catalogue, repo inventory, cloning (incl. PR heads), commit stats, tech stack | `results/repo_inventory*.csv` |
| `03`–`04d` | SonarQube scans and exports, issue breakdown, dead code, version comparison | `results/sonarqube_metrics.csv`, `results/sonar_*` |
| `05`, `05b` | Radon, Pylint, Bandit; vulture for Python dead code | `results/custom_metrics.csv` |
| `06` | Merge everything into one table | `results/results.csv` |
| `07`–`08` | GitHub PRs, reviews and issues; process metrics and AI traces ([definitions](docs/process_metrics.md)) | `results/process_metrics.csv`, `results/ai_signals.csv` |
| `09`–`09d` | Cohort comparison, language confound, dead-code sensitivity ([statistics](docs/statistics.md)) | `results/` |
| `10`–`10c` | AI-share estimation, demo, BinoDroid detector ([method](docs/ai_detection.md)) | `data/ai/`, `results/` |
| `11`–`13`, `19` | Figures, repo codes, build and number-check the D2 report, plain-language explainer | `figures/`, report `.docx` |
| `14`–`18` | Pre-2022 human baseline, AI-trace layer, public AI repos, bias check, independent recomputation | `results/` |
| `20`–`30` | File-level detectors, PR file overlap, descriptive stats, git history, comment-stripped rescoring, detector link and drivers | `results/detect/`, `results/pr_overlap/`, `results/feedback/` |
| `32`–`35` | Comment variants (all / inline-only / none) scored with DroidDetect | `results/feedback2/` |
| `36`–`56` | Round 3: file size, code structure, DroidCollection mixing experiments, comment-only text on ZeroGPT | `results/feedback3/part{A,B,C,D}/` |
| `60`–`63` | Round 4: libraries declared vs imported, DroidCollection pairing, same-function mixing | `results/feedback4/` |

Run order within the core pipeline is `00 → 01 → 02 → 02b → 03 → 04 → 05 → 06 → 07 → 08`, then the later stages in number order. A few dependencies to know:

- `results/repo_inventory_all.csv` (from `01`) is git-ignored, so `results/results.csv` cannot be rebuilt from committed files alone.
- `04_sonar_export.py` reads from the SonarQube server, so the analyses from `03` must still be there.
- `20_file_detect.py` is resumable and needs `--inventory` run first; its scores live in `data/detect/detect.sqlite`, which the later detector scripts read.
- Most per-repo scripts take `--only <year>/<repo>` (or `<org>/<repo>`) to redo a single repo.

Outputs contain aggregates and pseudonymous repo codes (`R23-01`, ...) only, no student names or logins.

## Tests

```bash
.venv/bin/python -m pytest -q tests
```

The tests use small fixture repos and a mocked SonarQube API, so they need neither the clones nor a running server. `test_report_numbers.py` also needs the built D2 report, which is kept locally and not in the repo.
