"""Preserve README sections cited by other Markdown files and check staged links."""
from dataclasses import dataclass
import posixpath
import re
from urllib.parse import unquote

from src.publication import markdown_prose


@dataclass
class Section:
    key: str
    level: int
    start: int
    body: int
    end: int


def sections(text):
    # Masked code retains character offsets but can hide line breaks.
    prose = markdown_prose(text)
    found, stack = {}, []
    offset = 0
    for line in text.splitlines(keepends=True):
        start = offset
        offset += len(line)
        match = re.match(r" {0,3}(#{1,6})[ \t]+(.+)", line)
        if not match or not prose.startswith("#", start + match.start(1)):
            continue
        level = len(match[1])
        while stack and stack[-1].level >= level:
            stack.pop().end = start
        title = re.sub(r"[ \t]+#+\s*$", "", match[2]).strip()
        base = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        key = base
        i = 0
        while key in found:
            i += 1
            key = f"{base}-{i}"
        found[key] = Section(key, level, start, offset, len(text))
        stack.append(found[key])
    return found


def anchors(text):
    return set(sections(text)) | set(re.findall(
        r"""<a\s+(?:id|name)=["']([^"']+)["']""", markdown_prose(text), re.I))


def targets_root(source, link):
    if link.startswith("/") or ":" in link:
        return False
    path = posixpath.join(posixpath.dirname(source), link)
    return posixpath.normpath(path).casefold() == "readme.md"


LINK = re.compile(
    r"""(?:\]\(\s*<?|^ {0,3}\[[^\]\n]+\]:[ \t]*<?|<a\s+[^>]*?href\s*=\s*["'])"""
    r"""([^\s<>#()'"]*readme\.md)#([^\s<>()'"]+)""", re.I | re.M)


def incoming(root, files):
    for name, dest in files.items():
        if name.casefold() == "readme.md" or not name.lower().endswith((".md", ".markdown", ".mdx", ".html", ".htm")):
            continue
        path = root / name
        if path.stat().st_size > 1_000_000:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "readme.md#" not in text.lower():
            continue
        prose = markdown_prose(text)
        for match in LINK.finditer(prose):
            link, fragment = map(unquote, match.groups())
            if targets_root(name, link):
                line = text.count("\n", 0, match.start()) + 1
                yield fragment, f"{name}:{line} #{fragment}", targets_root(dest, link)


def original_readme(root, files):
    old = next((n for n in files if n.casefold() == "readme.md"), None)
    return (root / old).read_text(encoding="utf-8", errors="replace") if old else ""


def preserve_sections(root, files, generated, selected=()):
    original = original_readme(root, files)
    if not original:
        return generated
    wanted = {key for key, _, _ in incoming(root, files)}
    if not wanted:
        return generated
    existing = sections(generated)
    original_sections = sections(original)
    explicit = set(selected)
    additions = {}
    covered = 0
    for key, section in original_sections.items():
        if key in explicit:
            covered = max(covered, section.end)
            continue
        if key not in wanted or section.start < covered:
            continue
        covered = section.end
        target = existing.get(key)
        if target:
            block = original[section.body:section.end].strip("\n")
            if not block or block in generated[target.body:target.end]:
                continue
            position = target.end
        else:
            block = original[section.start:section.end].strip("\n")
            position = len(generated)
        additions.setdefault(position, []).append(block)
    for position in sorted(additions, reverse=True):
        prefix = generated[:position].rstrip("\n")
        tail = generated[position:]
        generated = prefix + "\n\n" + "\n\n".join(additions[position]) + ("\n\n" if tail else "\n") + tail
    return generated


def lost_links(root, files, generated):
    original = original_readme(root, files)
    if not original:
        return []
    lost = anchors(original) - anchors(generated)
    return [location for key, location, valid in incoming(root, files) if key in lost or not valid]
