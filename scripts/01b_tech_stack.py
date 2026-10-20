"""Record each repository's tech stack: languages, frameworks, databases, tooling.

Languages come from GitHub's language byte counts (results/repo_inventory.csv), so they
cover every repository, including the C# and Dart code that SonarQube cannot analyse.
Frameworks, databases and tooling are read from dependency manifests at the snapshot
commit of each clone (package.json, requirements*.txt, pyproject.toml, Pipfile, *.csproj,
pubspec.yaml, Dockerfile, docker-compose*, .github/workflows). Files are read with
`git show <sha>:<path>`, so nothing is checked out and partial clones work too.

Manifests under node_modules, venv, vendor, dist or build directories are ignored.

Outputs
  results/tech_stack_languages.csv  repo x language: bytes and share of the repository
  results/tech_stack.csv            long format: repo, layer, technology, evidence path
"""
import argparse
import json
import re
import subprocess
from collections import defaultdict

import pandas as pd

from common import RESULTS, read_selection, repo_dir, select

IGNORE_DIRS = re.compile(r"(^|/)(node_modules|\.venv|venv|site-packages|vendor|dist|build|"
                         r"target|__pycache__|\.next|bower_components)/")

# (layer, technology, regex matched against a dependency name, lower-case)
NPM_RULES = [
    ("Frontend", "React", r"^react$"), ("Frontend", "Next.js", r"^next$"),
    ("Frontend", "Vue", r"^vue$"), ("Frontend", "Angular", r"^@angular/core$"),
    ("Frontend", "Svelte", r"^svelte$"), ("Frontend", "React Native", r"^react-native$"),
    ("Frontend", "Expo", r"^expo$"), ("Desktop", "Electron", r"^electron$"),
    ("Styling", "Tailwind CSS", r"^tailwindcss$"), ("Styling", "Material UI", r"^@mui/material$"),
    ("Styling", "Bootstrap", r"^(react-)?bootstrap$"), ("Styling", "Chakra UI", r"^@chakra-ui/react$"),
    ("Backend", "Express", r"^express$"), ("Backend", "NestJS", r"^@nestjs/core$"),
    ("Backend", "Socket.IO", r"^socket\.io$"),
    ("Data", "MongoDB", r"^(mongoose|mongodb)$"), ("Data", "PostgreSQL", r"^(pg|postgres)$"),
    ("Data", "MySQL", r"^mysql2?$"), ("Data", "SQLite", r"^(sqlite3|better-sqlite3)$"),
    ("Data", "Prisma", r"^(prisma|@prisma/client)$"), ("Data", "Firebase", r"^firebase(-admin)?$"),
    ("Data", "Supabase", r"^@supabase/supabase-js$"), ("Data", "Sequelize", r"^sequelize$"),
    ("Data", "Drizzle", r"^drizzle-orm$"),
    ("Testing", "Jest", r"^jest$"), ("Testing", "Vitest", r"^vitest$"),
    ("Testing", "Cypress", r"^cypress$"), ("Testing", "Playwright", r"^@playwright/test$"),
    ("Build", "Vite", r"^vite$"), ("Build", "Webpack", r"^webpack$"),
    ("Language", "TypeScript", r"^typescript$"),
    ("AI / LLM", "OpenAI SDK", r"^openai$"), ("AI / LLM", "Anthropic SDK", r"^@anthropic-ai/sdk$"),
    ("AI / LLM", "LangChain", r"^(langchain|@langchain/.*)$"),
    ("AI / LLM", "Google Gen AI", r"^@google/(generative-ai|genai)$"),
]
PY_RULES = [
    ("Backend", "Django", r"^django$"), ("Backend", "Flask", r"^flask$"),
    ("Backend", "FastAPI", r"^fastapi$"), ("Frontend", "Streamlit", r"^streamlit$"),
    ("Frontend", "Tkinter/CustomTkinter", r"^customtkinter$"), ("Frontend", "PyQt", r"^pyqt[56]$"),
    ("Data", "SQLAlchemy", r"^sqlalchemy$"), ("Data", "PostgreSQL", r"^psycopg2?(-binary)?$|^psycopg$"),
    ("Data", "MySQL", r"^(mysqlclient|pymysql|mysql-connector-python)$"),
    ("Data", "MongoDB", r"^pymongo$"), ("Data", "Firebase", r"^firebase-admin$"),
    ("Data", "Supabase", r"^supabase$"),
    ("Data science", "pandas", r"^pandas$"), ("Data science", "NumPy", r"^numpy$"),
    ("Data science", "scikit-learn", r"^scikit-learn$|^sklearn$"),
    ("ML", "PyTorch", r"^torch$"), ("ML", "TensorFlow", r"^tensorflow"),
    ("ML", "Transformers", r"^transformers$"), ("ML", "spaCy", r"^spacy$"), ("ML", "NLTK", r"^nltk$"),
    ("AI / LLM", "OpenAI SDK", r"^openai$"), ("AI / LLM", "Anthropic SDK", r"^anthropic$"),
    ("AI / LLM", "LangChain", r"^langchain"), ("AI / LLM", "Google Gen AI", r"^google-(generativeai|genai)$"),
    ("AI / LLM", "Ollama", r"^ollama$"),
    ("Testing", "pytest", r"^pytest$"),
]
CSPROJ_RULES = [
    ("Backend", "ASP.NET Core", r"microsoft\.aspnetcore"), ("Frontend", "Blazor", r"blazor"),
    ("Data", "Entity Framework Core", r"microsoft\.entityframeworkcore"),
    ("Testing", "xUnit", r"^xunit"), ("Testing", "NUnit", r"^nunit"),
]


