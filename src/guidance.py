"""Conservative deduplication for selected README prose only."""
import re

# Only split after complete sentences. Keep inline code, links and emphasis intact.
PART = re.compile(r"`+[^`]*`+|\[[^\]]*\]\([^)]*\)|\*\*[^*]+\*\*|(?<=[.!?]) +(?=[A-Z0-9*`])")
LIST = re.compile(r"^(?:[-+*]|\d+\.) +")
PLATFORM = re.compile(r"^\*\*([^*]+)\*\* +[—–-] +")
SCOPE = re.compile(r"^On ([A-Za-z0-9_]+), ([a-z])")


def sentences(text):
    start = 0
    for match in PART.finditer(text):
        if match[0].isspace():
            yield text[start:match.start()]
            start = match.end()
    yield text[start:]


def prose(lines):
    fence = None
    for i, line in enumerate(lines):
        if fence:
            if re.fullmatch(fence, line.strip()):
                fence = None
            continue
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            fence = marker[1][0] + "{%d,}" % len(marker[1])
            continue
        if not line or line[0] in " \t#<>|" or "|" in line or line.endswith(("  ", "\\")):
            continue
        prefix = LIST.match(line)
        text = line[prefix.end():] if prefix else line
        label = PLATFORM.match(text)
        start = (prefix.end() if prefix else 0) + (label.end() if label else 0)
        yield i, line[:start], label[1] if label else "", list(sentences(line[start:]))


def key(scope, text):
    match = SCOPE.match(text) if not scope else None
    if match:
        scope = match[1]
        text = match[2].upper() + text[match.end():]
    return scope, text


def distinct(block, draft):
    known = set()
    for _, _, scope, parts in prose(draft.splitlines()):
        for part in parts:
            if SCOPE.match(part):
                scope, normalized = key("", part)
                known.add((scope, normalized))
            else:
                known.add((scope, part))
    lines = block.split("\n")
    for i, prefix, scope, parts in prose(lines):
        # Do not detach indented continuations or discard exceptions/prerequisites.
        if i + 1 < len(lines) and lines[i + 1].startswith((" ", "\t")):
            continue
        # A platform prefix also qualifies subsequent sentences in the same item.
        remaining = []
        for part in parts:
            if key(scope, part) not in known:
                remaining.append(part)
        if len(remaining) == len(parts):
            continue
        if remaining and (not remaining[0] or remaining[0].startswith(
                ("It ", "This ", "Then ", "Otherwise ", "They ", "These "))):
            continue
        lines[i] = prefix + " ".join(remaining) if remaining else ""
    return "\n".join(lines).strip("\n")
