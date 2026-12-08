"""Round 4 report: task 1 (libraries) and task 2 (what DroidCollection is, its fields, can samples be paired by task?).
Writes results/feedback4/droid_fields.csv, droid_neighbour_check.csv and results/feedback4/report.html (self-contained).
    .venv/bin/python scripts/62_feedback4_report.py
"""
import base64, html, sys
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, RESULTS

OUT = RESULTS / "feedback4"
d = pd.read_parquet(ROOT / "data" / "droidcollection" / "python_test.parquet")

# ---- nearest human neighbour check (does a "refined"/"generated" sample have its human original in the set?)
rows = []
for lab in ["MACHINE_GENERATED", "MACHINE_REFINED", "MACHINE_GENERATED_ADVERSARIAL"]:
    for src in ["TACO", "STARCODER_DATA", "THEVAULT_FUNCTION"]:
        h = d[(d.Label == "HUMAN_GENERATED") & (d.Source == src)]
        m = d[(d.Label == lab) & (d.Source == src)]
        if len(m) < 30: continue
        m = m.sample(min(300, len(m)), random_state=448)
        v = TfidfVectorizer(token_pattern=r"[A-Za-z_]\w+", lowercase=False, sublinear_tf=True).fit(pd.concat([h.Code, m.Code]))
        s = (v.transform(m.Code) @ v.transform(h.Code).T).max(axis=1).toarray().ravel()
        rows.append(dict(label=lab, source=src, n_sampled=len(m), median_best_similarity=round(float(np.median(s)), 2),
                         share_above_0_9=round(float((s > .9).mean()), 3), share_above_0_7=round(float((s > .7).mean()), 3)))
nn = pd.DataFrame(rows); nn.to_csv(OUT / "droid_neighbour_check.csv", index=False)

src = pd.crosstab(d.Source, d.Label)
src["total"] = src.sum(axis=1)
src = src.sort_values("total", ascending=False)
task_note = {
 "TACO": "Competitive-programming problems. Many solutions per problem exist, but the data carries no problem ID.",
 "THEVAULT_FUNCTION": "Functions with a docstring from open-source code. Human functions and AI functions are different functions; no link.",
 "STARCODER_DATA": "Whole files from public repositories. Machine versions are continuations or rewrites; the original is not named.",
 "DROID_PERSONAHUB": "AI-only (persona-written prompts). No human code at all, so no human counterpart.",
 "THEVAULT_INLINE": "Code snippets with inline comments. No link.",
 "THEVAULT_CLASS": "Classes. No link; no plain machine-generated class at all.",
 "LEETCODE": "Same problems exist, but a task ID is missing. Signature matching found only 2 human/AI pairs.",
 "CODEFORCES": "Competitive-programming problems; no problem ID.",
 "ATCODER": "Competitive-programming problems; no problem ID.",
 "ARXIV": "Code from papers; no link.",
 "OBSCURA_CODER": "Small adversarial set; no link."}
stbl = "".join(f"<tr><td>{html.escape(i)}</td>" + "".join(f"<td class=n>{int(r.get(c,0)):,}</td>" for c in
        ["HUMAN_GENERATED","MACHINE_GENERATED","MACHINE_REFINED","MACHINE_GENERATED_ADVERSARIAL","total"]) +
        f"<td>{html.escape(task_note.get(i,''))}</td></tr>" for i, r in src.iterrows())

