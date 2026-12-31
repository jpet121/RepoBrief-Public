"""Read instructions first. Load source only for fallback searches."""

import os, re
from pathlib import Path
from itertools import pairwise
from collections import defaultdict, Counter
from src.purpose import NEGATIVE, TEST_PATH, declared
from src.outcomes import C, ai_workflow, instructions, outcome, workflow_matches


FILE_TYPES = dict.fromkeys(C["discover_CODE"].split(), "code")
FILE_TYPES.update(
    {
        "requirements.txt": "dependency",
        ".md": "guide",
        "PROJECT_INSTRUCTIONS.txt": "guide",
    }
)
MAX_BYTES = 1_000_000


def inventory(root):
    if not root.is_dir():
        raise ValueError("Select a local project directory.")
    skip = set(
        "references evals evaluations archive archives history examples fixtures node_modules vendor target build dist out output collections demo-output venv coverage generated __pycache__".split()
    )
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(
            d for d in dirs if not d.startswith(".") and d.lower() not in skip
        )
        yield from folder_files(root, folder, names)


def folder_files(root, folder, names):
    for name in sorted(names):
        if name.startswith(".") or name.lower().endswith((".min.js", ".bundle.js")) or re.fullmatch(r"readme\.[^.]+", name, re.I):
            continue
        file = Path(folder, name)
        kind = FILE_TYPES.get(name) or FILE_TYPES.get(file.suffix.lower())
        if kind == "guide" and file.stem.lower() in {"changes", "changelog", "history", "releases", "threat_model", "security"}:
            continue
        if not kind:
            continue
        path = file.relative_to(root).as_posix()
        if TEST_PATH.search(path):
            kind = "test"
        yield kind, path, file


def read_lines(file):
    try:
        if file.is_symlink() or not file.is_file() or file.stat().st_size > MAX_BYTES:
            return ()
        with file.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except (FileNotFoundError, NotADirectoryError):
        return ()
    if len(raw) > MAX_BYTES:
        return ()
    return raw.decode(errors="replace").splitlines()


def python_lines(lines):
    if not any("#" in line for line in lines):
        return lines
    import io
    import tokenize

    stream = io.StringIO("\n".join(lines))
    try:
        for token in tokenize.generate_tokens(stream.readline):
            if token.type == tokenize.COMMENT:
                number, column = token.start
                lines[number - 1] = lines[number - 1][:column]
    except (IndentationError, tokenize.TokenError):
        return ()
    return lines


def rows(items):
    for kind, path, file in items:
        lines = read_lines(file)
        if kind == "code" and file.suffix.lower() == ".py":
            lines = python_lines(lines)
        for n, s in enumerate(lines, 1):
            if (
                not s.strip()
                or kind == "code"
                and s.lstrip().startswith(("#", "//", "/*", "*"))
            ):
                continue
            yield kind, path, n, s


def allowed(term):
    return not re.fullmatch(
        "(json|csv|xml|sql|yaml|sqlite) (message|record|row|document|file|object|payload)s?",
        term,
        re.I,
    )


WEIGHTS = {"code": 4, "test": 2, "guide": 1}


def phrase_hits(pattern, rows):
    for _, path, n, line in rows:
        for match in pattern.finditer(line):
            yield path, n, match[1].lower()


def rank_pair(a, b, groups):
    hits = {}
    forms = {}
    pattern = re.compile(rf"\b{a}[ -]+({b}s?)\b", re.I)
    for kind in WEIGHTS:
        for path, n, word in phrase_hits(pattern, groups[kind]):
            hits.setdefault(kind, {}).setdefault(path, n)
            if kind == "code":
                forms.setdefault(word, f"{path}:{n}")
        if not forms:
            return
    score = sum(min(3, len(files)) * WEIGHTS[k] for k, files in hits.items())
    word = max(forms, key=len)
    title = a + " " + (b if b.isupper() and word == b.lower() else word)
    return dict(primary=title, source=forms[word], support=hits, score=score)


def literal(pairs, g):
    stop = set(C["discover_GENERIC"].split()) | {"it", "can", "could", "would", "should", "they", "we", "this", "that"}
    scores = (
        rank_pair(a, b, g)
        for a, b in pairs
        if not {a.lower(), b.lower()} & stop and allowed(a + " " + b)
    )
    return max(filter(None, scores), key=lambda item: item["score"], default=None)


