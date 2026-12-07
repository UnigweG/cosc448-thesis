"""Round 4, task 1 (3 Dec notes): how many libraries do the capstone repositories declare and import?

The note: "should we count the number of libraries they imported; look at requirements.txt; LLMs recommend an
unnecessary amount of libraries". For every cloned repository, at its snapshot commit (results/results.csv for 2023-2025,
the checked-out HEAD for 2022 and 2026) this script reads the dependency manifests and the source files straight from git
(no checkout needed) and records:

  declared     libraries named in a manifest: requirements*.txt, pyproject.toml, Pipfile (Python); package.json
               (JavaScript/TypeScript, split into dependencies and devDependencies); composer.json, *.csproj, pom.xml,
               build.gradle, go.mod, pubspec.yaml (other ecosystems, counted only)
  imported     distinct third-party top-level packages actually imported in .py files (ast) and in
               .js/.jsx/.ts/.tsx/.mjs/.cjs files (import / require regex); standard library, relative imports and names
               that are local to the repository are excluded
  unused       three tiers: (1) declared runtime libraries that no file imports,
               (2) tier 1 without libraries that are almost always transitive (TRANSITIVE_COMMON), (3) tier 2 whose name is
               not mentioned in any other repository text either (config, Dockerfile, CSS, INSTALLED_APPS strings...).
               Tier 1: declared runtime libraries that no file imports (Python: requirements/pyproject/Pipfile; JS: dependencies).
               This is an UPPER BOUND on "unnecessary": command-line tools (uvicorn, alembic ...), build plugins and
               packages whose import name differs from the distribution name can look unused. Known tools are skipped
               (TOOL_ONLY) and common name differences are mapped (ALIASES); the rest are listed in unused_detail.csv.

Output: results/feedback4/ (see its README.md).

    .venv/bin/python scripts/60_dependencies.py
"""
import ast
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, RESULTS  # noqa: E402

OUT = RESULTS / "feedback4"
SKIP_DIRS = {"node_modules", ".venv", "venv", "env", "site-packages", "vendor", "__pycache__", "dist",
             ".next", ".git", "bower_components", "third_party"}
MAX_BLOB = 1_500_000

