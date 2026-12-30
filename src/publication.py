"""Prepare a reviewable publication plan without importing target code."""
import ast
import hashlib
import re
from urllib.parse import quote, unquote


def protect_relative_imports(tree, name, relative):
    # Relative imports depend on both the importer and the target staying
    # in their original packages. They must not drive absolute rewrites.
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or not node.level:
            continue
        if "/" not in name:
            relative.add(name[:-3])
        if node.level == name.count("/") + 1:
            if node.module:
                relative.add(node.module.split(".")[0])
            else:
                relative.update(alias.name for alias in node.names)


def python_sources(root, files):
    """Protect imported test modules even when helper moves are disabled."""
    flat = not (set(files) & {"pyproject.toml", "setup.py", "setup.cfg", "__init__.py", "src.py"}
                or any(n.casefold().startswith("src/") or n.casefold() == "src" for n in files))
    parsed, imported, relative = {}, set(), set()
    if not flat and not any("/" not in n and n.endswith(".py") and t == "tests/" + n
                            for n, t in files.items()):
        return parsed, imported, relative
    for name in files:
        if not name.endswith(".py"):
            continue
        with (root / name).open("rb") as stream:
            raw = stream.read(1_000_001)
        if len(raw) > 1_000_000:
            flat = False
            parsed.clear()
            continue
        try:
            text = raw.decode("utf-8")
            tree = ast.parse(text)
        except (UnicodeError, SyntaxError, ValueError, RecursionError):
            flat = False
            parsed.clear()
            continue
        imported.update(module for module, _ in imports(tree))
        protect_relative_imports(tree, name, relative)
        if flat:
            parsed[name] = (raw, tree)
    return parsed, imported, relative


def imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, alias
        elif isinstance(node, ast.ImportFrom) and not node.level:
            yield node.module, node


def helpers(parsed, files, overrides, imported):
    roots = {n for n in parsed if "/" not in n and files[n] == n}
    launchers = {n for n in roots if n in {"main.py", "app.py", "cli.py", "run.py"}
                 or b"__main__" in parsed[n][0] or parsed[n][0].startswith(b"#!")}
    if not launchers:
        return set()
    result = set()
    for name in roots - launchers - set(overrides):
        stem = name[:-3]
        raw = parsed[name][0]
        if stem in {"conftest", "manage", "wsgi", "asgi", "settings", "__main__"}:
            continue
        if stem in imported and b"__file__" not in raw and stem.isidentifier():
            result.add(stem)
    return result


def rewrite(raw, tree, moved):
    """AST offsets are UTF-8 bytes. Edit only import names and preserve aliases."""
    offsets = [0]
    offsets.extend(m.end() for m in re.finditer(rb"\r\n?|\n", raw))
    edits = []
    for module, node in imports(tree):
        if module not in moved:
            continue
        start = offsets[node.lineno - 1] + node.col_offset
        if isinstance(node, ast.ImportFrom):
            pattern = re.compile(rb"from\s+" + re.escape(module.encode()) + rb"\b")
            match = pattern.match(raw, start)
            if not match:
                raise ValueError(f"Check the import of {module} or keep it at the root with --moves.")
            start = match.end() - len(module.encode())
            edits.append((start, start, b"src."))
        else:
            end = start + len(module.encode())
            if raw[start:end] != module.encode():
                raise ValueError(f"Check the import of {module}.")
            alias = "" if node.asname else " as " + module
            edits.append((start, end, ("src." + module + alias).encode()))
    if not edits:
        return raw
    parts = []
    cursor = 0
    for start, end, value in sorted(edits):
        parts.extend((raw[cursor:start], value))
        cursor = end
    parts.append(raw[cursor:])
    updated = b"".join(parts)
    ast.parse(updated.decode("utf-8"))
    return updated


def simplify(root, files, overrides):
    parsed, imported, relative = python_sources(root, files)
    # Select helpers first so protected tests cannot be moved a second time.
    moved = helpers(parsed, files, overrides, imported)
    moved.difference_update(relative)
    for module in imported | relative:
        name = module + ".py"
        if name not in overrides and files.get(name) == "tests/" + name:
            files[name] = name
    for module in moved:
        name = module + ".py"
        files[name] = "src/" + name
    changes = {}
    if moved:
        for name, (raw, tree) in parsed.items():
            updated = rewrite(raw, tree, moved)
            if updated != raw:
                changes[name] = hashlib.sha256(updated).hexdigest()
    return sorted(moved), changes


