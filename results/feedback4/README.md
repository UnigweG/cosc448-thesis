# Round 4, task 1: libraries declared vs imported (3 Dec notes)

Question from the notes: do the capstone repositories declare more libraries than they use, and is that more common in
the AI-era cohorts or in repositories with explicit AI traces?

Scripts: `scripts/60_dependencies.py` (counting), `scripts/61_dependencies_analysis.py` (tests and figure). Both read the
clones in `data/repos/<year>/` at the snapshot commit (`results/results.csv`; HEAD for 2022 and 2026).

## What is counted
- **Declared**: requirements*.txt, pyproject.toml, Pipfile (Python); package.json (JavaScript/TypeScript).
  composer.json, pom.xml, build.gradle, *.csproj, go.mod and pubspec.yaml are counted in `other_declared` only.
- **Imported**: distinct third-party top-level packages imported in .py (ast) and .js/.jsx/.ts/.tsx/.mjs/.cjs (regex);
  standard library, relative and repository-local names removed.
- **Unused, three tiers** (each stricter, each an upper bound on "unnecessary"):
  1. declared runtime library never imported (tools such as uvicorn/alembic and known name differences skipped);
  2. tier 1 without libraries that are usually transitive (certifi, idna, urllib3 ...), i.e. things nobody chose directly;
  3. tier 2 whose name does not appear in any other text file of the repository either.
- Only repositories with Python or JavaScript manifests and source enter the statistics (Unity/C#, Dart, PHP, Java
  stacks are left out: 2023 team-2 and team-14, 2022 database), so the n per year is 20 / 26 / 20 for 2023 / 24 / 25.
  2022 (3 usable repos) and 2026 (1) are shown for context only.

## Results (medians; Kruskal-Wallis across 2023, 2024, 2025, Holm-corrected over ten metrics)
| metric | 2023 | 2024 | 2025 | note |
|---|---|---|---|---|
| declared (Py+JS) | 56 | 67.5 | 40.5 | not significant (p = 0.30) |
| imported third-party | 25 | 41.5 | 35.5 | differs (Holm p = 0.019), driven by 2023 being low, not by 2025 |
| declared per KLOC | 7.0 | 4.7 | 1.1 | large drop in 2025 (eps² 0.56) |
| share declared never imported | 0.38 | 0.33 | 0.21 | trend, not significant after Holm |
| share never imported or mentioned (strictest) | 0.26 | 0.23 | 0.07 | clear drop in 2025 (eps² 0.33) |

Reading: the 2025 repositories do **not** declare more libraries and do **not** carry more unused ones; if anything they
declare fewer per line of code and leave fewer declared libraries untouched. The notes' hypothesis (LLMs recommend an
unnecessary number of libraries) is therefore not supported by this measure at cohort level.

## AI traces (`ai_trace_tests.csv`)
- Within 2025 (13 repos with an explicit trace, 7 without): no metric differs (all Holm p = 1.0).
- Pooled 2023-2025 (15 with, 51 without): traced repositories have fewer declared libraries per KLOC and a lower unused
  share, but nearly all traced repositories are from 2025, so this is the cohort effect above and not a separate AI
  effect. The within-2025 test is the fair comparison and shows nothing.

## Caveats
- "Unused" is static: dynamic imports, plugin systems, CLI tools and name mismatches can hide real use. The three tiers
  bracket this; the conclusion (no excess in 2025) holds in all three.
- Declared-per-KLOC uses SonarQube ncloc; 2025 repositories are larger, which lowers the rate by itself.
- 2023 team-20 declares 1045 libraries (a frozen environment); it is kept, rank tests are insensitive to it.
- Hand check on 4 repositories: declared counts equal or within 3 of an independent count (extra lines are pip options and
  duplicates across files); imported counts identical.

Files: `repo_dependencies.csv`, `repo_dependencies_with_size.csv`, `unused_detail.csv`, `year_summary.csv`,
`cohort_tests.csv`, `ai_trace_tests.csv`, `figs/dependencies_by_year.png`.