fields = [
 ("id", "Row label such as dc000003. Unique per sample. Carries no task, source or pair meaning."),
 ("Code", "The Python code itself (median 19 code lines, max 272). This is the only thing the detector reads."),
 ("Label", "HUMAN_GENERATED, MACHINE_GENERATED, MACHINE_REFINED (a model rewrote or continued some code) or MACHINE_GENERATED_ADVERSARIAL (written to evade detectors)."),
 ("Generator", "'Human', or the model that wrote it: GPT-4o-mini, Qwen, Granite, Yi-Coder, DeepSeek, Phi, Llama ..."),
 ("Model_Family", "Generator grouped into a family (qwen, microsoft, 01-ai, gpt-4o-mini, human ...)."),
 ("Generation_Mode", "Human_Written, INSTRUCT (asked to write it), COMPLETE (finish a prefix), ADVERSARIAL."),
 ("Source", "The collection the task or code came from: TACO, THEVAULT_*, STARCODER_DATA, LEETCODE, CODEFORCES, ATCODER, DROID_PERSONAHUB ... It names the collection, not the individual problem."),
 ("Language", "Always Python in the split we use."),
 ("Sampling_Params", "Model settings used (max_tokens, temperature ...). Empty for human code."),
 ("Rewriting_Params", "For MACHINE_REFINED only: 'rewrite', or 'continue' with the percentage and place (from_start / in_middle) where the model took over. It does not say which human sample was the original."),
 ("sloc, comment_lines, inline_comments, docstring_lines", "Size and comment counts."),
 ("parse_ok, parse_error, classes, functions, methods, defs_total, top_level_defs", "Whether Python parses the code and how many definitions it has."),
 ("in_band, candidate", "Selection flags (inside our length band; usable as a mixing candidate). They look to come from this project's own scripts, not the original release."),
]
ftbl = "".join(f"<tr><td><code>{html.escape(a)}</code></td><td>{html.escape(b)}</td></tr>" for a, b in fields)
lab = d.Label.value_counts()
nntbl = "".join(f"<tr><td>{r.label}</td><td>{r.source}</td><td class=n>{r.n_sampled}</td><td class=n>{r.median_best_similarity}</td>"
                f"<td class=n>{r.share_above_0_9:.1%}</td><td class=n>{r.share_above_0_7:.1%}</td></tr>" for r in nn.itertuples())

# ---- task 1 tables
ys = pd.read_csv(OUT / "year_summary.csv")
ct = pd.read_csv(OUT / "cohort_tests.csv").set_index("metric")
ai = pd.read_csv(OUT / "ai_trace_tests.csv")
show = [("declared_pyjs", "Libraries declared (Python + JavaScript)"), ("imported_total", "Third-party libraries imported"),
        ("declared_per_kloc", "Declared per 1,000 lines"), ("unused_share", "Share declared, never imported"),
        ("unused_direct_share", "…without transitive libraries"), ("unused_unref_share", "…and not mentioned anywhere (strictest)")]
def med(y, m):
    r = ys[(ys.cohort_year == y) & (ys.metric == m)].iloc[0]; return r["median"], r["n_used"]
t1 = ""
for m, name in show:
    cells = ""
    for y in (2022, 2023, 2024, 2025, 2026):
        v, n = med(y, m); cells += f"<td class=n>{v:.2f}<br><small>n={int(n)}</small></td>" if m.endswith(("share", "kloc")) else f"<td class=n>{v:.0f}<br><small>n={int(n)}</small></td>"
    t = ct.loc[m]; t1 += f"<tr><td>{name}</td>{cells}<td class=n>{t.p_kw:.3f}<br><small>Holm {t.holm_kw:.3f}</small></td></tr>"
a25 = ai[ai.scope == "2025 only"]
aitbl = "".join(f"<tr><td>{r.label}</td><td class=n>{r.median_with:.2f}</td><td class=n>{r.median_without:.2f}</td><td class=n>{r.p_mw:.2f}</td></tr>" for r in a25.itertuples())
img = base64.b64encode((OUT / "figs" / "dependencies_by_year.png").read_bytes()).decode()

import json
SF = OUT / "samefunc"
cv = pd.read_csv(SF / "curve.csv"); mc = pd.read_csv(SF / "matched_vs_control.csv"); bl = json.load(open(SF / "build_log.json"))
def sf_rows(mat, scope="primary (k>=3)"):
    out = ""
    for lv in (0, .25, .5, .75, 1.0):
        m = cv[(cv.scope == scope) & (cv.material == mat) & (cv.placement == "matched") & (cv.level == lv)].iloc[0]
        c = cv[(cv.scope == scope) & (cv.material == mat) & (cv.placement == "control") & (cv.level == lv)].iloc[0]
        d = mc[(mc.scope == scope) & (mc.material == mat) & (mc.level == lv)].iloc[0]
        out += (f"<tr><td class=n>{int(lv*100)}%</td><td class=n>{m.mean_ai_share*100:.0f}%</td>"
                f"<td class=n>{m.mean_p_ai:.2f} <small>({m.ci_lo:.2f}-{m.ci_hi:.2f})</small></td><td class=n>{m.flagged_0_773*100:.0f}%</td>"
                f"<td class=n>{c.mean_p_ai:.2f} <small>({c.ci_lo:.2f}-{c.ci_hi:.2f})</small></td><td class=n>{c.flagged_0_773*100:.0f}%</td>"
                f"<td class=n>{d.mean_diff_matched_minus_control:+.3f}<br><small>p={d.p_wilcoxon:.2f}</small></td></tr>")
    return out
