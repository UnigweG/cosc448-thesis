"""Build the in-domain benchmark that every detector is trained, calibrated and tested on.

Why our own benchmark: published detectors lose most of their accuracy on data unlike
their training set (Suh et al. 2024: ~80% within dataset, ~50% across), and student
capstone code is unlike LeetCode or GitHub-library code. So accuracy has to be measured on
student-style project code itself.

  HUMAN  units from public pre-2022 student-style repositories whose every line was last changed by a commit
         authored before 2022-06-21 (GitHub Copilot general availability; ChatGPT followed
         on 2022-11-30). These are the earlier cohorts in the course's ten-year window.
  AI     for each human unit, an LLM writes a counterpart in one of three ways that mirror
         how students use these tools:
           reimplement  given the signature, docstring/leading comment and file path,
                        write the body (GPTSniffer / DetectCodeGPT protocol)
           complete     given the first ~25% of the unit, write the rest (autocomplete)
           refine       given the human code, improve it (DroidCollection "machine-refined")
         Several generator models should be used (e.g. one Claude, one GPT, one open model),
         because detectors generalise poorly to unseen generators.
  REAL   (test only) units in the 2024/2025 repositories whose lines come mostly from
         AI-traced commits (provenance.py); these check that what works on generated
         counterparts also works on real student-AI code.

Every AI unit keeps the id of the human unit it came from (`group`), and the
train/validation/test split is done by group, so a unit and its counterparts are never
split across sets.
"""
import ast
import datetime as dt
import json
import os
import re
import subprocess

import numpy as np

COPILOT_GA = dt.datetime(2022, 6, 21, tzinfo=dt.timezone.utc)

SYSTEM = ("You are an AI coding assistant helping a university student team build their "
          "capstone software project. Reply with code only, in one fenced code block.")
PROMPTS = {
    "reimplement": ("Implement this {language} function for our project (file `{path}`). "
                    "Keep the same name and parameters.\n\n```{language}\n{stub}\n```"),
    "complete": ("Complete this {language} code from our project (file `{path}`). "
                 "Return the full code including the part shown.\n\n```{language}\n{prefix}\n```"),
    "refine": ("Improve this {language} code from our project (file `{path}`): make it cleaner "
               "and more robust without changing what it does. Return the full code.\n\n"
               "```{language}\n{code}\n```"),
}


def _git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True,
                          errors="replace").stdout


def line_dates(repo, sha, path):
    """{line_no: author datetime (UTC)} for a file at `sha`."""
    out = _git(repo, "blame", "--line-porcelain", "-w", sha, "--", path)
    times, result, cur, ln = {}, {}, None, None
    for line in out.splitlines():
        m = re.match(r"^([0-9a-f]{40}) \d+ (\d+)", line)
        if m:
            cur, ln = m.group(1), int(m.group(2))
        elif line.startswith("author-time ") and cur:
            times[cur] = dt.datetime.fromtimestamp(int(line.split()[1]), dt.timezone.utc)
        elif line.startswith("\t") and cur:
            result[ln] = times.get(cur)
    return result


def pre_ai_units(repo, sha, units, cutoff=COPILOT_GA):
    """Keep units whose every line was last authored before `cutoff`."""
    keep, cache = [], {}
    for u in units:
        if u.path not in cache:
            cache[u.path] = line_dates(repo, sha, u.path)
        dates = [cache[u.path].get(i) for i in range(u.start, u.end + 1)]
        if dates and all(d is not None and d < cutoff for d in dates):
            keep.append(u)
    return keep


def stub_for(unit):
    """Signature plus docstring / leading comments, the prompt for 'reimplement'."""
    lines = unit.text.splitlines()
    if unit.language == "python":
        try:
            fn = ast.parse(unit.text).body[0]
            head_end = fn.body[0].lineno - 1
            doc = ast.get_docstring(fn)
            stub = "\n".join(lines[:head_end])
            indent = " " * (fn.col_offset + 4)
            if doc:
                stub += f'\n{indent}"""{doc}"""'
            return stub + f"\n{indent}..."
        except (SyntaxError, IndexError, AttributeError, TypeError):  # e.g. the first node is an `if`
            pass
    head = []
    for l in lines:
        head.append(l)
        if "{" in l or l.rstrip().endswith(":") or len(head) >= 3:
            break
    return "\n".join(head) + "\n    // ..."