def signal_rules(actions, formats, nouns):
    rules = {
        k: rf"\b(?:def|function|fn|func)\s+(?:\w+_)?(?:{v})(?:_\w+)?\s*\("
        for k, v in actions.items()
    }
    rules.update(formats)
    rules.update(C["capabilities_EXTRAS"])
    rules.update(
        {k: rf"\b{k}(?:s|_(?:type|id|name|data|total|number|schema))?\b" for k in nouns}
    )
    rx = re.compile(
        "|".join(f"(?P<x{i}>{v})" for i, v in enumerate(rules.values())), re.I
    )
    return rx, list(rules)


def signal_weight(key, text, token):
    w = 0
    if key in C["capabilities_ACTIONS"]:
        w = 2 * text.strip().startswith(("public ", "export ", "pub ")) + (
            "_" not in token
        )
    if key in C["capabilities_FORMATS"]:
        w = int(bool(re.search(r"\((row|event|record|input|payload|data)\b", text)))
    return w


def signals(code, rx, labels):
    groups = []
    refs = {}
    boundary = re.compile(r"^\s*(?:(?:pub|public|export|async|default)\s+)*(?:def|function|fn|func)\s+")
    previous = None
    for _, path, n, text in code:
        # Supported actions are declarations. Keep each declaration's own
        # evidence window so earlier occurrences cannot mask local matches.
        if path != previous or boundary.match(text):
            previous = path
            group = {}
            start = n
        for match in rx.finditer(text):
            key = labels[match.lastindex - 1]
            ref = f"{path}:{n}"
            refs.setdefault(key, ref)
            if key in C["capabilities_ACTIONS"] or key == "verify":
                group = {}
                start = n
            if n - start > 20:
                continue
            w = signal_weight(key, text, match[0])
            if not group:
                groups.append(group)
            if key not in group or group[key][0] < w:
                group[key] = (w, ref)
    return groups, refs


def capability_topics(action, format_name, noun, evidence, refs):
    tags = {
        noun + "-" + action: evidence[action] + " and " + evidence[noun],
        format_name.lower(): evidence[format_name],
    }
    if action == "validation":
        tags["data-validation"] = evidence[action]
        if "outcome" in evidence:
            tags["data-quality"] = evidence[action] + " and " + evidence["outcome"]
    if "data-integrity" in refs:
        tags["data-integrity"] = refs["data-integrity"]
    tags.update(
        {
            k: refs[k]
            for k in ("json-schema", "ndjson", "cloudevents", "cli", "linux")
            if k in refs
        }
    )
    return tags


def capability(code):
    # Most projects have no supported parser. Avoid the full signal scan there.
    formats = C["capabilities_FORMATS"]
    parser = re.compile("|".join(formats.values()), re.I)
    if not any(parser.search(line) for _, _, _, line in code):
        return
    actions = C["capabilities_ACTIONS"]
    nouns = C["capabilities_OBJECTS"].split()
    groups, refs = signals(code, *signal_rules(actions, formats, nouns))
    for group in groups:
        if "verify" in group and "integrity" in group:
            refs["data-integrity"] = group["verify"][1] + " and " + group["integrity"][1]
            break
    best = ()
    for signals_by_name in groups:

        def pick(keys):
            return max(
                (k for k in keys if k in signals_by_name),
                key=lambda k: signals_by_name[k][0],
                default=None,
            )

        action, format_name, noun = map(pick, (actions, formats, nouns))
        if None in (action, format_name, noun):
            continue
        weight = (
            noun not in ("row", "record"),
            signals_by_name[action][0],
            signals_by_name[format_name][0],
        )
        if weight <= best:
            continue
        best = weight
        evidence = {k: signals_by_name[k][1] for k in (action, format_name, noun)}
        local = {k: v[1] for k, v in signals_by_name.items()}
        tags = capability_topics(action, format_name, noun, local, refs)
        report = dict(
            method="capability",
            primary=format_name + " " + noun + "s",
            source=evidence[noun],
            signals=evidence,
            related=tags,
        )
    if best and allowed(report["primary"]):
        return report


def title_pairs(title):
    words = re.findall("[a-zA-Z][a-zA-Z0-9]+", title)
    pairs = list(pairwise(words))
    for word in words:
        for m in re.finditer("(?<=[a-z])[A-Z][a-z0-9]+", word):
            pairs.append((word[: m.start()], m[0]))
    return pairs


