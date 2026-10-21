# How cohorts are compared

`scripts/09_cohort_comparison.py` (helpers in `scripts/stats.py`). The question is
whether **years** differ, so every test treats a repository (one team) as one
observation and the cohort year as the group.

| Question | Test | Why this one |
|---|---|---|
| Typical value per year | median and interquartile range; pooled total for size measures | metrics are skewed by a few very large or active teams; the median is not pulled by them |
| Do the three years differ at all? | **Kruskal–Wallis H** (rank-based one-way ANOVA), effect size epsilon-squared | no normality assumption; works with 19–26 repositories per year and with ties |
| Is there a steady trend 2023 → 2024 → 2025? | **Jonckheere–Terpstra**, p-value by 20,000 permutations of year labels | tests the ordered alternative directly; more powerful than Kruskal–Wallis when change is gradual |
| Which years differ? | **Dunn's test** on pooled ranks, Holm-adjusted within the three pairs | the standard post-hoc for Kruskal–Wallis; uses the same ranks |
| How big is the difference? | **Cliff's delta** (2025 vs 2023, also 2024 vs 2023 and 2025 vs 2024) with a 95% bootstrap CI | the probability a 2025 repository is higher minus the probability it is lower, from −1 to 1; abs(δ) ≥ 0.474 is large, ≥ 0.33 medium, ≥ 0.147 small (Romano et al. 2006) |
| Many metrics tested at once | **Holm** correction: over the 13 headline tests for the headline metrics, and over all 51 Kruskal–Wallis tests for the rest (both adjusted p-values are stored) | controls the chance of *any* false positive, without Bonferroni's loss of power |
| Are issue counts higher only because code is bigger? | **Negative-binomial regression**, count ~ year + offset(log KLOC), likelihood-ratio test | models issues *per thousand lines* while handling over-dispersed counts; gives rate ratios with 95% CIs |
| Yes/no properties (e.g. "has an AI trace") | **Cochran–Armitage** trend test | trend in a proportion across ordered years |

A metric **stands out** when its Holm-adjusted Kruskal–Wallis p < 0.05 **and** |δ| ≥
0.474. "Moderate evidence" means significant after Holm or significant on both tests
before correction; "weak evidence" means one uncorrected test only. The `pattern`
column uses the Dunn results to say whether 2025 differs from both earlier years, 2023
from both later years, or each year from the next.

Subsets: SonarQube measures use the 57 repositories SonarQube analysed fully (the C#,
Dart and vendored-grammar repositories in `config/partial_analysis.csv` are left out);
Radon/Pylint/Bandit measures use the 40 with at least 500 lines of Python; process
measures use all 68.