# distribution name -> import name(s), for the names that do not match after normalising - and . to _
ALIASES = {
    "pillow": ["pil"], "scikit_learn": ["sklearn"], "opencv_python": ["cv2"], "opencv_python_headless": ["cv2"],
    "pyyaml": ["yaml"], "python_dotenv": ["dotenv"], "beautifulsoup4": ["bs4"], "python_dateutil": ["dateutil"],
    "pyjwt": ["jwt"], "psycopg2_binary": ["psycopg2"], "psycopg": ["psycopg"], "python_multipart": ["multipart"],
    "python_jose": ["jose"], "pymongo": ["pymongo", "bson"], "pypdf2": ["pypdf2"], "pymupdf": ["fitz"],
    "pytesseract": ["pytesseract"], "protobuf": ["google"], "attrs": ["attr", "attrs"], "msgpack_python": ["msgpack"],
    "python_magic": ["magic"], "pyserial": ["serial"], "pycryptodome": ["crypto"], "pyopenssl": ["openssl"],
    "ruamel_yaml": ["ruamel"], "email_validator": ["email_validator"], "pydantic_settings": ["pydantic_settings"],
    "python_socketio": ["socketio"], "python_engineio": ["engineio"], "flask_cors": ["flask_cors"],
    "djangorestframework": ["rest_framework"], "django_cors_headers": ["corsheaders"], "pygithub": ["github"],
    "google_generativeai": ["google"], "google_cloud_storage": ["google"], "openai": ["openai"], "tiktoken": ["tiktoken"],
    "sentence_transformers": ["sentence_transformers"], "faiss_cpu": ["faiss"], "faiss_gpu": ["faiss"],
    "tensorflow_cpu": ["tensorflow"], "pytorch": ["torch"], "torch": ["torch"], "pytz": ["pytz"],
    "pypi_json": ["pypi_json"], "markdown": ["markdown"], "pymysql": ["pymysql"], "mysqlclient": ["mysqldb"],
    "pywin32": ["win32api", "win32con", "pythoncom"], "typing_extensions": ["typing_extensions"],
    "mysql_connector_python": ["mysql"], "azure_identity": ["azure"], "azure_storage_blob": ["azure"],
    "ibm_watson": ["ibm_watson"], "gitpython": ["git"], "pygments": ["pygments"], "slack_sdk": ["slack_sdk"],
    "stripe": ["stripe"], "uvloop": ["uvloop"], "websockets": ["websockets"], "pydantic": ["pydantic"],
}
# command-line tools, test runners, linters, ASGI/WSGI servers, build tools: normally run, not imported
TOOL_ONLY = {
    "pip", "setuptools", "wheel", "build", "twine", "poetry", "poetry_core", "hatchling", "flit_core", "pdm_backend",
    "uvicorn", "gunicorn", "hypercorn", "daphne", "waitress", "alembic", "black", "flake8", "ruff", "mypy", "pylint",
    "isort", "autopep8", "yapf", "bandit", "pre_commit", "tox", "nox", "coverage", "pytest_cov", "pytest_asyncio",
    "pytest_mock", "pytest_xdist", "pytest_django", "pytest_html", "pytest_timeout", "pytest_env", "pytest_randomly",
    "pytest", "nose", "nose2", "behave", "locust", "httpie", "sphinx", "mkdocs", "ipython", "jupyter", "notebook",
    "jupyterlab", "ipykernel", "pyinstaller", "cython", "celery_flower", "flower", "watchdog", "honcho", "foreman",
    "pipenv", "virtualenv", "pyright", "pytype", "docformatter", "sqlfluff", "types_requests", "importlib_metadata",
}
JS_TOOL_ONLY_PREFIXES = ("@types/", "eslint", "@eslint/", "prettier", "@babel/", "babel-", "webpack", "vite", "@vitejs/",
                         "typescript", "ts-node", "ts-jest", "jest", "@jest/", "@testing-library/", "vitest", "cypress",
                         "playwright", "@playwright/", "nodemon", "concurrently", "cross-env", "rimraf", "husky",
                         "lint-staged", "react-scripts", "postcss", "autoprefixer", "tailwindcss", "sass", "less",
                         "@storybook/", "storybook", "tsx", "rollup", "esbuild", "gulp", "grunt", "nyc", "mocha",
                         "chai", "sinon", "supertest", "dotenv-cli", "npm-run-all", "wait-on", "serve", "http-server",
                         "@commitlint/", "commitlint", "stylelint", "@angular/cli", "@angular-devkit/", "ng-packagr",
                         "karma", "jasmine", "protractor", "puppeteer", "selenium-webdriver", "wdio", "@wdio/",
                         "ts-loader", "css-loader", "style-loader", "file-loader", "babel", "metro", "expo-cli",
                         "@nestjs/cli", "@nestjs/schematics", "nx", "@nx/", "turbo", "lerna", "typedoc", "json-server",
                         "dotenv", "pm2", "forever")