def mask_inline_code(block):
    """Match equal backtick runs, including across soft line breaks."""
    if "`" not in block:
        return block
    # A backslash can escape the first backtick in prose. Inside a code span
    # it is literal, so closing runs always use their full width.
    runs = list(re.finditer(r"`+", block))
    closing = []
    next_end = {}
    for run in reversed(runs):
        width = len(run[0])
        pos = run.start()
        while pos and block[pos - 1] == "\\":
            pos -= 1
        start = run.start() + (run.start() - pos) % 2
        end = next_end.get(run.end() - start)
        if end is not None:
            closing.append((start, end))
        next_end[width] = run.end()

    parts = []
    cursor = 0
    for start, end in reversed(closing):
        if start >= cursor:
            parts.extend((block[cursor:start], " " * (end - start)))
            cursor = end
    parts.append(block[cursor:])
    return "".join(parts)


def block_body(line, containers, in_fence, in_paragraph, header=None):
    """Strip enclosing quote and list prefixes for block detection only."""
    body = line.expandtabs(4)
    matched = 0
    for indent in containers:
        if indent == 0:
            marker = re.match(r" {0,3}> ?", body)
            if not marker:
                break
            body = body[marker.end():]
        elif body.startswith(" " * indent):
            body = body[indent:]
        elif body.strip():
            break
        else:
            body = body.lstrip(" ")
        matched += 1
    if matched == len(containers) and in_fence:
        return body, False

    changed = matched != len(containers)
    # A paragraph can continue without repeating a quote or list prefix.
    if (changed and in_paragraph and body.strip()
            and not re.match(r" {0,3}(?:>|#{1,6}(?:\s|$)|`{3,}|~{3,}|"
                             r"(?:[-+*]|[0-9]{1,9}[.)])(?:\s|$)|[-=*_]{2,}\s*$)", body)):
        return body, False
    del containers[matched:]
    # A short delimiter such as "- | -" would otherwise open a list.
    if (not changed and header is not None and re.match(r" {0,3}- +", body)
            and table_delimiter(header, body)):
        return body, False
    while True:
        quote = re.match(r" {0,3}> ?", body)
        item = re.match(r" {0,3}(?:[-+*]|[0-9]{1,9}[.)])(?: +|$)", body)
        if quote:
            containers.append(0)
            body = body[quote.end():]
        elif item:
            indent = item.end()
            containers.append(indent)
            body = body[indent:]
        else:
            return body, changed
        changed = True


# Block tags can interrupt a paragraph. Inline tags and autolinks cannot.
HTML_BOUNDARY = re.compile(
    r" {0,3}(?:<[!?]|</?(?:address|article|aside|base|basefont|blockquote|body|caption|"
    r"center|col|colgroup|dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|"
    r"footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|link|"
    r"main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|pre|script|search|"
    r"section|style|summary|table|tbody|td|textarea|tfoot|th|thead|title|tr|track|ul)"
    r"(?=\s|/?>|$))", re.I)


# A pipe escaped with a backslash belongs to the cell, even inside code.
CELL_BREAK = re.compile(r"(?<!\\)\|")


def table_columns(line):
    cells = CELL_BREAK.split(line.strip())
    if len(cells) == 1:
        return cells
    # Optional outer pipes are not empty columns.
    start = 0 if cells[0] else 1
    stop = len(cells) if cells[-1] else len(cells) - 1
    return cells[start:stop]


def table_delimiter(header, line):
    if "|" not in line:
        return False
    columns = table_columns(line)
    return (bool(columns) and all(re.fullmatch(r":?-+:?", c.strip()) for c in columns)
            and len(columns) == len(table_columns(header)))


def mask_table_row(line):
    # Spaces stop destination matching without changing source offsets.
    return " ".join(mask_inline_code(cell) for cell in CELL_BREAK.split(line))


