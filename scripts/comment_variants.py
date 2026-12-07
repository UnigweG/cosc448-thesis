"""Three comment variants of a Python file, used for the "comments vs no comments" graphs.

    ALL     ("all_comments")   the file exactly as committed. Nothing removed.
    INLINE  ("inline_only")    remove the "explanation" text but keep the small comments that sit with the code:
                                 - every docstring (module, class, function) and every other bare string statement
                                   (a string literal on its own line, often used as a block comment)
                                 - the header block: the comment lines (and blank lines) before the first line of code,
                                   e.g. shebang, licence, "this file does X"
                                 - big comment blocks: BIG_BLOCK (default 3) or more consecutive full-line `#` comments
                                   anywhere in the file (the long explanations above functions)
                               kept: trailing comments on code lines (`x = 1  # why`) and short full-line comments
                               (1 or 2 lines in a row) between code lines.
    NONE    ("no_comments")    remove everything that is not code: every `#` comment (full-line and trailing),
                               every docstring and every bare string statement.

In all variants a line that becomes empty because of the removal is dropped; blank lines that were already blank
in the original are left alone, and no code token is ever changed. When removing a docstring would leave a
`def`/`class` with an empty body, a `pass` is put in its place so the file still parses.

Use:
    from comment_variants import make_variant, VARIANTS
    text_inline, info = make_variant(source_text, "inline_only")
"""
import ast
import io
import tokenize

VARIANTS = ("all_comments", "inline_only", "no_comments")
BIG_BLOCK = 3  # full-line comment runs of this many lines or more count as a "big explanation"


def _comment_tokens(text):
    """{line_no: (col, is_full_line)} for every # comment. Raises tokenize errors to the caller."""
    lines = text.splitlines(keepends=True)
    out = {}
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            row, col = tok.start
            full = lines[row - 1][:col].strip() == ""
            out[row] = (col, full)
    return out


def _string_statements(text, lines):
    """List of (first_line, last_line, indent, is_only_stmt_in_body) for bare string statements that occupy whole
    lines (docstrings included). Returns [] if the file does not parse."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    res = []
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(node, field, None)
            if not isinstance(body, list):
                continue
            for stmt in body:
                if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
                        and isinstance(stmt.value.value, (str, bytes))):
                    continue
                first, last = stmt.lineno, stmt.end_lineno
                before = lines[first - 1][:stmt.col_offset]
                after = lines[last - 1][stmt.end_col_offset:]
                # only remove when nothing but whitespace (or a comment) shares those lines
                if before.strip() or (after.strip() and not after.strip().startswith("#")):
                    continue
                only = len(body) == 1 and not isinstance(node, ast.Module)
                res.append((first, last, before, only))
    return res


def make_variant(text, variant, big_block=BIG_BLOCK):
    """Return (new_text, info). info has counts of what was removed and ok=False if the file would not tokenize
    (then the text is returned unchanged for every variant, and the caller should record/skip it)."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant!r}; use one of {VARIANTS}")
    info = {"variant": variant, "ok": True, "string_stmt_lines_removed": 0, "header_lines_removed": 0,
            "big_block_lines_removed": 0, "full_comment_lines_removed": 0, "trailing_comments_removed": 0,
            "comment_lines_kept": 0, "trailing_comments_kept": 0}
    if variant == "all_comments":
        try:
            com = _comment_tokens(text)
            info["comment_lines_kept"] = sum(1 for c in com.values() if c[1])
            info["trailing_comments_kept"] = sum(1 for c in com.values() if not c[1])
        except (tokenize.TokenError, IndentationError, SyntaxError):
            info["ok"] = False
        return text, info

    lines = text.splitlines(keepends=True)
    try:
        com = _comment_tokens(text)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        info["ok"] = False
        return text, info

    drop = set()          # line numbers to drop completely
    cut_trailing = set()  # line numbers whose trailing comment is cut off
    replace_with_pass = {}  # line number -> indent, for docstrings that were the only statement of a body

    # 1. docstrings and other bare string statements (both INLINE and NONE)
    for first, last, indent, only in _string_statements(text, lines):
        rng = set(range(first, last + 1))
        info["string_stmt_lines_removed"] += len(rng)
        drop |= rng
        if only:
            replace_with_pass[first] = indent

    full_lines = sorted(r for r, (_, full) in com.items() if full)

    if variant == "no_comments":
        for r, (col, full) in com.items():
            if full:
                if r not in drop:
                    drop.add(r)
                    info["full_comment_lines_removed"] += 1
            else:
                cut_trailing.add(r)
                info["trailing_comments_removed"] += 1
    else:  # inline_only
        # 2. header block: comment / blank lines before the first code line
        code_start = None
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if s == "" or (i in com and com[i][1]) or i in drop:  # blank, comment, or module docstring
                continue
            code_start = i
            break
        header = [r for r in full_lines if code_start is None or r < code_start]
        for r in header:
            drop.add(r)
        info["header_lines_removed"] = len(header)
        # 3. big blocks: runs of >= big_block consecutive full-line comments (line numbers adjacent)
        rest = [r for r in full_lines if r not in drop]
        run = []
        for r in rest + [None]:
            if r is not None and run and r == run[-1] + 1:
                run.append(r)
                continue
            if len(run) >= big_block:
                drop.update(run)
                info["big_block_lines_removed"] += len(run)
            run = [r] if r is not None else []
        info["comment_lines_kept"] = sum(1 for r in full_lines if r not in drop)
        info["trailing_comments_kept"] = sum(1 for r, (_, full) in com.items() if not full and r not in drop)

    out = []
    for i, line in enumerate(lines, 1):
        if i in replace_with_pass:
            out.append(replace_with_pass[i] + "pass\n")
            continue
        if i in drop:
            continue
        if i in cut_trailing:
            code = line[:com[i][0]].rstrip()
            if not code.strip():
                continue
            line = code + "\n"
        out.append(line)
    return "".join(out), info


def sloc(text):
    return sum(1 for l in text.splitlines() if l.strip())