def opening_labels(g):
    docs, _ = instructions(g)
    for _, path, n, line in g["guide"]:
        if path.lower() in ROOT_GUIDES:
            docs[path].append((f"{path}:{n}", line))
    # A label must introduce an instruction, not merely occur inside
    # a longer word, code example or unrelated paragraph.
    opening = set()
    for path, lines in docs.items():
        if "/" in path and not path.lower().startswith(("doc/", "docs/")):
            continue
        for _, sentence in lines[:12]:
            words = re.match(r"^[\s#>*-]*([a-z]{2,25}) ([a-z]{3,25})\b", sentence, re.I)
            if words:
                opening.add((words[1].casefold(), words[2].casefold()))
    return opening


def documented_label(title, g):
    opening = opening_labels(g)
    labels = (
        pair
        for *_, line in g["code"]
        for pair in re.findall(
            r"""['"]([a-z]{2,25}) ([a-z]{3,25})['"]""", line, re.I
        )
        if tuple(w.casefold() for w in pair) in opening
        and "-".join(pair).casefold() != title.casefold()
    )
    return literal(dict.fromkeys(labels), g)


def fallback(title, g):
    code = g["code"]
    support = "\n".join(r[3] for r in g["test"] + g["guide"]).lower()
    result = literal(title_pairs(title), g)
    # A partial slug can be incidental. Require a complete title or guide support.
    slug = re.sub(r"[^a-z0-9]", "", title.casefold())
    if result and slug.startswith(result["primary"].casefold().replace(" ", "")) and " " not in title:
        result = None
    if result and re.search("[-_]", title) and "guide" not in result["support"]:
        result = None
    result = result or capability(code) or documented_label(title, g)
    if not result:
        return None
    tags = result.setdefault("related", {})
    first, last = result["primary"].lower().split()
    tags[first + "-" + last] = "primary phrase"
    languages = related_labels(code, support, first, last, tags)
    add_technology(code, languages, tags)
    add_dependencies(code, g["dependency"], first, last, tags)
    return result


def related_labels(code, support, first, last, tags):
    objects = set(re.findall(r"\b[a-z]+s\b", support)) - {last}
    languages = {}
    for _, p, n, s in code:
        languages.setdefault(p, f"{p}:{n}")
        for right in re.findall(
            r"""['"]""" + first + r""" ([a-z]{3,24}s)['"]""", s.lower()
        ):
            if right in objects:
                tags[first + "-" + right] = tags[right] = f"{p}:{n}"

    return languages


def add_feature(code, tags, tag, expr, prefix=""):
    pattern = re.compile(expr, re.I)
    for _, p, n, s in code:
        if pattern.search(s):
            tags[tag] = prefix + f"{p}:{n}"
            return


def add_technology(code, languages, tags):
    for k, v in C["discover_FEATURES"].items():
        add_feature(code, tags, k, v)
    counts = Counter(Path(p).suffix.lower() for p in languages)
    for ext, lang in C["discover_TECH"].items():
        if counts[ext] and counts[ext] * 5 >= len(languages):
            tags[lang] = next(
                v for p, v in languages.items() if p.lower().endswith(ext)
            )


def add_dependencies(code, dependencies, first, last, tags):
    for _, p, n, s in dependencies:
        m = re.match(r"([a-z][\w-]+)\s*(?:[<=>!~]|$)", s.lower())
        if m:
            dep = m[1].replace("_", "-")
            if {first, last}.intersection(dep.split("-")):
                add_feature(
                    code,
                    tags,
                    dep,
                    r"^\s*(?:import|from)\s+" + dep.replace("-", "_") + r"\b",
                    f"{p}:{n} and ",
                )


def keyword_slot(data):
    if not isinstance(data, dict) or not all(
        isinstance(data.get(k), str) for k in ["name", "about"]
    ):
        raise ValueError("Enter name and about as text.")
    text = data["about"]
    slot = "{keyword}" if "{keyword}" in text else data.get("keyword")
    if not isinstance(slot, str) or not slot.strip() or text.count(slot) != 1:
        raise ValueError("Include {keyword} once in about.")
    return slot


ROOT_GUIDES = {"readme.md", "agents.md"}
STALE = re.compile(
    r"\b(?:legacy|obsolete|outdated|deprecated|removed|formerly|historical|previously|"
    r"expired|abandoned|superseded|out.of.date|stale|archived?|planned|proposed|future|roadmap|todo|wishlist|unimplemented|"
    r"changelog|migration|unsupported|discontinued|old|experimental|used to)\b", re.I)
UNRELATED = re.compile(
    r"\b(?:examples?|alternatives?|credits?|acknowledg\w*|inspiration|references?|"
    r"related projects|see also|third.party|dependencies|contributing|license|"
    r"keywords?|topics?|badges?|comparisons?|other tools|history|release notes|non.goals)\b", re.I)


