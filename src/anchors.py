"""Detect local Markdown links that replacing the root README would break."""
import posixpath
import re
from urllib.parse import unquote

from src.publication import markdown_prose


def anchors(text):
    result = set()
    prose = markdown_prose(text)
    for title in re.findall(r"^ {0,3}#{1,6}[ \t]+(.+)$", prose, re.M):
        title = re.sub(r"[ \t]+#+\s*$", "", title).strip()
        base = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        key = base
        i = 0
        while key in result:
            i += 1
            key = f"{base}-{i}"
        result.add(key)
    result.update(re.findall(r"""<a\s+(?:id|name)=["']([^"']+)["']""", prose, re.I))
    return result


def targets_root(source, link):
    if link.startswith("/") or ":" in link:
        return False
    path = posixpath.join(posixpath.dirname(source), link)
    return posixpath.normpath(path).casefold() == "readme.md"


def lost_links(root, files, generated):
    old = next((n for n in files if n.casefold() == "readme.md"), None)
    if not old:
        return []
    original = (root / old).read_text(encoding="utf-8", errors="replace")
    lost = anchors(original) - anchors(generated)
    issues = []
    for name, dest in files.items():
        if name == old or not name.lower().endswith((".md", ".markdown")):
            continue
        path = root / name
        if path.stat().st_size > 1_000_000:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "readme.md#" not in text.lower():
            continue
        prose = markdown_prose(text)
        for match in re.finditer(r"\]\(<?([^\s<>#()]*readme\.md)#([^\s<>()]+)", prose, re.I):
            link, fragment = map(unquote, match.groups())
            if not targets_root(name, link):
                continue
            if fragment in lost or not targets_root(dest, link):
                line = text.count("\n", 0, match.start()) + 1
                issues.append(f"{name}:{line} #{fragment}")
    return issues
