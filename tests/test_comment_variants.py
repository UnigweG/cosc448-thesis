"""Tests for scripts/comment_variants.py.   Run:  python3 -m pytest -q tests/test_comment_variants.py"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from comment_variants import make_variant, sloc  # noqa: E402

SRC = '''#!/usr/bin/env python3
# Copyright 2024 Student
# This module does the thing.
"""Module docstring
over two lines."""
import os  # needed for paths

# short note
X = 1

# Big explanation of the function below.
# It goes on for a while,
# and then some more.
def f(a):
    """Docstring of f."""
    # one-line comment inside
    return a + 1  # trailing


class C:
    """Only a docstring."""


def g():
    s = "# not a comment"
    """a bare string used as a block comment"""
    return s
'''


def code_lines(text):
    """Lines that contain code (not blank, not a full-line comment)."""
    return [l.split("  #")[0].rstrip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]


def test_all_is_identity():
    out, info = make_variant(SRC, "all_comments")
    assert out == SRC and info["ok"]


def test_no_comments_removes_everything():
    out, info = make_variant(SRC, "no_comments")
    ast.parse(out)
    assert "#" not in out.replace('"# not a comment"', "")
    assert '"""' not in out
    assert "import os\n" in out and "return a + 1\n" in out
    assert 's = "# not a comment"' in out          # strings with # inside are code, untouched
    assert "class C:\n    pass\n" in out           # empty body gets a pass


def test_inline_only_keeps_small_comments():
    out, info = make_variant(SRC, "inline_only")
    ast.parse(out)
    assert '"""' not in out                        # all docstrings / bare strings gone
    assert "Copyright" not in out and "#!/usr" not in out   # header block gone
    assert "Big explanation" not in out            # 3-line block gone
    assert "# short note" in out                   # 1-line comment kept
    assert "# one-line comment inside" in out
    assert "import os  # needed for paths" in out  # trailing kept
    assert "return a + 1  # trailing" in out
    assert info["header_lines_removed"] == 3 and info["big_block_lines_removed"] == 3


def test_code_never_changes_and_sizes_are_ordered():
    a, _ = make_variant(SRC, "all_comments")
    i, _ = make_variant(SRC, "inline_only")
    n, _ = make_variant(SRC, "no_comments")
    assert sloc(a) >= sloc(i) >= sloc(n)
    # every code line of the stripped file appears, in order, in the original
    orig = [l for l in a.splitlines()]
    pos = 0
    for line in n.splitlines():
        if line.strip() == "pass":
            continue
        while pos < len(orig) and not orig[pos].startswith(line.rstrip()):
            pos += 1
        assert pos < len(orig), line


def test_broken_file_reported():
    out, info = make_variant("def f(:\n    '''x\n", "no_comments")
    assert not info["ok"]