def prompt_for(unit, mode):
    lines = unit.text.splitlines()
    return PROMPTS[mode].format(language=unit.language, path=unit.path, stub=stub_for(unit),
                                prefix="\n".join(lines[:max(2, len(lines) // 4)]), code=unit.text)


def extract_code(reply):
    m = re.search(r"```[\w+-]*\n(.*?)```", reply, re.S)
    return (m.group(1) if m else reply).strip("\n")


def normalize_text(text):
    """The same clean-up for every text a detector sees, human or AI.

    A human method sits inside a class and starts indented; a model's reply comes back
    dedented. Without this a detector could separate the classes on leading whitespace
    alone. Tabs are expanded, the common indent removed, trailing spaces stripped and
    blank lines at either end dropped."""
    import textwrap
    lines = [l.rstrip() for l in text.expandtabs(4).splitlines()]
    body = textwrap.dedent("\n".join(lines))
    return body.strip("\n")


def split_model_url(model):
    """'name@http://host:port/v1' -> ('name', url); a bare name has no URL of its own.

    Lets two local servers (one per open model) be addressed from one --generator list."""
    name, _, url = model.partition("@")
    return name, (url or None)


def generate(prompt, provider, model, temperature=0.7, max_tokens=2048):
    """One completion from an LLM API. Keys come from the environment
    (ANTHROPIC_API_KEY / OPENAI_API_KEY); `openai` also covers any OpenAI-compatible
    server (vLLM, Ollama) through OPENAI_BASE_URL, which is how to add an open model."""
    if provider == "anthropic":
        import anthropic
        r = anthropic.Anthropic().messages.create(
            model=model, max_tokens=max_tokens, temperature=temperature, system=SYSTEM,
            messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    if provider in ("openai", "local"):
        import openai
        model, base_url = split_model_url(model)
        if provider == "local":  # D2 rule: student code and prompts never leave this machine
            from urllib.parse import urlparse
            if urlparse(base_url or "").hostname not in ("127.0.0.1", "localhost", "::1"):
                raise ValueError("the local provider needs model@http://127.0.0.1:PORT/v1")
        client = openai.OpenAI(base_url=base_url or os.environ.get("OPENAI_BASE_URL"),
                               api_key=os.environ.get("OPENAI_API_KEY") or "none")
        r = client.chat.completions.create(
            model=model, temperature=temperature, max_tokens=max_tokens,
            messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}])
        return r.choices[0].message.content
    raise ValueError(f"unknown provider {provider}")


def split_groups(groups, fractions=(0.6, 0.2, 0.2), seed=0):
    """Assign each group to train / val / test."""
    uniq = np.array(sorted(set(groups)))
    rng = np.random.default_rng(seed)
    rng.shuffle(uniq)
    a = int(fractions[0] * len(uniq))
    b = a + int(fractions[1] * len(uniq))
    which = {g: ("train" if i < a else "val" if i < b else "test") for i, g in enumerate(uniq)}
    return [which[g] for g in groups]


def write_jsonl(rows, path):
    import gzip
    with gzip.open(path, "wt") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def read_jsonl(path):
    import gzip
    with gzip.open(path, "rt") as f:
        return [json.loads(l) for l in f if l.strip()]


def sample_units(by_repo, max_per_repo, max_total, seed=0):
    """Pick units without letting large repositories dominate.

    by_repo: {repo: [unit, ...]}. Each repository contributes at most max_per_repo units
    (random, seeded), then the pool is cut to max_total by drawing round-robin across
    repositories, so small repositories keep their share. Returns [(repo, unit)]."""
    rng = np.random.default_rng(seed)
    picked = {}
    for repo in sorted(by_repo):
        us = list(by_repo[repo])
        order = rng.permutation(len(us))[:max_per_repo]
        picked[repo] = [us[i] for i in order]
    out, depth = [], 0
    while len(out) < max_total and any(depth < len(v) for v in picked.values()):
        for repo in sorted(picked):
            if depth < len(picked[repo]) and len(out) < max_total:
                out.append((repo, picked[repo][depth]))
        depth += 1
    return out


def pick_mode(unit, index, modes):
    """Rotate through the modes; 'reimplement' needs a signature, so only functions get it."""
    mode = modes[index % len(modes)]
    if mode == "reimplement" and unit.kind != "function":
        others = [m for m in modes if m != "reimplement"]
        mode = others[index % len(others)] if others else "refine"
    return mode


class GenerationCache:
    """Append-only JSON-lines cache of generated code, keyed by (unit, mode, generator).

    Generating counterparts takes hours; the cache lets an interrupted run resume."""

    def __init__(self, path):
        self.path = path
        self.items = {}
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    # v1 called the same local servers "openai:"; they are the same generators
                    gen = "local:" + r["generator"][len("openai:"):] if r["generator"].startswith("openai:") else r["generator"]
                    self.items[(r["unit_id"], r["mode"], gen)] = r["code"]

    def get(self, unit_id, mode, generator):
        return self.items.get((unit_id, mode, generator))

    def unit_ids(self):
        return {k[0] for k in self.items}

    def find(self, unit_id):
        """(mode, generator) of the first cached counterpart of a unit, or None."""
        for (uid, mode, gen) in self.items:
            if uid == unit_id:
                return mode, gen
        return None

    def put(self, unit_id, mode, generator, code):
        self.items[(unit_id, mode, generator)] = code
        with open(self.path, "a") as f:
            f.write(json.dumps({"unit_id": unit_id, "mode": mode, "generator": generator, "code": code}) + "\n")


# ---------------------------------------------------------------- v2: split by repository, matched windows
def split_repos(weights, fractions=(0.6, 0.2, 0.2), seed=0, first=None):
    """Assign whole repositories to train / val / test, balancing `weights` ({repo: n}).

    Repositories are placed largest first into the split furthest below its share of the total weight, so a
    split-by-repo still leaves every split with a similar number of units. Ties break on a seeded shuffle.
    `first` ({repo: n}, optional) is a rarer kind of unit (Python functions): the repositories that have it are placed
    first, balanced on that count alone, so the rare kind is spread over all three splits; the rest follow on `weights`.
    Returns {repo: split}."""
    names = ["train", "val", "test"]
    rng = np.random.default_rng(seed)
    out = {}
    load = dict.fromkeys(names, 0.0)

    def place(items, count, share_of):
        order = sorted(items)
        rng.shuffle(order)
        order.sort(key=lambda r: -count[r])  # stable: ties keep the shuffled order
        tally = dict.fromkeys(names, 0.0)
        for r in order:
            deficit = {n: fractions[i] - tally[n] / share_of for i, n in enumerate(names)}
            pick = max(names, key=lambda n: deficit[n])
            out[r] = pick
            tally[pick] += count[r]
        return tally

    rare = {r: v for r, v in (first or {}).items() if v > 0 and r in weights}
    if rare:
        place(rare, rare, float(sum(rare.values())))
    # the others are placed to even out the total weight, counting what the first pass already put in each split
    for r, sp in out.items():
        load[sp] += weights[r]
    total = float(sum(weights.values())) or 1.0
    rest = [r for r in weights if r not in out]
    order = sorted(rest)
    rng.shuffle(order)
    order.sort(key=lambda r: -weights[r])
    for r in order:
        deficit = {n: fractions[i] - load[n] / total for i, n in enumerate(names)}
        pick = max(names, key=lambda n: deficit[n])
        out[r] = pick
        load[pick] += weights[r]
    return out


def match_window(ai_text, human_text):
    """Cut an AI counterpart to at most as many lines as the human unit it came from.

    The human non-function units are fixed-size windows cut out of the middle of a file; the AI replies are
    whole, closed pieces of code. Cutting the reply to the same number of lines removes length and a
    closed ending as clues to the label. Whole Python functions are not cut."""
    n = len(human_text.splitlines())
    lines = ai_text.splitlines()
    return "\n".join(lines[:n]) if len(lines) > n else ai_text


def structure_features(text):
    """Features that describe shape only, never style or content: used by the leak check."""
    lines = text.splitlines() or [""]
    last = lines[-1].strip()
    first = lines[0].strip()
    opens = sum(text.count(c) for c in "({[")
    closes = sum(text.count(c) for c in ")}]")
    return {"n_chars": len(text), "n_lines": len(lines), "brace_gap": opens - closes,
            "brace_balanced": float(opens == closes),
            "last_closes": float(last[:1] in ("}", ")", "]") or last.endswith(("}", "};", ");"))),
            "last_semicolon": float(last.endswith(";")), "last_colon": float(last.endswith(":")),
            "last_blank_or_short": float(len(last) <= 2), "first_is_def": float(first.startswith(("def ", "function", "async", "export", "class", "public", "private"))),
            "first_indented": float(lines[0][:1] in (" ", "\t")), "max_line": max(len(l) for l in lines)}


def leak_check(rows, limit=0.55, seed=0):
    """Can shape alone tell the labels apart? Fits a classifier on the shape features of the train rows and
    returns its AUROC on the test rows (must be <= limit before any detector is trained).

    rows: dicts with text, label and split."""
    import pandas as pd
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    df = pd.DataFrame(rows)
    X = pd.DataFrame([structure_features(normalize_text(t)) for t in df.text])  # what a detector sees
    tr, te = (df.split == "train").to_numpy(), (df.split == "test").to_numpy()
    clf = GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=seed).fit(X[tr], df.label[tr])
    auc = float(roc_auc_score(df.label[te], clf.predict_proba(X[te])[:, 1]))
    return {"test_auroc": auc, "limit": limit, "ok": bool(auc <= limit), "n_test": int(te.sum())}


def shape_scores(rows, seed=0, n_splits=5):
    """Cross-fitted P(AI | shape only) for every row: a gradient-boosting model on `structure_features` of the
    normalised text, fitted with whole repositories held out, so a row is never scored by a model that saw its repository."""
    import pandas as pd
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.model_selection import GroupKFold
    df = pd.DataFrame(rows)
    X = pd.DataFrame([structure_features(normalize_text(t)) for t in df.text])
    s = np.zeros(len(df))
    for tr, te in GroupKFold(min(n_splits, df.source.nunique())).split(X, df.label, df.source):
        clf = GradientBoostingClassifier(n_estimators=100, max_depth=3, random_state=seed).fit(X.iloc[tr], df.label.iloc[tr])
        s[te] = clf.predict_proba(X.iloc[te])[:, 1]
    return s


def shape_match(rows, caliper=0.3, seed=0):
    """Keep the (human, AI) pairs whose shape scores are within `caliper` of each other.

    A shape-only model separates the labels by small differences that add up: AI replies are a little longer, end
    differently, start differently. Pairs where that model sees no difference are kept; the others are dropped from
    every split alike. Uses shape features and labels only, never a detector score. Returns (kept rows, info)."""
    import pandas as pd
    s = shape_scores(rows, seed)
    df = pd.DataFrame(rows).assign(_s=s)
    h = df[df.label == 0].set_index("group")._s
    a = df[df.label == 1].set_index("group")._s
    gap = (a - h.reindex(a.index)).abs()
    keep = set(gap[gap <= caliper].index)
    kept = [r for r, g in zip(rows, df.group) if g in keep]
    return kept, {"pairs_before": int(len(a)), "pairs_after": len(keep), "caliper": caliper}