def decode_text(raw):
    """Manifests saved by Windows editors can be UTF-16 (BOM) or have a UTF-8 BOM."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    return raw.decode("utf-8-sig", errors="replace")


def git(path, *args):
    raw = subprocess.run(["git", "-C", str(path), *args], capture_output=True).stdout
    return decode_text(raw)


def match(rules, names, path):
    hits = []
    for name in names:
        n = name.lower().strip()
        for layer, tech, rx in rules:
            if re.search(rx, n):
                hits.append((layer, tech, path))
    return hits


def py_requirement_names(text):
    names = []
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if not line or line.startswith(("-", "git+", "http")):
            continue
        names.append(re.split(r"[\s<>=!~;\[@]", line, maxsplit=1)[0])
    return names


def pyproject_names(text):
    names = re.findall(r'^\s*"([A-Za-z0-9_.\-]+)', text, flags=re.M)  # PEP 621 list entries
    names += re.findall(r"^([A-Za-z0-9_.\-]+)\s*=", text, flags=re.M)  # poetry tables
    return names


def detect(path, sha):
    files = git(path, "ls-tree", "-r", "--name-only", sha).splitlines()
    files = [f for f in files if not IGNORE_DIRS.search("/" + f)]
    show = lambda f: git(path, "show", f"{sha}:{f}")
    hits = []
    for f in files:
        base = f.rsplit("/", 1)[-1].lower()
        if base == "package.json":
            try:
                pkg = json.loads(show(f))
            except json.JSONDecodeError:
                continue
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            hits += match(NPM_RULES, deps, f)
        elif re.fullmatch(r"requirements.*\.txt", base) or base == "pipfile":
            hits += match(PY_RULES, py_requirement_names(show(f)), f)
        elif base == "pyproject.toml":
            hits += match(PY_RULES, pyproject_names(show(f)), f)
        elif base.endswith(".csproj"):
            pkgs = re.findall(r'PackageReference\s+Include="([^"]+)"', show(f))
            hits += match(CSPROJ_RULES, pkgs, f)
            if "Sdk=\"Microsoft.NET.Sdk.Web\"" in show(f):
                hits.append(("Backend", "ASP.NET Core", f))
        elif base == "pubspec.yaml":
            hits.append(("Frontend", "Flutter", f))
        elif base == "dockerfile" or base.startswith("docker-compose") or base == "compose.yaml":
            hits.append(("DevOps", "Docker", f))
        elif f.startswith(".github/workflows/") and base.endswith((".yml", ".yaml")):
            hits.append(("DevOps", "GitHub Actions", f))
    return hits


def languages(inv):
    rows = []
    for r in inv.itertuples():
        lb = json.loads(r.language_bytes) if isinstance(r.language_bytes, str) else {}
        total = sum(lb.values()) or 1
        for lang, b in lb.items():
            rows.append({"cohort_year": r.cohort_year, "org": r.org, "repo": r.repo,
                         "language": lang, "bytes": b, "share": b / total})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", help="repo name or org/repo")
    ap.add_argument("--languages-only", action="store_true",
                    help="write the language table without reading clones")
    args = ap.parse_args()
    inv = pd.read_csv(RESULTS / "repo_inventory.csv")
    languages(inv).to_csv(RESULTS / "tech_stack_languages.csv", index=False, float_format="%.4f")
    if args.languages_only:
        return
    items = read_selection()
    if args.only:
        items = select(items, args.only)
    sha = dict(zip(zip(inv.org, inv.repo), inv.head_sha))
    rows = []
    for org, repo, year in items:
        path = repo_dir(year, repo)
        if not path.exists():
            print(f"skip {org}/{repo}: no clone")
            continue
        seen = defaultdict(list)
        for layer, tech, f in detect(path, sha[(org, repo)]):
            seen[(layer, tech)].append(f)
        for (layer, tech), fs in sorted(seen.items()):
            rows.append({"cohort_year": year, "org": org, "repo": repo, "layer": layer,
                         "technology": tech, "evidence": ";".join(sorted(set(fs))[:3])})
        print(f"{org}/{repo}: {len(seen)} technologies", flush=True)
    pd.DataFrame(rows).to_csv(RESULTS / "tech_stack.csv", index=False)


if __name__ == "__main__":
    main()