def markdown_prose(text):
    """Mask code without changing the offsets used to rewrite links."""
    parts, paragraph = [], []
    fence = None
    comment = False
    containers = []
    header = None
    in_table = False

    def flush():
        nonlocal header, in_table
        header = None
        in_table = False
        if paragraph:
            parts.append(mask_inline_code("".join(paragraph)))
            paragraph.clear()

    for line in text.splitlines(keepends=True):
        body, changed = block_body(line, containers, fence is not None or comment,
                                   bool(paragraph), header)
        if changed:
            flush()
            fence = None
            comment = False
        if fence:
            if fence.fullmatch(body):
                fence = None
            parts.append(" " * len(line))
            continue
        if not paragraph and not comment and body.startswith("    ") and body.strip():
            parts.append(" " * len(line))
            continue
        if comment or re.match(r" {0,3}<!--", body):
            flush()
            comment = "-->" not in body
            parts.append(" " * len(line))
            continue
        opening = re.match(r" {0,3}(`{3,}|~{3,})(.*)", body)
        if opening and not (opening[1][0] == "`" and "`" in opening[2]):
            flush()
            marker = opening[1]
            fence = re.compile(r" {0,3}" + marker[0] + "{%d,}" % len(marker) + r"\s*")
            parts.append(" " * len(line))
            continue
        if (not body.strip() or HTML_BOUNDARY.match(body)
                or re.match(r" {0,3}#{1,6}(?:\s|$)", body)
                or re.fullmatch(r" {0,3}(?:=+|-+|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,}|(?:-[ \t]*){3,})\s*", body)):
            flush()
            parts.append(mask_inline_code(line))
            continue
        if in_table:
            parts.append(mask_table_row(line))
        elif header is not None and table_delimiter(header, body):
            first_row = paragraph.pop()
            flush()
            parts.extend((mask_table_row(first_row), mask_table_row(line)))
            in_table = True
        else:
            header = body
            paragraph.append(line)
    flush()
    return "".join(parts)


def readme_links(text, files, facts, root):
    """Point ordinary relative Markdown links at staged destinations."""
    def replace(destination):
        path, mark, fragment = destination.partition("#")
        name = unquote(path.removeprefix("./"))
        if name.startswith("../") and facts.resolve().is_relative_to(root.resolve()):
            source = (facts.resolve().parent / name).resolve()
            if source.is_relative_to(root.resolve()):
                name = source.relative_to(root.resolve()).as_posix()
        if name not in files or files[name] == unquote(path.removeprefix("./")):
            return destination
        return quote(files[name]) + mark + fragment

    # Pair delimiters first so an unmatched opener cannot hide a later link.
    prose = markdown_prose(text)
    stack, ends = [], {}
    for index, char in enumerate(prose):
        if char.isspace():
            stack.clear()
        elif char == "(":
            stack.append(index)
        elif char == ")" and stack:
            opening = stack.pop()
            if opening and prose[opening - 1] == "]":
                ends[opening] = index

    parts = []
    cursor = 0
    for match in re.finditer(r"\]\(", prose):
        opening = match.end() - 1
        if opening < cursor or opening not in ends:
            continue
        parts.append(text[cursor:match.end()])
        cursor = ends[opening]
        parts.append(replace(text[match.end():cursor]))
    parts.append(text[cursor:])
    return "".join(parts)


def publication(report, readme):
    """Reserve generated paths using the source collision rules."""
    from src.layout import reserve_path

    files = report["files"]
    names = ["README.md"]
    if report["modules"]:
        names.append("src/__init__.py")
    if any(t.startswith("tests/") and t.endswith(".py") and "/" not in s
           for s, t in files.items()) and "tests/__init__.py" not in files.values():
        names.append("tests/__init__.py")
    paths = {}
    for source, target in files.items():
        if target == "README.md" and source.casefold() == "readme.md":
            continue
        reserve_path(paths, target, target.split("/"))
    for name in names:
        reserve_path(paths, name, name.split("/"))
    report["generated"] = {n: hashlib.sha256(readme if n == "README.md" else b"").hexdigest()
                           for n in names}
