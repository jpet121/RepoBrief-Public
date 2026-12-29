"""Plan a public source tree and build it outside the working project."""
import ast
import hashlib
from src.publication import rewrite, simplify
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess

SKIP = set(""".git .hg .svn .venv venv __pycache__ node_modules .pytest_cache
.mypy_cache .ruff_cache .tox .idea .vscode .ds_store keywords.json layout.json
project.json""".split())
SKIP.update({"test reports", ".cache", "builds", "dist", "coverage", "pyicache"})
PRIVATE = re.compile(r"^(?:\.env(?:\..*)?|\.npmrc|\.pypirc|id_rsa|id_ed25519|credentials\.json|.*\.(?:pem|key|pfx|p12|pyc|log))$", re.I)


def destination(name):
    """Only relocate recognizable supporting files at the root."""
    if "/" in name:
        return name
    lower = name.lower()
    if re.fullmatch(r"(?:guide|overview|architecture|installation|reference|tutorial|testing|quickstart|review|assistant|usage|manual|faq|troubleshooting)\.(?:md|rst|txt)", lower):
        return "docs/" + name
    if re.fullmatch(r"(?:test_.+|.+_test|tests?|.+\.(?:test|spec))\.(?:py|js|ts|tsx|jsx|mjs|rb)", lower):
        return "tests/" + name
    if re.fullmatch(r"(?:build|package|release|lint|verify)\.(?:sh|cmd|bat|ps1)", lower):
        return "scripts/" + name
    if re.fullmatch(r"(?:sample|example)(?:[-_].+)?\.(?:csv|tsv|json|xml|txt)", lower):
        return "examples/" + name
    if lower in {"brief.json", "about.json"}:
        return "examples/" + name
    return name


def sources(root):
    if not root.is_dir():
        raise ValueError("Choose a project directory.")
    if (root / ".git").exists():
        # Respect untracked and ignored files. Never execute project scripts.
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached"],
            capture_output=True, check=False)
        if result.returncode:
            raise ValueError("Cannot list tracked files. Check the Git checkout.")
        return [os.fsdecode(x) for x in result.stdout.split(b"\0") if x]
    return folder_sources(root)


def folder_sources(root):
    def fail(error):
        raise error

    files = []
    for folder, dirs, names in os.walk(root, onerror=fail):
        dirs[:] = [d for d in dirs if d.casefold() not in SKIP]
        for d in dirs:
            path = Path(folder, d)
            if path.is_symlink() or path.resolve() != path or (path / ".git").exists():
                raise ValueError(f"Review linked or nested project {d}.")
        files.extend((Path(folder, n).relative_to(root).as_posix()) for n in names)
    return files


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def excluded_part(p):
    return p.casefold() in SKIP or PRIVATE.fullmatch(p)


def destination_parts(name, target):
    if not isinstance(target, str) or not target or re.search(r'[\\:\x00-\x1f]', target):
        raise ValueError(f"Invalid destination for {name}.")
    parts = target.split("/")
    if any(not p or p in (".", "..") or p.endswith((" ", ".")) or
           excluded_part(p) for p in parts):
        raise ValueError(f"Unsafe destination for {name}.")
    return parts


def reserve_path(paths, target, parts):
    for i in range(1, len(parts) + 1):
        prefix = "/".join(parts[:i])
        key = prefix.casefold()
        directory = i < len(parts)
        if key in paths and (not directory or paths[key] != (prefix, True)):
            raise ValueError(f"Conflicting destination {target}.")
        paths[key] = (prefix, directory)


def plan(root, overrides=None):
    root = root.resolve()
    overrides = {} if overrides is None else overrides
    if not isinstance(overrides, dict):
        raise ValueError("Use a JSON object for layout overrides.")
    files, excluded, paths = {}, [], {}
    for name in sorted(sources(root)):
        parts = PurePosixPath(name).parts
        if any(excluded_part(p) for p in parts):
            excluded.append(name)
            continue
        src = root / name
        if src.resolve() != src or not src.is_file() or src.is_symlink():
            raise ValueError(f"Review missing or linked file {name}.")
        target = overrides.get(name, destination(name))
        if name.casefold() == "readme.md" and name not in overrides:
            target = "README.md"
        files[name] = target
    if not files or overrides.keys() - files.keys():
        raise ValueError("Check the source files and layout override names.")
    modules, changes = simplify(root, files, overrides)
    for name, target in files.items():
        reserve_path(paths, target, destination_parts(name, target))
    return {"modules": modules, "rewritten": changes, "files": files, "excluded": excluded,
            "modes": {name: (root / name).stat().st_mode & 0o777 for name in files},
            "sha256": {name: digest(root / name) for name in files}}


def stage(root, output, report, readme=None):
    root = root.resolve()
    if output.resolve().is_relative_to(root):
        raise ValueError("Stage outside the source folder.")
    output.mkdir()
    try:
        for name, target in report["files"].items():
            src, dest = root / name, output / target
            dest.parent.mkdir(parents=True, exist_ok=True)
            if src.resolve() != src or not stat.S_ISREG(src.lstat().st_mode):
                raise ValueError(f"Source changed during staging: {name}")
            with src.open("rb") as reader, dest.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
            if digest(dest) != report["sha256"][name]:
                raise ValueError(f"Source changed during staging: {name}")
            if src.stat().st_mode & 0o777 != report["modes"][name]:
                raise ValueError(f"Permissions changed. Review {name} again.")
            if name in report["rewritten"]:
                data = dest.read_bytes()
                data = rewrite(data, ast.parse(data.decode("utf-8")), report["modules"])
                if hashlib.sha256(data).hexdigest() != report["rewritten"][name]:
                    raise ValueError(f"Unexpected import changes in {name}.")
                dest.write_bytes(data)
            if target != "README.md" or readme is None:
                dest.chmod(report["modes"][name])
        if readme is not None:
            for target, expected in report["generated"].items():
                data = readme if target == "README.md" else b""
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError(f"Check generated {target}.")
                dest = output / target
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
    except BaseException:
        shutil.rmtree(output)
        raise
