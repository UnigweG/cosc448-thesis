# The three comment variants

The meeting asked for graphs per year with three versions of every Python file. Code: `scripts/comment_variants.py`.
Tests: `tests/test_comment_variants.py`.

| Variant (name in the CSVs) | Meeting wording | What is removed | What is kept |
|---|---|---|---|
| `all_comments` | "one that leaves in all the comments" | nothing | the file as committed |
| `inline_only` | "takes out just docstrings and the first explanation at the top of the code and big explanations for functions; leave in the inline comments and small comments with code" | every docstring (module, class, function); every other bare string statement (a string on its own line used as a block comment); the **header block** (all comment lines before the first line of code: shebang, licence, "this file does X"); every **big comment block** (3 or more `#` lines in a row, anywhere) | trailing comments on code lines (`x = 1  # why`); short `#` comments of 1-2 lines between code lines |
| `no_comments` | "takes out anything and everything" | every `#` comment (full-line and trailing), every docstring, every bare string statement | code only |

Rules shared by all three:
- **Code is never changed.** Comments are found with Python's own `tokenize`, and docstrings with Python's own `ast`, so a `#` inside a string (`s = "# not a comment"`) is left alone.
- A line that becomes empty because of the removal is dropped. Blank lines that were already in the file stay.
- If removing a docstring would leave a `def` or `class` with nothing inside, a `pass` goes in its place so the file still parses.
- A file that Python cannot tokenize is recorded as a failure and skipped. It is not scored half-stripped.
- "Big" means 3 or more consecutive full-line comments (`BIG_BLOCK = 3`). This is a choice. Change the one constant if the meeting wants a different line.

What changed from last round's stripper (`27_strip_and_rescore.py`): that one only removed docstrings that were the *first statement* of a module, class or function. `no_comments` now also removes bare strings anywhere, which students often use as multi-line comments. So the new `no_comments` numbers will differ slightly from `file_level_nocomments.csv`.

## Example

Original (`all_comments`):

```python
#!/usr/bin/env python3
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
```

`inline_only` (removed: 3 header lines, 5 docstring/bare-string lines, one 3-line block; kept: 2 short comments and 2 trailing comments):

```python
import os  # needed for paths

# short note
X = 1

def f(a):
    # one-line comment inside
    return a + 1  # trailing


class C:
    pass


def g():
    s = "# not a comment"
    return s
```

`no_comments`:

```python
import os

X = 1

def f(a):
    return a + 1


class C:
    pass


def g():
    s = "# not a comment"
    return s
```

## How it was checked

1. `tests/test_comment_variants.py` (5 tests, all pass): `all_comments` is unchanged; `no_comments` has no `#` comment and no docstring left; `inline_only` keeps exactly the small and trailing comments; sizes are ordered (all ≥ inline ≥ none); code lines appear in the original order; a broken file is reported.
2. On the 8 real Python files in last round's zip, both stripped variants parse, and their syntax tree is **identical** to the original's once string statements are set aside. That proves no code token was touched. Lines of code went, for example, from 143 → 128 → 128 (`27_strip_and_rescore.py`) and 387 → 380 → 367 (`28_verify_feedback.py`).

## Extra check on this repo's data (added when the scoring was run)

`scripts/comment_variants.py` was run on **all 2,592 band files** (30-300 SLOC, Python) read from the cloned repos' git blobs. For every file, both `inline_only` and `no_comments` tokenize, parse, and give a syntax tree identical to the original once string statements and the `pass` placeholders are set aside (2,592 / 2,592 each, 0 differences). Two files were left almost empty by the stripping and could not be scored (see README, "Failures").
