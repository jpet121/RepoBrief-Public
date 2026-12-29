"""Prepare a reviewable publication plan without importing target code."""
import ast
import hashlib
import re
from urllib.parse import quote, unquote


def python_sources(root, files):
    """Only consider flat, unpackaged applications with an identifiable launcher."""
    if set(files) & {"pyproject.toml", "setup.py", "setup.cfg", "__init__.py", "src.py"}:
        return {}
    if any(name.casefold().startswith("src/") or name.casefold() == "src" for name in files):
        return {}
    parsed = {}
    for name in files:
        if not name.endswith(".py"):
            continue
        with (root / name).open("rb") as stream:
            raw = stream.read(1_000_001)
        if len(raw) > 1_000_000:
            return {}
        try:
            text = raw.decode("utf-8")
            tree = ast.parse(text)
        except (UnicodeError, SyntaxError, ValueError, RecursionError):
            return {}
        parsed[name] = (raw, tree)
    return parsed


def imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, alias
        elif isinstance(node, ast.ImportFrom) and not node.level:
            yield node.module, node


def helpers(parsed, files, overrides):
    roots = {n for n in parsed if "/" not in n and files[n] == n}
    launchers = {n for n in roots if n in {"main.py", "app.py", "cli.py", "run.py"}
                 or b"__main__" in parsed[n][0] or parsed[n][0].startswith(b"#!")}
    if not launchers:
        return set()
    imported = {module for _, tree in parsed.values() for module, _ in imports(tree)}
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
            match = re.match(rb"from\s+" + re.escape(module.encode()) + rb"\b", raw[start:])
            if not match:
                raise ValueError(f"Check the import of {module} or keep it at the root with --moves.")
            start += match.end() - len(module.encode())
            edits.append((start, start, b"src."))
        else:
            end = start + len(module.encode())
            if raw[start:end] != module.encode():
                raise ValueError(f"Check the import of {module}.")
            alias = "" if node.asname else " as " + module
            edits.append((start, end, ("src." + module + alias).encode()))
    for start, end, value in sorted(edits, reverse=True):
        raw = raw[:start] + value + raw[end:]
    if edits:
        ast.parse(raw.decode("utf-8"))
    return raw


def simplify(root, files, overrides):
    parsed = python_sources(root, files)
    moved = helpers(parsed, files, overrides)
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


def readme_links(text, files, facts, root):
    """Point ordinary relative Markdown links at staged destinations."""
    def replace(match):
        path, mark, fragment = match[1].partition("#")
        name = unquote(path.removeprefix("./"))
        if name.startswith("../") and facts.resolve().is_relative_to(root.resolve()):
            source = (facts.resolve().parent / name).resolve()
            if source.is_relative_to(root.resolve()):
                name = source.relative_to(root.resolve()).as_posix()
        if name not in files or files[name] == unquote(path.removeprefix("./")):
            return match[0]
        return "](" + quote(files[name]) + mark + fragment + ")"

    return re.sub(r"\]\(([^()\s]+)\)", replace, text)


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
