"""Read instructions first. Load source only for fallback searches."""

import os, re
from pathlib import Path
from itertools import pairwise
from collections import defaultdict, Counter
from src.outcomes import C, outcome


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
        "references archive archives history examples fixtures node_modules vendor target build dist out output collections demo-output venv coverage generated __pycache__".split()
    )
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(
            d for d in dirs if not d.startswith(".") and d.lower() not in skip
        )
        yield from folder_files(root, folder, names)


def folder_files(root, folder, names):
    for name in sorted(names):
        if name.startswith(".") or re.fullmatch(r"readme\.[^.]+", name, re.I):
            continue
        file = Path(folder, name)
        kind = FILE_TYPES.get(name) or FILE_TYPES.get(file.suffix.lower())
        if not kind:
            continue
        path = file.relative_to(root).as_posix()
        if re.search(
            r"(^|[._/-])(tests?|specs?|qualification|probes?|benchmarks?)([._/-]|$)",
            path,
            re.I,
        ):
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
    stop = set(C["discover_GENERIC"].split())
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
    files = defaultdict(dict)
    refs = {}
    for _, path, n, text in code:
        for match in rx.finditer(text):
            key = labels[match.lastindex - 1]
            ref = f"{path}:{n}"
            refs.setdefault(key, ref)
            w = signal_weight(key, text, match[0])
            if key not in files[path] or files[path][key][0] < w:
                files[path][key] = (w, ref)
    return files, refs


def capability_topics(action, format_name, noun, evidence, refs):
    tags = {
        noun + "-" + action: evidence[action] + " and " + evidence[noun],
        format_name.lower(): evidence[format_name],
    }
    if action == "validation":
        tags["data-validation"] = evidence[action]
        if "outcome" in refs:
            tags["data-quality"] = evidence[action] + " and " + refs["outcome"]
    if "verify" in refs and "integrity" in refs:
        tags["data-integrity"] = refs["verify"] + " and " + refs["integrity"]
    tags.update(
        {
            k: refs[k]
            for k in ("json-schema", "ndjson", "cloudevents", "cli", "linux")
            if k in refs
        }
    )
    return tags


def capability(code):
    actions = C["capabilities_ACTIONS"]
    formats = C["capabilities_FORMATS"]
    nouns = C["capabilities_OBJECTS"].split()
    files, refs = signals(code, *signal_rules(actions, formats, nouns))
    best = ()
    for signals_by_name in files.values():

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
        tags = capability_topics(action, format_name, noun, evidence, refs)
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


def fallback(title, g):
    code = g["code"]
    support = "\n".join(r[3] for r in g["test"] + g["guide"]).lower()
    result = literal(title_pairs(title), g) or capability(code)
    if not result:
        labels = (
            pair
            for *_, line in code
            for pair in re.findall(
                r"""['"]([a-z]{2,25}) ([a-z]{3,25})['"]""", line, re.I
            )
            if " ".join(pair).lower() in support
        )
        result = literal(dict.fromkeys(labels), g)
    if not result:
        raise ValueError("No supported task. Set keyword and topics. Add --manual for staging or omit --repo for a text preview.")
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


def planned_files(root, names):
    if names is None:
        from src.layout import plan
        names = plan(root)["files"]
    return [item for item in inventory(root) if item[1] in names]


def scan(root, name, names=None):
    files = planned_files(Path(root), names)
    g = defaultdict(list)
    g["guide"] = list(rows(f for f in files if f[0] == "guide"))
    report = outcome(g)
    if not report:
        for r in rows(f for f in files if f[0] != "guide"):
            g[r[0]].append(r)
        report = outcome(g) or fallback(name, g)
    return report


def enrich(data, root, names=None):
    slot = keyword_slot(data)
    report = scan(root, data["name"], names)
    term = report["primary"]
    slug = term.lower().replace(" ", "-")
    tags = (
        {slug: report["source"]}
        if report.get("method") in ("operation", "workflow")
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