# Libraries that almost always arrive as someone else's dependency; a frozen requirements file lists them although nobody
# chose them. Used for the stricter "direct" tiers of the unused count.
TRANSITIVE_COMMON = {
    "certifi", "idna", "urllib3", "charset_normalizer", "chardet", "h11", "httpcore", "anyio", "sniffio", "six", "packaging",
    "pluggy", "iniconfig", "click", "markupsafe", "typing_extensions", "typing_inspection", "annotated_types", "annotated_doc",
    "pydantic_core", "colorama", "tzdata", "pytz", "wheel", "setuptools", "pycparser", "cffi", "mdurl", "markdown_it_py",
    "pygments", "shellingham", "zipp", "importlib_metadata", "importlib_resources", "filelock", "fsspec", "mpmath", "sympy",
    "networkx", "joblib", "threadpoolctl", "regex", "tokenizers", "safetensors", "huggingface_hub", "hf_xet", "blinker",
    "itsdangerous", "werkzeug", "exceptiongroup", "tomli", "iniconfig", "attrs", "python_dateutil", "greenlet", "wrapt",
    "distro", "jiter", "smmap", "gitdb", "pathspec", "mypy_extensions", "platformdirs", "cachetools", "pyasn1",
    "pyasn1_modules", "rsa", "oauthlib", "requests_oauthlib", "dnspython", "email_validator", "httptools", "watchfiles",
    "websockets", "uvloop", "python_multipart", "starlette", "backports_zstd", "brotli", "frozenlist", "multidict", "yarl",
    "aiosignal", "aiohappyeyeballs", "propcache", "soupsieve", "pyparsing", "kiwisolver", "cycler", "fonttools",
    "contourpy", "llvmlite", "murmurhash", "cymem", "preshed", "blis", "catalogue", "confection", "srsly", "wasabi",
    "thinc", "langcodes", "language_data", "marisa_trie", "cloudpathlib", "smart_open", "typer", "weasel",
    "pydantic_settings", "dotenv", "tslib", "core_js", "zone_js", "regenerator_runtime",
}
MENTION_EXT = (".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".css", ".scss", ".sass", ".less", ".html", ".vue",
               ".json", ".yml", ".yaml", ".toml", ".cfg", ".ini", ".conf", ".dockerfile", ".sh", ".env", ".config")
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "pipfile.lock", "composer.lock"}
MAX_MENTION_BLOB = 400_000

NODE_BUILTINS = {
    "assert", "async_hooks", "buffer", "child_process", "cluster", "console", "constants", "crypto", "dgram", "dns",
    "domain", "events", "fs", "http", "http2", "https", "inspector", "module", "net", "os", "path", "perf_hooks",
    "process", "punycode", "querystring", "readline", "repl", "stream", "string_decoder", "sys", "timers", "tls",
    "trace_events", "tty", "url", "util", "v8", "vm", "wasi", "worker_threads", "zlib",
}
STDLIB = set(sys.stdlib_module_names)


def norm(name):
    return re.sub(r"[-_.]+", "_", name.strip().lower())


def git_files(repo_dir, sha):
    out = subprocess.run(["git", "-C", str(repo_dir), "ls-tree", "-r", "-z", "-l", sha], capture_output=True, check=True).stdout
    files = []
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        parts = meta.split()
        if parts[1] != b"blob":
            continue
        size = 0 if parts[3] == b"-" else int(parts[3])
        files.append((parts[2].decode(), path.decode("utf-8", "replace"), size))
    return files


def read_blobs(repo_dir, shas):
    """sha -> text, through one `git cat-file --batch` process."""
    res = {}
    if not shas:
        return res
    p = subprocess.Popen(["git", "-C", str(repo_dir), "cat-file", "--batch"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE)
    out, _ = p.communicate(("\n".join(shas) + "\n").encode())
    i = 0
    for _ in shas:
        j = out.index(b"\n", i)
        head = out[i:j].split()
        if len(head) < 3 or head[1] != b"blob":
            i = j + 1
            continue
        n = int(head[2])
        res[head[0].decode()] = out[j + 1:j + 1 + n].decode("utf-8", "replace")
        i = j + 1 + n + 1
    return res


def skipped(path):
    return any(part in SKIP_DIRS for part in path.split("/")[:-1])


# ---------------------------------------------------------------- manifests
REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._\-]*)")


def parse_requirements(text):
    names = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "git+", "http", ".", "/")):
            continue
        m = REQ_NAME.match(line)
        if m:
            names.append(m.group(1))
    return names


def parse_pep508(items):
    out = []
    for s in items or []:
        m = REQ_NAME.match(s)
        if m:
            out.append(m.group(1))
    return out


