"""Rank terms without running target code."""
from outcomes import internal, outcome
from capabilities import infer
import os
import stat
from contextlib import suppress
from collections import defaultdict
from itertools import filterfalse, pairwise
from operator import itemgetter
import re
from pathlib import Path

CODE = ".py .js .jsx .ts .tsx .go .rs .java .cs .rb .cpp .c".split()
SKIP = (r"references|archives?|history|examples|fixtures|node_modules|vendor|target|build|"
        r"dist|out|output|collections|demo-output|venv|coverage|generated|__pycache__")
GENERIC = set("a an the for and or with from of to in on app project tasker tool tools service system manager helper main test tests example".split())
TECH = {".py": "python", ".rs": "rust", ".go": "go", ".ts": "typescript",
        ".js": "javascript", ".java": "java", ".rb": "ruby", ".cs": "csharp"}


TEST = re.compile(r"(^|[/_.-])(?:tests?|specs?|qualification|probes?|benchmarks?)(?:[/_.-]|$)", re.I)
LABEL = r"""['"]([a-z]{2,25}) ([a-z]{3,25})['"]"""
FEATURES = {
    "cli": r"\b(?:argparse|ArgumentParser|clap::|process\.argv)\b",
    "csv": r"\b(?:import csv|csv\.writer|csv\.DictWriter)\b",
    "pdf": r"\b(?:pypdf|pdfplumber|pdfkit)\b",
    "sqlite": r"\bsqlite3\b",
    "markdown": r"\b(?:markdown_it|markdown2|marked\.parse)\b",
}
HIDDEN = re.compile(r"^\.|^(?:" + SKIP + r")$", re.I)
SKIP_FILE = re.compile(HIDDEN.pattern + r"|^readme\.[^.]+$", re.I)
IGNORE = {"code": re.compile(r"^\s*(?:$|#|//|/\*|\*)").match}
KINDS = dict.fromkeys(CODE, "code") | {".md": "guide", "requirements.txt": "dependency", "PROJECT_INSTRUCTIONS.txt": "guide"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def paths(root):
    """Prune hidden trees."""
    require(root.is_dir(), "Select a repository.")
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(filterfalse(HIDDEN.match, dirs))
        for name in sorted(filterfalse(SKIP_FILE.match, names)):
            path = Path(folder, name)
            kind = KINDS.get(name, KINDS.get(path.suffix.lower()))
            if not kind:
                continue
            try:
                info = path.lstat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_size > 1_000_000:
                continue

            relative = path.relative_to(root).as_posix()
            if TEST.search(relative):
                kind = "test"

            with suppress(FileNotFoundError, NotADirectoryError):
                text = path.read_text("utf8", errors="replace")
                yield kind, relative, text.splitlines()


def index(root):
    groups = defaultdict(list)
    files = {}
    for kind, path, lines in paths(root):
        ignore = IGNORE.get(kind, str.isspace)
        for i, text in enumerate(lines, 1):
            if ignore(text):
                continue
            if kind == "code":
                files.setdefault(path, i)
            groups[kind].append((kind, path, i, text))

    refs = defaultdict(list)
    for path, i in files.items():
        refs[Path(path).suffix.lower()].append(f"{path}:{i}")
    threshold = max(1, len(files) / 5)
    languages = {tag: refs[ext][0] for ext, tag in TECH.items() if len(refs[ext]) >= threshold}

    other = groups["test"] + groups["guide"]
    support = "\n".join(map(itemgetter(3), other)).lower()
    return groups, languages, support


def matches(pattern, rows):
    rx = re.compile(pattern, re.I)
    for kind, path, number, line in rows:
        for match in rx.finditer(line):
            yield match, path, number, kind


def rank(pairs, rows):
    candidates = []
    weights = {"code": 4, "test": 2, "guide": 1}
    for a, b in pairs:
        pattern = rf"\b{a}[ -]+({b}s?)\b"
        hits = {}
        forms = {}
        for match, path, i, kind in matches(pattern, rows):
            hits.setdefault(kind, {}).setdefault(path, i)
            if kind == "code":
                forms.setdefault(match[1].lower(), f"{path}:{i}")
        if not all((forms, not internal(f"{a} {b}"))):
            continue
        term = max(forms, key=len)
        phrase = a + " " + (b if b.isupper() and b.lower() == term else term)
        score = sum(w * min(3, len(hits.get(k, {}))) for k, w in weights.items())
        candidates.append(dict(primary=phrase, source=forms[term], support=hits, score=score))

    return max(candidates, key=itemgetter("score"), default=None)


def select(title, groups, support):
    source = groups["code"] + groups["test"] + groups["guide"]
    words = re.findall(r"[A-Za-z][A-Za-z0-9]+", title)
    pairs = list(pairwise(words))

    # Keep a brand prefix intact at each camel-case boundary.
    joined = " ".join(words)
    for split in re.finditer(r"(?<=[a-z])(?=[A-Z][a-z])", joined):
        pos = split.start()
        prefix = joined[joined.rfind(" ", 0, pos) + 1:pos]
        tail = re.match(r"[A-Z][a-z0-9]+", joined[pos:])[0]
        pairs.append((prefix, tail))

    eligible = filterfalse(lambda pair: GENERIC.intersection(map(str.lower, pair)), pairs)
    report = rank(eligible, source)
    if report:
        return report

    inferred = infer(groups["code"])
    if inferred and not internal(inferred["primary"]):
        return inferred

    labels = {}
    for m, _, _, _ in matches(LABEL, groups["code"]):
        pair = m.groups()
        if all((not GENERIC.intersection(map(str.lower, pair)), " ".join(pair).lower() in support)):
            labels.setdefault(pair, None)
    return rank(labels, source)


def topics(phrase, groups, support, languages):
    code = groups["code"]
    tags = {phrase.lower().replace(" ", "-"): "primary phrase"}
    first, last = phrase.lower().split()
    pattern = rf"""['"]{first} ([a-z]{{3,24}}s)['"]"""
    objects = set(re.findall(r"\b[a-z]+s\b", support))
    objects.discard(last)
    for m, path, i, _ in matches(pattern, code):
        right = m[1].lower()
        if right in objects:
            tags[first + "-" + right] = tags[right] = f"{path}:{i}"

    for label, pattern in FEATURES.items():
        for _, path, i, _ in matches(pattern, code):
            tags[label] = f"{path}:{i}"
            break
    tags.update(languages)

    dependencies = groups["dependency"]
    package = r"^([a-z][\w-]+)\s*(?:[=<>!~]|$)"
    for m, path, i, _ in matches(package, dependencies):
        name = m[1].lower().replace("_", "-")
        if set(name.split("-")) & {first, last}:
            pattern = rf"^\s*(?:from|import)\s+{name.replace('-', '_')}\b"
            for _, src, n, _ in matches(pattern, code):
                tags[name] = f"{path}:{i} and {src}:{n}"
                break
    return tags


def enrich(data, root):
    require(isinstance(data, dict), "Use a JSON object.")
    name = data.get("name")
    require(isinstance(name, str), "Supply the project name.")
    about = data.get("about")
    require(isinstance(about, str), "Supply an About sentence.")
    slot = "{keyword}" if "{keyword}" in about else data.get("keyword")
    require(isinstance(slot, str) and slot.strip(), "Put {keyword} in About.")
    require(about.count(slot) == 1, "Use one keyword slot.")

    groups, languages, support = index(Path(root))
    report = outcome(groups) or select(name, groups, support)
    require(report, "No supported task. Supply reviewed keywords.")
    phrase = report["primary"]
    extra = report.pop("related", {})
    slug = phrase.lower().replace(" ", "-")
    if report.get("method") in {"workflow", "operation"}:
        tags = {slug: report["source"]} | extra
    else:
        tags = extra | topics(phrase, groups, support, languages)
    valid = [tag for tag in filter(tags.get, tags) if re.fullmatch("[a-z0-9][a-z0-9-]{0,49}", tag)]
    require(slug in valid, "Invalid primary topic.")
    report["topics"] = {tag: tags[tag] for tag in valid[:15]}

    result = dict(data, keyword=phrase, about=about.replace(slot, phrase), topics=valid[:15])
    return result, report
