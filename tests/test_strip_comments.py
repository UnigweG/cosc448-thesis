"""Comment/docstring stripping used for the strict-code dataset (scripts/27_strip_and_rescore.py)."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("strip27", ROOT / "scripts" / "27_strip_and_rescore.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_strips_comments_and_docstrings_but_keeps_code_and_strings():
    src = '"""module doc"""\nimport os  # tail\nx = "# not a comment"\ndef f(a):\n    """doc\n    more"""\n    # whole line\n    return a  # tail\n'
    out, ok = mod.strip_python(src)
    assert ok
    assert out == 'import os\nx = "# not a comment"\ndef f(a):\n    return a\n'


def test_unparseable_file_still_loses_hash_comments():
    out, ok = mod.strip_python("x = = 1\n# c\ny = 2\n")
    assert ok and out == "x = = 1\ny = 2\n"