def parse_pyproject(text):
    try:
        d = tomllib.loads(text)
    except Exception:
        return [], []
    main, dev = [], []
    main += parse_pep508(d.get("project", {}).get("dependencies"))
    for grp, items in (d.get("project", {}).get("optional-dependencies") or {}).items():
        dev += parse_pep508(items)
    for grp, items in (d.get("dependency-groups") or {}).items():
        dev += parse_pep508([i for i in items if isinstance(i, str)])
    poetry = d.get("tool", {}).get("poetry", {})
    main += [k for k in (poetry.get("dependencies") or {}) if k.lower() != "python"]
    for grp in (poetry.get("group") or {}).values():
        dev += list((grp.get("dependencies") or {}).keys())
    dev += list((poetry.get("dev-dependencies") or {}).keys())
    return main, dev


def parse_pipfile(text):
    try:
        d = tomllib.loads(text)
    except Exception:
        return [], []
    return list((d.get("packages") or {}).keys()), list((d.get("dev-packages") or {}).keys())


def parse_package_json(text):
    try:
        d = json.loads(text)
    except Exception:
        return [], []
    if not isinstance(d, dict):
        return [], []
    dep = d.get("dependencies") if isinstance(d.get("dependencies"), dict) else {}
    dev = d.get("devDependencies") if isinstance(d.get("devDependencies"), dict) else {}
    return list(dep), list(dev)


def count_other(path, text):
    base = path.rsplit("/", 1)[-1].lower()
    if base == "composer.json":
        try:
            d = json.loads(text)
            return [k for k in (d.get("require") or {}) if k != "php" and not k.startswith("ext-")]
        except Exception:
            return []
    if base.endswith(".csproj"):
        return re.findall(r'<PackageReference\s+Include="([^"]+)"', text)
    if base == "pom.xml":
        return re.findall(r"<artifactId>([^<]+)</artifactId>", text)
    if base in ("build.gradle", "build.gradle.kts"):
        return re.findall(r"""(?:implementation|api|compileOnly|runtimeOnly)\s*\(?\s*['"]([^'"]+)['"]""", text)
    if base == "pubspec.yaml":
        names, block = [], None
        for line in text.splitlines():
            if re.match(r"^(dependencies|dev_dependencies):", line):
                block = line.split(":")[0]
            elif re.match(r"^\S", line):
                block = None
            elif block == "dependencies":
                m = re.match(r"^  ([A-Za-z0-9_]+):", line)
                if m and m.group(1) not in ("flutter", "flutter_localizations"):
                    names.append(m.group(1))
        return names
    if base == "go.mod":
        return re.findall(r"^\s*([\w./\-]+)\s+v[\d.]+", text, flags=re.M)
    return []


