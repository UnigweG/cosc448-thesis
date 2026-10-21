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
    if provider == "openai":
        import openai
        model, base_url = split_model_url(model)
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
                    self.items[(r["unit_id"], r["mode"], r["generator"])] = r["code"]

    def get(self, unit_id, mode, generator):
        return self.items.get((unit_id, mode, generator))

    def put(self, unit_id, mode, generator, code):
        self.items[(unit_id, mode, generator)] = code
        with open(self.path, "a") as f:
            f.write(json.dumps({"unit_id": unit_id, "mode": mode, "generator": generator, "code": code}) + "\n")
