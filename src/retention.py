"""Private, deterministic README comparison and opt-in GitHub disclosures."""
from collections import defaultdict, deque
from html import escape
import re

from src.anchors import sections, anchors
from src.guidance import distinct

REPORT = "retention.txt"


def choices(source):
    for key, section in sections(source).items():
        if section.level > 1 and key and source[section.body:section.end].strip():
            yield key, section


def visible(text):
    return "".join(ch if ch.isprintable() else " " for ch in text)


def _selection(source, lines, available, spec):
    match = re.fullmatch(r"(\d+)-(\d+)=(.+)", spec)
    if spec in available:
        section = available[spec]
        title = source[section.start:section.body].strip().lstrip("#").strip()
        return section.start, section.end, title
    if match:
        first, last = map(int, match.group(1, 2))
        title = match[3].strip()
        if not title or not 1 <= first <= last <= len(lines):
            raise ValueError("Choose valid README lines and a nonempty title.")
        start = sum(map(len, lines[:first-1]))
        end = start + sum(map(len, lines[first-1:last]))
        return start, end, title
    raise ValueError("Choose a listed section or use 9-10=Setup. Available sections: " + ", ".join(available))


def advanced(source, draft, selections):
    """Keep a heading subtree or an inclusive, explicitly labelled line range."""
    if not selections:
        return draft
    available = dict(choices(source))
    lines = source.splitlines(keepends=True)
    used = []
    for spec in selections:
        start, end, title = _selection(source, lines, available, spec)
        block = source[start:end].strip("\n")
        if not block or any(a < end and start < b for a, b in used):
            raise ValueError("Choose nonempty, non-overlapping README content.")
        used.append((start, end))
        if "\n" + block + "\n" in "\n" + draft + "\n":
            continue
        if re.search(r"</?details\b", block, re.I):
            raise ValueError("Choose content outside existing details tags to avoid nesting disclosures.")
        anchor = ""
        if spec in available:
            block = source[available[spec].body:end].strip("\n")
            if spec not in anchors(draft):
                anchor = f'<a id="{spec}"></a>\n'
        block = distinct(block, draft)
        if not block.strip():
            if anchor:
                draft += "\n" + anchor
            continue
        draft = (draft.rstrip("\n") + "\n\n" + anchor + "<details>\n<summary>" + escape(visible(title))
                 + "</summary>\n\n" + block + "\n\n</details>\n")
    return draft


def units(text):
    """Compare prose sentences and literal code lines, excluding heading labels."""
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        raw = line.strip()
        if not raw:
            continue
        if fence:
            if re.fullmatch(fence, raw):
                fence = None
            else:
                yield n, line
            continue
        marker = re.match(r"^(`{3,}|~{3,})", raw)
        if marker:
            fence = marker[1][0] + "{%d,}" % len(marker[1])
            continue
        if re.match(r"^(?:#{1,6}\s|</?(?:summary|details)\b)", raw, re.I):
            continue
        raw = re.sub(r"^(?:[-*+] |\d+\. )", "", raw)
        for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9*`])", raw):
            if part:
                yield n, part


def _match_rewrites(old, new, matches, used):
    """Assign the strongest remaining sentence pairs, breaking ties by source order."""
    def words(text):
        return set(re.findall(r"\w+", text.casefold()))

    index = defaultdict(list)
    tokens = {}
    for j, (_, text) in enumerate(new):
        if j not in used:
            tokens[j] = words(text)
            for word in tokens[j]:
                index[word].append(j)
    pairs = []
    for i, item in enumerate(old):
        if i in matches:
            continue
        terms = words(item[1])
        candidates = {j for w in terms if len(index[w]) <= 40 for j in index[w]}
        for j in sorted(candidates):
            common = len(terms & tokens[j])
            score = 2 * common / (len(terms) + len(tokens[j]))
            if common >= 3 and score >= .60:
                pairs.append((-score, i, j))
    for _, i, j in sorted(pairs):
        if i not in matches and j not in used:
            matches[i] = j
            used.add(j)


def compare(source, draft):
    def show(tag, item):
        return f"{tag}{item[0]}  {visible(item[1])}"

    old, new = list(units(source)), list(units(draft))
    exact = defaultdict(deque)
    for j, (_, text) in enumerate(new):
        exact[text].append(j)
    matches = {i: exact[text].popleft() for i, (_, text) in enumerate(old) if exact[text]}
    used = set(matches.values())
    groups = {k: [] for k in ("Omitted", "Rewritten", "Added", "Retained")}

    _match_rewrites(old, new, matches, used)
    for i, item in enumerate(old):
        before = show("L", item)
        if i not in matches:
            groups["Omitted"].append(before)
        else:
            after = new[matches[i]]
            if item[1] == after[1]:
                groups["Retained"].append(f"{before}  -> D{after[0]}")
            else:
                groups["Rewritten"].append(before + "\n  " + show("D", after))
    groups["Added"] = [show("D", item) for j, item in enumerate(new) if j not in used]
    return groups


def report(source, draft):
    groups = compare(source, draft)
    rows = ["README retention review (private)",
            " | ".join(f"{k} {len(v)}" for k, v in groups.items()),
            "L = original line, D = draft line. Counts cover sentences and code lines.",
            "Rewritten means a possible wording match. Check changed facts and unmatched paraphrases.",
            "Headings are listed separately. Check links, formatting and secrets before sharing."]
    for label, items in groups.items():
        rows.extend(["", label, *(items or ["(none)"])])
    rows.extend(["", "Original sections available to keep"])
    for key, section in choices(source):
        start = source.count("\n", 0, section.start) + 1
        end = source.count("\n", 0, section.end) + int(source[section.end-1] != "\n")
        rows.append(f"{visible(key)}  L{start}-{end}")
    return "\n".join(rows) + "\n"