# ---------------------------------------------------------------- imports
def py_imports(text):
    try:
        tree = ast.parse(text)
    except Exception:
        return None
    found = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                found.add(a.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            found.add(n.module.split(".")[0])
    return found


JS_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"]([^'"\n]+)['"]""")


def js_pkg(spec):
    if spec.startswith((".", "/", "~", "#", "@/", "node:", "data:", "http")):
        return None
    parts = spec.split("/")
    pkg = "/".join(parts[:2]) if spec.startswith("@") and len(parts) > 1 else parts[0]
    return None if pkg in NODE_BUILTINS or not pkg else pkg


def js_imports(text):
    return {p for p in (js_pkg(s) for s in JS_IMPORT.findall(text)) if p}


# ---------------------------------------------------------------- one repository
def analyse(year, repo, sha):
    d = DATA / str(year) / repo
    files = [f for f in git_files(d, sha) if not skipped(f[1])]
    want = []
    for blob, path, size in files:
        low = path.lower()
        base = low.rsplit("/", 1)[-1]
        is_manifest = (re.match(r"requirements.*\.txt$", base) or base in ("pyproject.toml", "pipfile", "package.json",
                       "composer.json", "pom.xml", "build.gradle", "build.gradle.kts", "go.mod", "pubspec.yaml")
                       or base.endswith(".csproj"))
        is_src = low.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"))
        is_mention = ((low.endswith(MENTION_EXT) or base == "dockerfile") and base not in LOCKFILES
                      and not is_manifest and size <= MAX_MENTION_BLOB)
        if (is_manifest or is_src) and size <= MAX_BLOB or is_mention:
            want.append((blob, path))
    blobs = read_blobs(d, sorted({b for b, _ in want}))

    local = set()
    for _, path, _ in files:
        parts = path.split("/")
        local.update(norm(p) for p in parts[:-1])
        if path.endswith(".py"):
            local.add(norm(parts[-1][:-3]))

    py_main, py_dev, js_run, js_dev, other = set(), set(), set(), set(), set()
    py_imp, js_imp = set(), set()
    n_py = n_js = n_py_fail = 0
    mention = []
    manifests = {"requirements": 0, "pyproject": 0, "pipfile": 0, "package_json": 0}
    for blob, path in want:
        text = blobs.get(blob)
        if text is None:
            continue
        low = path.lower()
        base = low.rsplit("/", 1)[-1]
        if re.match(r"requirements.*\.txt$", base):
            manifests["requirements"] += 1
            names = parse_requirements(text)
            (py_dev if re.search(r"dev|test|lint|docs|ci", base) else py_main).update(norm(n) for n in names)
        elif base == "pyproject.toml":
            manifests["pyproject"] += 1
            m, dv = parse_pyproject(text)
            py_main.update(norm(n) for n in m)
            py_dev.update(norm(n) for n in dv)
        elif base == "pipfile":
            manifests["pipfile"] += 1
            m, dv = parse_pipfile(text)
            py_main.update(norm(n) for n in m)
            py_dev.update(norm(n) for n in dv)
        elif base == "package.json":
            manifests["package_json"] += 1
            r, dv = parse_package_json(text)
            js_run.update(r)
            js_dev.update(dv)
        elif base in ("composer.json", "pom.xml", "build.gradle", "build.gradle.kts", "go.mod", "pubspec.yaml") or base.endswith(".csproj"):
            other.update(f"{base}:{n}" for n in count_other(path, text))
        elif low.endswith(".py"):
            n_py += 1
            mention.append(text)
            imp = py_imports(text)
            if imp is None:
                n_py_fail += 1
            else:
                py_imp |= imp
        elif low.endswith((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")):
            n_js += 1
            mention.append(text)
            js_imp |= js_imports(text)
        else:
            mention.append(text)
    mention_text = "\n".join(mention).lower()

    py_imp_3p = {norm(i) for i in py_imp if i not in STDLIB and norm(i) not in local and not i.startswith("_")}
    py_main -= {"python"}
    py_dev -= py_main
    all_py_decl = py_main | py_dev
    unused_py = []
    for name in sorted(py_main):
        if name in TOOL_ONLY or name.startswith(("types_", "pytest_")):
            continue
        cands = {name, *ALIASES.get(name, [])}
        for pre in ("python_", "py"):
            if name.startswith(pre):
                cands.add(name[len(pre):])
        if name.startswith(("google_", "azure_")):
            cands.add(name.split("_")[0])
        if not cands & py_imp_3p and not any(c in py_imp_3p for c in cands) and not any(
                i.startswith(name + "_") or name.startswith(i + "_") for i in py_imp_3p):
            unused_py.append(name)
    checked_py = [n for n in py_main if n not in TOOL_ONLY and not n.startswith(("types_", "pytest_"))]

    def mentioned(name, extra=()):
        forms = {name, name.replace("_", "-"), *extra}
        return any(f in mention_text for f in forms if len(f) >= 3)

    direct_py = [n for n in checked_py if n not in TRANSITIVE_COMMON]
    unused_py_direct = [n for n in unused_py if n not in TRANSITIVE_COMMON]
    unused_py_unref = [n for n in unused_py_direct if not mentioned(n, ALIASES.get(n, []))]

    js_run -= set(js_dev)
    unused_js = []
    for name in sorted(js_run):
        if name.startswith(JS_TOOL_ONLY_PREFIXES) or name == "react-dom" and "react" in js_imp:
            continue
        if name not in js_imp and not any(i.startswith(name + "/") for i in js_imp):
            unused_js.append(name)
    checked_js = [n for n in js_run if not n.startswith(JS_TOOL_ONLY_PREFIXES)]
    direct_js = [n for n in checked_js if n.replace("-", "_").replace("/", "_").lstrip("@") not in TRANSITIVE_COMMON]
    unused_js_direct = [n for n in unused_js if n in direct_js]
    unused_js_unref = [n for n in unused_js_direct if not mentioned(n.lower())]

    row = dict(cohort_year=year, repo=repo, snapshot=sha[:10], py_files=n_py, js_files=n_js, py_parse_failures=n_py_fail,
               **{f"manifests_{k}": v for k, v in manifests.items()},
               py_declared=len(all_py_decl), py_declared_main=len(py_main), py_declared_dev=len(py_dev),
               py_imported_3p=len(py_imp_3p),
               py_checked=len(checked_py), py_unused=len(unused_py),
               js_declared=len(js_run | set(js_dev)), js_declared_runtime=len(js_run), js_declared_dev=len(js_dev),
               js_imported_3p=len(js_imp), js_checked=len(checked_js), js_unused=len(unused_js),
               py_checked_direct=len(direct_py), py_unused_direct=len(unused_py_direct), py_unused_unref=len(unused_py_unref),
               js_checked_direct=len(direct_js), js_unused_direct=len(unused_js_direct), js_unused_unref=len(unused_js_unref),
               other_declared=len(other))
    row["declared_total"] = row["py_declared"] + row["js_declared"] + row["other_declared"]
    row["imported_total"] = row["py_imported_3p"] + row["js_imported_3p"]
    row["checked_total"] = row["py_checked"] + row["js_checked"]
    row["unused_total"] = row["py_unused"] + row["js_unused"]
    row["unused_share"] = row["unused_total"] / row["checked_total"] if row["checked_total"] else np.nan
    row["checked_direct"] = row["py_checked_direct"] + row["js_checked_direct"]
    row["unused_direct"] = row["py_unused_direct"] + row["js_unused_direct"]
    row["unused_unref"] = row["py_unused_unref"] + row["js_unused_unref"]
    row["unused_direct_share"] = row["unused_direct"] / row["checked_direct"] if row["checked_direct"] else np.nan
    row["unused_unref_share"] = row["unused_unref"] / row["checked_direct"] if row["checked_direct"] else np.nan
    detail = [dict(cohort_year=year, repo=repo, ecosystem="python", library=n, transitive_common=n in TRANSITIVE_COMMON,
                   mentioned_elsewhere=mentioned(n, ALIASES.get(n, []))) for n in unused_py] + \
             [dict(cohort_year=year, repo=repo, ecosystem="javascript", library=n, transitive_common=n not in direct_js,
                   mentioned_elsewhere=mentioned(n.lower())) for n in unused_js]
    return row, detail


def repo_list():
    res = pd.read_csv(RESULTS / "results.csv")
    rows = [(int(r.cohort_year), r.repo, r.commit_sha) for r in res.itertuples()]
    have = {(y, r) for y, r, _ in rows}
    for y in (2022, 2026):
        for p in sorted((DATA / str(y)).iterdir()):
            if (y, p.name) not in have:
                sha = subprocess.run(["git", "-C", str(p), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
                rows.append((y, p.name, sha))
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, details = [], []
    for y, repo, sha in repo_list():
        if not (DATA / str(y) / repo).is_dir():
            print("missing clone:", y, repo)
            continue
        r, dt = analyse(y, repo, sha)
        rows.append(r)
        details += dt
        print(y, repo[:45].ljust(45), "decl", r["declared_total"], "imp", r["imported_total"], "unused", r["unused_total"],
              "/", r["checked_total"], flush=True)
    pd.DataFrame(rows).to_csv(OUT / "repo_dependencies.csv", index=False)
    pd.DataFrame(details).to_csv(OUT / "unused_detail.csv", index=False)
    print("repositories:", len(rows))


if __name__ == "__main__":
    main()