def root_guides(root, names):
    """Keep original line numbers, including across excluded Markdown sections."""
    for path in sorted(p for p in names if p.lower() in ROOT_GUIDES):
        fence = hidden = None
        comment = False
        for n, text in enumerate(read_lines(root / path)[:160], 1):
            line = text.strip()
            if fence:
                if re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), line):
                    fence = None
                continue
            if comment or "<!--" in line:
                comment = "-->" not in line
                continue
            marker = re.match(r"^`{3,}|^~{3,}", line)
            if marker:
                fence = marker[0]
                continue
            heading = re.match(r"^(#{1,6})\s+", line)
            if heading:
                level = len(heading[1])
                if hidden and level <= hidden:
                    hidden = None
                if not hidden and (STALE.search(line) or UNRELATED.search(line)):
                    hidden = level
            if hidden or len(line) > 1000 or line.startswith((">", "|", "![")) or text.startswith(("    ", "\t")):
                continue
            line = re.sub(r"\[([^\]]*)\]\([^)]*\)|https?://\S+", r"\1", line)
            for sentence in re.split(r"(?<=[?!.])\s+", line):
                if sentence and not any(rx.search(sentence) for rx in (NEGATIVE, STALE, UNRELATED)):
                    yield "guide", path, n, sentence


def agreed_workflow(guides):
    """A generic workflow claim without code needs both root documents."""
    docs = defaultdict(list)
    for _, path, n, text in guides:
        docs[path.lower()].append((f"{path}:{n}", text))
    if docs.keys() != ROOT_GUIDES:
        return
    choices = [workflow_matches({key: lines}, lines) for key, lines in docs.items()]
    if len(choices[0]) == 1 and choices[0].keys() == choices[1].keys():
        report = next(iter(choices[0].values()))
        other = next(iter(choices[1].values()))
        report["signals"]["corroboration"] = other["source"]
        report["related"] = {k: v for k, v in report["related"].items()
                             if v and other["related"].get(k)}
        return report


def corroborate_task(report, guides):
    pattern = re.compile(r"\b" + re.escape(report["primary"]).replace(r"\ ", "[ -]") + r"s?\b", re.I)
    for _, path, n, text in guides:
        if pattern.search(text):
            report.setdefault("documentation", {}).setdefault(path, f"{path}:{n}")
    return report


def scan(root, name, names=None):
    root = Path(root)
    if names is None:
        from src.layout import plan
        names = plan(root)["files"]
    from src.workflow import root_workflow
    guides = list(root_guides(root, names))
    workflow = root_workflow(root, names, read_lines)
    if workflow:
        return corroborate_task(workflow, guides)
    # Keep raw root prose out of alternate metadata and semantic inference paths.
    sources = {path for path in names if path.lower() not in ROOT_GUIDES}
    files = [item for item in inventory(root) if item[1] in sources]
    g = defaultdict(list)
    g["guide"] = list(rows(f for f in files if f[0] == "guide"))

    def load_code():
        for row in rows(f for f in files if f[0] != "guide"):
            g[row[0]].append(row)

    def description():
        return declared(root, name, sources, read_lines)

    from src.semantics import refine
    report = outcome(g, load_code, description)
    if not report:
        # Root prose may support an operation or label already present in code.
        g["guide"].extend(guides)
        if guides:
            report = outcome(g)
    if not report:
        report = fallback(name, g) or agreed_workflow(guides) or ai_workflow(g)
    if not report:
        raise ValueError("No supported task. Replace {keyword} in about, set keyword and topics, then retry with --manual.")
    return corroborate_task(refine(report, root, sources, read_lines), guides)


def enrich(data, root, names=None):
    slot = keyword_slot(data)
    report = scan(root, data["name"], names)
    term = report["primary"]
    slug = term.lower().replace(" ", "-")
    tags = (
        {slug: report["source"]}
        if report.get("method") in ("operation", "workflow", "description")
        else {}
    )
    tags.update(report.pop("related", {}))
    items = [
        (k, v)
        for k, v in tags.items()
        if v and re.fullmatch("[a-z0-9][a-z0-9-]{0,49}", k)
    ]
    report["topics"] = dict(items[:15])
    if slug not in report["topics"]:
        raise ValueError("Choose a shorter primary topic.")
    return data | dict(
        keyword=term,
        about=data["about"].replace(slot, term),
        topics=list(report["topics"]),
    ), report