sfw, sff = sf_rows("whole file"), sf_rows("functions only")
sfimg = base64.b64encode((SF / "figs" / "samefunction_curve.png").read_bytes()).decode()
hb = pd.read_csv(SF / "human_baseline.csv").set_index("material")

page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>COSC 448 – Round 4: libraries and DroidCollection</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
body{{font:16px/1.55 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:980px;margin:2rem auto;padding:0 1rem;color:#1d2433}}
h1{{font-size:1.7rem;margin-bottom:.2rem}}h2{{margin-top:2.4rem;border-bottom:2px solid #e3e7ee;padding-bottom:.3rem}}h3{{margin-top:1.6rem}}
table{{border-collapse:collapse;width:100%;margin:.8rem 0;font-size:.92rem}}th,td{{border:1px solid #d9dee8;padding:.4rem .55rem;vertical-align:top;text-align:left}}
th{{background:#f1f4f9}}td.n{{text-align:right;white-space:nowrap}}small{{color:#667}}code{{background:#f1f4f9;padding:0 .25rem;border-radius:3px}}
.box{{background:#f6f8fc;border-left:4px solid #1f5aa6;padding:.7rem 1rem;margin:1rem 0}}.warn{{border-left-color:#d9701a}}img{{max-width:100%}}
.meta{{color:#667;font-size:.9rem}}</style></head><body>
<h1>Round 4: libraries per repository, and what DroidCollection can and cannot do</h1>
<div class="box"><b>Summary of the three tasks</b><ol>
<li><a href="#t1">Libraries per repository.</a> Repositories from 2025 do not declare more libraries than earlier years, and they leave fewer declared libraries unused. Within 2025, repositories with and without explicit AI traces do not differ.</li>
<li><a href="#t2">DroidCollection.</a> It is a pool of independent labelled snippets with no task, problem or pair ID, so human and AI samples cannot be matched by task. Signature matching found 2 pairs and nearest-neighbour similarity found no recorded originals.</li>
<li><a href="#t3">LiveCodeBench.</a> It has problems, tests and AI generations but no verified human solutions, so it cannot serve as a human-vs-AI benchmark by itself.</li></ol>
<a href="#bm">What we use instead:</a> benchmark v2, with 243 Python (727 overall) human/AI pairs for the same function, built by this project. <a href="#sf">Same-function mixing (run):</a> swapping the AI version of the same functions into human files raises P(AI) but not significantly more than unrelated AI code, and about half of the untouched human files are already flagged as AI.</div>
<p class="meta">COSC 448 · from the 3 Dec notes · generated by <code>scripts/62_feedback4_report.py</code></p>

<h2 id="t1">Task 1. Do the capstone repositories declare more libraries than they use?</h2>
<div class="box"><b>Answer.</b> No sign of it. 2025 repositories declare no more libraries, and fewer per line of code, and they leave fewer declared libraries unused than 2023 and 2024. Repositories with explicit AI traces do not differ from those without within 2025.</div>
<h3>Method</h3>
<p>For each of the 73 cloned repositories, at its snapshot commit, I read the dependency files (<code>requirements*.txt</code>, <code>pyproject.toml</code>, <code>Pipfile</code>, <code>package.json</code>) and parsed every Python and JavaScript/TypeScript source file for imports. A library counts as <i>unused</i> if it is declared but never imported. Because this is a static check, I report three versions, each stricter: (1) never imported; (2) also excluding libraries that normally arrive as another library's dependency (certifi, idna ...); (3) also not mentioned in any other text file of the repository. Repositories built on Unity/C#, Dart or PHP have no import count, so they are excluded (3 repositories). Hand check on four repositories: imported counts identical; declared counts within 3.</p>
<h3>Medians per cohort</h3>
<table><tr><th>Metric</th><th>2022</th><th>2023</th><th>2024</th><th>2025</th><th>2026</th><th>2023–25 test (Kruskal-Wallis)</th></tr>{t1}</table>
<p class="meta">2022 and 2026 are single partial cohorts, shown for context only. Medians with n = repositories used.</p>
<img alt="Libraries by year" src="data:image/png;base64,{img}">
<h3>What it means</h3>
<ul><li>Libraries declared per repository do not differ significantly across 2023–2025.</li>
<li>Declared per 1,000 lines is much lower in 2025 (1.1 against 7.0 and 4.7). Part of that is size: the 2025 median repository has 40.9k lines against 11.6k in 2023.</li>
<li>The strictest unused share falls from 0.26 and 0.23 to 0.07 in 2025, so declared-but-unused libraries are rarer, not commoner (strictest tier: 18 of the 20 repositories in 2025 had at least 10 checked libraries).</li>
<li>The hypothesis "LLMs recommend an unnecessary number of libraries" is therefore not supported by this measure at cohort level.</li></ul>
<h3>Within 2025: repositories with an explicit AI trace (13) against without (7)</h3>
<table><tr><th>Metric</th><th>Median with trace</th><th>Median without</th><th>p (Mann-Whitney)</th></tr>{aitbl}</table>
<p>No metric differs. Pooling all years makes traced repositories look cleaner, but that is the cohort effect, since almost all traced repositories are from 2025.</p>
<div class="box warn"><b>Limits.</b> "Unused" can be a false alarm (dynamic imports, command-line tools, plugins). Sample sizes are small (20 to 26 repositories per year). Evidence of AI use is limited to explicit traces, so repositories without traces may still have used AI.</div>

<h2 id="t2">Task 2. What DroidCollection is, and can its samples be matched by task?</h2>
<div class="box warn"><b>Answer.</b> No. DroidCollection is a pool of labelled human and machine Python snippets. It has no task or problem ID, so you cannot take an AI sample and find the human sample that solves the same task or function. Signature matching found 2 pairs, and nearest-neighbour similarity shows the human originals of machine "refined" code are not in the set.</div>
<h3>What it is</h3>
<p>DroidCollection is the labelled dataset behind the DroidDetect AI-code detector. In this project I use its Python test split only, because DroidDetect was trained on the train split: <b>{len(d):,}</b> samples, {lab['HUMAN_GENERATED']:,} human and {len(d)-lab['HUMAN_GENERATED']:,} machine ({lab['MACHINE_GENERATED']:,} generated, {lab['MACHINE_REFINED']:,} refined, {lab['MACHINE_GENERATED_ADVERSARIAL']:,} adversarial). Each row is one independent snippet with a label. It was built to teach and test detection, not to compare the same task written by a human and by a model.</p>
<h3>The fields</h3>
<table><tr><th>Field</th><th>What it holds</th></tr>{ftbl}</table>
<p>No field identifies the task, the problem, the original sample or a partner sample. <code>Source</code> is the closest, but it names a whole collection (for example TACO has about 11,600 samples).</p>
<h3>Samples by source and label</h3>
<table><tr><th>Source</th><th>Human</th><th>Generated</th><th>Refined</th><th>Adversarial</th><th>Total</th><th>Can we pair by task?</th></tr>{stbl}</table>
<h3>Can we find the matching human code for a machine sample?</h3>
<p>Three checks:</p>
<ol><li><b>Fields.</b> None carries a task or pair identifier. <code>Rewriting_Params</code> for refined code records only the mode and percentage, not an original.</li>
<li><b>Signature matching.</b> Matching LeetCode function signatures between human and machine samples found only <b>2</b> same-task pairs.</li>
<li><b>Nearest human neighbour.</b> For a sample of 300 machine snippets per label and source, I looked up the most similar human snippet from the same source (TF-IDF cosine on identifiers). If refined code had its original in the set, many would score near 1.0.</li></ol>
<table><tr><th>Label</th><th>Source</th><th>Sampled</th><th>Median best similarity</th><th>Above 0.9</th><th>Above 0.7</th></tr>{nntbl}</table>
<p>For STARCODER_DATA and THEVAULT_FUNCTION almost no machine sample has a near copy among the human samples, and refined code looks like generated code. Only TACO shows a few near matches, at the same level for generated and refined code, which is consistent with several solutions to one popular problem rather than a recorded pairing. Without a problem ID these cannot be told apart reliably.</p>
<h2 id="t3">Task 3. Could LiveCodeBench be used instead?</h2>
<div class="box warn"><b>Answer.</b> Not on its own. LiveCodeBench is a benchmark for testing how well models solve programming problems. Its dataset (problems from LeetCode, AtCoder and Codeforces, 880 problems in release v5, to January 2025) holds problem descriptions, example inputs and outputs, and hidden tests. The dataset page lists no human solutions. This was checked from the public dataset and repository pages; I did not download the data, so the exact column list is unconfirmed.</div>
<table><tr><th>What a human-vs-AI same-task test needs</th><th>LiveCodeBench</th></tr>
<tr><td>AI solutions to a known problem</td><td>Yes. A separate <code>submissions</code> repository holds generated code from about 70 models, all solving the same problems. I did not open a model folder, so samples per problem and format are unchecked.</td></tr>
<tr><td>Human solutions to the same problem</td><td>No. They would have to come from contest submission pages (licensing and effort) or another dataset such as CodeNet.</td></tr>
<tr><td>A trustworthy "human" label</td><td>Doubtful. The problems date from 2023 to 2025, when contestants may have used AI, so a human submission is not guaranteed human.</td></tr></table>
<p>I found no paper that uses LiveCodeBench for human-vs-AI code detection. Related detection work uses APPS, CodeNet and CoDet-M4 instead. Conclusion: LiveCodeBench could give the AI half of a pair, but we would still need a verified-human half, so we do not use it. Benchmark v2 below already provides both halves.</p>

<h2 id="bm">What we use instead: benchmark v2 (where the same-function pairs come from)</h2>
<div class="box"><b>Short answer.</b> Each pair is one <b>human-written function</b> and one <b>AI-written version of that same function</b>. The human function comes from a public repository that predates AI coding tools. The AI version was written by a small local language model, from the human function or its signature. The pairs were built by this project, in <code>scripts/ai_detect/benchmark.py</code>.</div>
<h3>The human side</h3>
<ul><li>Functions from <b>47 public, student-style GitHub repositories</b> (not COSC 499 code), cloned under <code>data/external/human/</code> (list in <code>config/ai_human_repos.txt</code> of the report source folder).</li>
<li>A function is kept only if <b>every one of its lines was last authored before 21 June 2022</b>, the date GitHub Copilot became generally available, checked with <code>git blame</code>. This is the evidence that the code is human; it is a date rule, not proof of authorship.</li></ul>
<h3>The AI side</h3>
<p>For each human function, a model writes one counterpart in one of three ways, rotated across the functions:</p>
<table><tr><th>Mode</th><th>What the model is given</th><th>Python pairs</th></tr>
<tr><td><code>reimplement</code></td><td>The function signature, its docstring or leading comment, and the file path. It writes the body itself.</td><td class=n>91</td></tr>
<tr><td><code>complete</code></td><td>The first ~25% of the human function. It writes the rest, like autocomplete.</td><td class=n>80</td></tr>
<tr><td><code>refine</code></td><td>The whole human function. It improves it (the same idea as DroidCollection's "machine-refined").</td><td class=n>72</td></tr></table>
<ul><li>Generators: <b>Qwen2.5-Coder-7B-Instruct</b> and <b>Llama-3.2-3B-Instruct</b>, both 4-bit, run locally through <code>mlx_lm.server</code> on this machine (default temperature 0.7 in the script). The code refuses any non-local address, so no code leaves the machine.</li>
<li>Every AI function keeps the ID of the human function it came from (<code>group</code>), so each pair is a human function and its own AI counterpart on the same task.</li>
<li>For code that is not a whole function (the JavaScript/TypeScript windows), AI replies are cut to the human length so length and a closed ending cannot give the label away. Whole Python functions are <b>not</b> cut, so Python pairs can differ in length. A separate leak check on shape features was also run; I did not re-run it here.</li>
<li>Train, validation and test are split by <b>repository</b> (60/20/20), so a repository never appears in two sets.</li></ul>
<h3>Size</h3>
<table><tr><th></th><th>Pairs (human + AI function)</th><th>Repositories</th></tr>
<tr><td>All languages</td><td class=n>727 (1,454 functions)</td><td class=n>47</td></tr>
<tr><td>Python only</td><td class=n>243 (486 functions)</td><td class=n>19</td></tr>
<tr><td>JavaScript and TypeScript</td><td class=n>484</td><td class=n>32 (some repositories have both Python and JS/TS)</td></tr></table>
<p>The Python pairs sit in 79 files: 50 files hold at least two pairs and 32 hold three or more. That is what makes mixing at different proportions possible within one file.</p>
<h3>Strengths and weaknesses compared with DroidCollection</h3>
<table><tr><th></th><th>Benchmark v2</th><th>DroidCollection</th></tr>
<tr><td>Same task or function in both versions</td><td>Yes, by construction</td><td>No, no task ID</td></tr>
<tr><td>Human code verified as pre-AI</td><td>Yes, by line dates</td><td>Taken from existing collections</td></tr>
<tr><td>AI models</td><td>Only two small local models (3B and 7B, 4-bit); may look less like GPT-4 or Claude code</td><td>Many models, including GPT-4o-mini</td></tr>
<tr><td>Size</td><td>243 Python pairs</td><td>32,810 Python samples</td></tr>
<tr><td>Independence of the AI version</td><td>Refine and complete start from the human code, so they are partly human-influenced</td><td>Mostly independent generations</td></tr></table>
<p>Because the AI is from small local models, results on benchmark v2 may overstate or understate how a detector handles code from large commercial models. This is why the two datasets are complementary: benchmark v2 for same-function tests, DroidCollection for variety of generators.</p>
<h2 id="sf">Same-function mixing experiment (run)</h2>
<div class="box"><b>Answer in one paragraph.</b> Swapping AI versions of the <i>same</i> functions into real human files raises DroidDetect's P(AI) and the share of files flagged, but not much more than swapping in AI code from an unrelated task: the difference between the two is small and not statistically significant here. The larger finding is a problem with the starting point: <b>about half of the untouched human files are already flagged as AI</b> at the 0.773 cut, so there is little room to rise and the detector is unreliable on this human code.</div>
<h3>What was done</h3>
<ol><li><b>Material:</b> the Python pairs of benchmark v2. All 243 human functions were found in the cloned repositories at their recorded lines. A pair was usable only if the AI function parses alone and the file still parses after it replaces the human function with the same indentation: <b>{bl["pairs_usable"]} of {bl["pairs_total"]}</b> were. They sit in {bl["files_k_ge_2"]} files with at least two usable pairs, {bl["files_k_ge_3"]} with at least three.</li>
<li><b>Mixing:</b> in each human file, 0, 25, 50, 75 or 100% of its usable pair functions are replaced by the AI version of the same function (taken in a seeded random order, nested, so 25% is inside 50%). The rest of the file stays human.</li>
<li><b>Control:</b> the same number of functions is replaced by AI functions of a <i>different</i> task: another pair from another repository, nearest in length. This separates "the text contains AI code" from "the AI code is the counterpart of what was there".</li>
<li><b>Second view, functions only:</b> the same swaps on the file's pair functions joined together without the surrounding file.</li>
<li><b>Scoring:</b> DroidDetect-Large-Binary, identical to the earlier Part C scorer (same chunking and averaging), threshold 0.773, seed 448. The rules, including that the main analysis uses files with at least 3 usable pairs, were written before scoring (<code>scripts/63_samefunction_mixing.py</code>). 682 distinct texts were scored with no failures; 2 mixed texts did not parse and their files were left out of the comparison.</li></ol>
<h3>The unmixed human files are already flagged</h3>
<p>At 0% AI, whole human files have a mean P(AI) of <b>{hb.loc["whole file","mean"]:.2f}</b> and <b>{hb.loc["whole file","flagged_0_773"]*100:.0f}%</b> are flagged at 0.773 ({hb.loc["whole file","count"]:.0f} files; at the default 0.5 cut it is about 88%). Their functions alone are similar ({hb.loc["functions only","mean"]:.2f}, {hb.loc["functions only","flagged_0_773"]*100:.0f}%). This agrees with the Part C finding that human code cut from files scores 0.665 on its own. These files are student-style public code from before AI tools, so they should count as human; the detector's false-positive rate on them is high.</p>
<h3>Results: whole files (29 human files with at least 3 usable pairs)</h3>
<table><tr><th rowspan=2>Functions replaced</th><th rowspan=2>AI share of file</th><th colspan=2>Same function (AI)</th><th colspan=2>Different task (AI)</th><th rowspan=2>Difference in P(AI)<br><small>same minus different, Wilcoxon</small></th></tr>
<tr><th>Mean P(AI) <small>(95% CI)</small></th><th>Flagged</th><th>Mean P(AI) <small>(95% CI)</small></th><th>Flagged</th></tr>{sfw}</table>
<h3>Results: the functions alone</h3>
<table><tr><th rowspan=2>Functions replaced</th><th rowspan=2>AI share of text</th><th colspan=2>Same function (AI)</th><th colspan=2>Different task (AI)</th><th rowspan=2>Difference in P(AI)<br><small>same minus different, Wilcoxon</small></th></tr>
<tr><th>Mean P(AI) <small>(95% CI)</small></th><th>Flagged</th><th>Mean P(AI) <small>(95% CI)</small></th><th>Flagged</th></tr>{sff}</table>
<p class="meta">Confidence intervals resample files (2,000 times). "Flagged" = P(AI) above 0.773. All 49 files with at least 2 pairs give the same picture (<code>results/feedback4/samefunc/curve.csv</code>).</p>
<img alt="Same-function mixing curve" src="data:image/png;base64,{sfimg}">
<p class="meta">Grey dashed line: the earlier Part C whole-file result (human code added to AI files), drawn at the AI share of those texts, for orientation only. It runs in the opposite direction (AI files gaining human code) and uses other base files, so the lines are not a like-for-like comparison.</p>
<h3>What it shows</h3>
<ul><li><b>Direction is right.</b> In whole files, flagged files rise from {cv[(cv.scope=="primary (k>=3)")&(cv.material=="whole file")&(cv.placement=="matched")&(cv.level==0)].flagged_0_773.iloc[0]*100:.0f}% to {cv[(cv.scope=="primary (k>=3)")&(cv.material=="whole file")&(cv.placement=="matched")&(cv.level==1)].flagged_0_773.iloc[0]*100:.0f}% when all matched functions are AI, though the AI share of the whole file only reaches about 46% because the rest stays human. On the functions alone it rises to about 97%.</li>
<li><b>Most of the rise comes early.</b> Mean P(AI) goes from 0.75 to 0.82 with the first quarter swapped, then flattens at about 0.87. The detector is close to its ceiling already.</li>
<li><b>Matching the task does not matter much.</b> Same-function AI code gives a slightly higher P(AI) than different-task AI code (about +0.03 to +0.06 in whole files), but no comparison is significant (p between 0.06 and 0.41 across levels), and with 29 files a small real effect could be missed.</li>
<li><b>So the earlier weak reaction in Part C was not simply caused by unrelated code.</b> Matching the task did not change the picture. The more important limit is that this detector already flags most of the human code used here, whether mixed or not.</li></ul>
<div class="box warn"><b>Limits.</b> Small sample: 29 files (49 in the check). The AI code is from two small local models (3B and 7B), not commercial models. Refine and complete versions begin from the human code, so they are close to it by construction. The control also differs in repository style, not only in task. Part C and this experiment mix in opposite directions, so only the direction of change is comparable. Whole-file results cover only the part of each file that has a benchmark function.</div>
<div class="box"><b>Decision for you.</b> Use benchmark v2 as the same-function dataset, treat DroidCollection as unmatched samples, set LiveCodeBench aside, and note the high false-positive rate of DroidDetect on human code from these repositories when interpreting any mixing result.</div>
</body></html>"""
(OUT / "report.html").write_text(page, encoding="utf-8")
print("wrote", OUT / "report.html", len(page))
