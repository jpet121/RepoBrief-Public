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
        raise ValueError(f"Choose an existing project folder for --repo. Check the path {root}.")
    if (root / ".git").exists():
        # Respect untracked and ignored files. Never execute project scripts.
        if not shutil.which("git"):
            raise ValueError("Git is required for this checkout. Install Git or put it on PATH and retry.")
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
            # Windows can refuse to resolve a junction before we can report it.
            junction = os.name == "nt" and path.lstat().st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
            if junction or path.is_symlink() or path.resolve() != path or (path / ".git").exists():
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
        raise ValueError(f"Invalid destination for {name}. Use --moves to assign a portable path without colons or backslashes.")
    parts = target.split("/")
    if any(not p or p in (".", "..") or p.endswith((" ", ".")) or
           excluded_part(p) for p in parts):
        raise ValueError(f"Unsafe destination for {name}. Use a relative path without empty, private or parent directories.")
    return parts


def reserve_path(paths, target, parts):
    for i in range(1, len(parts) + 1):
        prefix = "/".join(parts[:i])
        key = prefix.casefold()
        directory = i < len(parts)
        if key in paths and (not directory or paths[key] != (prefix, True)):
            raise ValueError(f"Conflicting destination {target}. Use --moves to choose names distinct even when case is ignored.")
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
    if not files:
        raise ValueError(f"No eligible files in {root}. Check --repo, tracked files and exclusions.")
    unknown = overrides.keys() - files.keys()
    if unknown:
        names = ", ".join(sorted(unknown)[:5])
        raise ValueError(f"Unknown or excluded source in --moves ({names}). Use the exact relative source path.")
    modules, changes = simplify(root, files, overrides)
    for name, target in files.items():
        reserve_path(paths, target, destination_parts(name, target))
    return {"modules": modules, "rewritten": changes, "files": files, "excluded": excluded,
            "modes": {name: (root / name).stat().st_mode & 0o777 for name in files},
            "sha256": {name: digest(root / name) for name in files}}


def stage_file(root, output, report, name, target, readme):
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


def stage(root, output, report, readme=None):
    root = root.resolve()
    if output.resolve().is_relative_to(root):
        raise ValueError("Stage outside the source folder.")
    output.mkdir()
    try:
        for name, target in report["files"].items():
            stage_file(root, output, report, name, target, readme)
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
