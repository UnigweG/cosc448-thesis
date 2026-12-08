"""Real AI-written code from the AIDev dataset (Li et al., 2025; Hugging Face hao-li/AIDev, CC-BY-4.0).

AIDev lists pull requests opened by coding agents on public GitHub repositories, with the
patch of every file in every commit. A commit is taken as AI-written only when the agent's
own bot account authored it (Copilot, Devin, Cursor, Jules). Codex and Claude Code commits
carry a person's name, so who wrote them is uncertain and they are left out.

Only the lines the commit *added* are used: runs of consecutive added lines in the unified
diff become window units, like the window units made from student repositories. Test files,
generated and vendored paths are skipped, as everywhere else in the pipeline.

These units are positives for a "real in-the-wild AI code" check; they have no matching human
negatives, so detectors are scored on them with the threshold fixed on the benchmark.
"""
import hashlib

import numpy as np

from .units import EXT_LANG, SKIP_PATH, TEST_PATH, Unit, _sloc

# agent -> author name of its bot account in the commit
AGENT_AUTHORS = {"Copilot": "Copilot", "Devin": "devin-ai-integration[bot]",
                 "Cursor": "cursoragent", "Google_Jules": "google-labs-jules[bot]"}
LANGUAGES = {"python", "javascript", "typescript"}
PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense", "0BSD"}


def added_runs(patch):
    """Runs of consecutive added lines in a unified diff patch (each run is a list of lines)."""
    runs, cur = [], []
    for line in (patch if isinstance(patch, str) else "").splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            cur.append(line[1:])
        else:
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


def language_of(path):
    ext = "." + path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    return EXT_LANG.get(ext)


def patch_units(path, patch, min_sloc=8, window=40):
    """Window units from the added lines of one file's patch; [] for files that are skipped."""
    if not isinstance(path, str):          # rows with no file name (null in the parquet)
        return []
    lang = language_of(path)
    if lang not in LANGUAGES or SKIP_PATH.search(path) or TEST_PATH.search(path):
        return []
    out = []
    for run in added_runs(patch):
        for i in range(0, len(run), window):
            chunk = run[i:i + window]
            if _sloc(chunk) < min_sloc:
                continue
            text = "\n".join(chunk)
            uid = hashlib.sha1(f"{path}:{text}".encode()).hexdigest()[:16]
            out.append(Unit(uid, path, lang, "window", 0, 0, _sloc(chunk), False, text))
    return out


def sample_per_group(units_by_group, per_group, total, seed=0):
    """Cap each group (e.g. a commit or repository) and cut to `total` round-robin over groups."""
    rng = np.random.default_rng(seed)
    keys = sorted(units_by_group)
    rng.shuffle(keys)
    chosen = {k: list(units_by_group[k])[:per_group] for k in keys}
    out, depth = [], 0
    while len(out) < total and any(depth < len(v) for v in chosen.values()):
        for k in keys:
            if depth < len(chosen[k]) and len(out) < total:
                out.append((k, chosen[k][depth]))
        depth += 1
    return out
