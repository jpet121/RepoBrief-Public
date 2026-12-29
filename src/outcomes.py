import re, json
from pathlib import Path
from collections import defaultdict

C = json.loads(Path(__file__).with_name("catalog.json").read_bytes())


def citation(expr, lines):
    regex = re.compile(r"\b(?:" + expr + r")\b", re.I)
    return next((ref for ref, s in lines if regex.search(s)), None)


def instructions(groups):
    docs = defaultdict(list)
    sentences = []
    for _, path, n, line in groups["guide"]:
        for s in re.split(r"(?<=[?!.])\s+", line):
            if re.search(
                r"\b(never|unsupported|cannot|does not|do not|not supported|won.t)\b",
                s,
                re.I,
            ):
                continue
            sentences.append((f"{path}:{n}", s))
            if n <= 160 and Path(path).stem.lower() in C["outcomes_OPERATIONS"].split():
                docs[path].append(sentences[-1])
    return docs, sentences


def workflow_topics(options, sentences):
    tags = {}
    for spec in options.split():
        key, _, pattern = spec.partition(":")
        tags[key] = citation(pattern or key, sentences)
    return tags


def required_signals(rules, lines):
    refs = {}
    for rule in rules.split(";"):
        ref = citation(rule, lines)
        if not ref:
            return
        refs[rule] = ref
    return refs


def workflow_matches(docs, sentences):
    found = defaultdict(dict)
    for doc, lines in docs.items():
        for title, (rules, options) in C["outcomes_TASKS"].items():
            refs = required_signals(rules, lines)
            if refs:
                first = next(iter(refs.values()))
                score = (doc.count("/"), int(first.rsplit(":", 1)[1]) > 5)
                tags = workflow_topics(options, sentences)
                found[score][title] = dict(
                    method="workflow",
                    primary=title,
                    source=first,
                    signals=refs,
                    related=tags,
                )
    return found[min(found)] if found else {}


def operation_matches(groups, sentences):
    choices = {}
    for _, path, n, line in groups["code"]:
        m = re.search(r"\b(?:fn|func|function|def)\s+([a-z]+)_([a-z]{3,32})\s*\(", line)
        if not m:
            continue
        verb, obj = m.groups()
        action = C["outcomes_ACTIONS"].get(verb)
        if not action or obj.removesuffix("s") in C["outcomes_INTERNAL"].split():
            continue
        if not obj.endswith(("ss", "ies", "ses", "us", "is")):
            obj = obj.removesuffix("s")
        title = obj + " " + action
        note = citation(f"{title}|{verb} (?:the )?{obj}s?", sentences)
        if note:
            ref = f"{path}:{n}"
            choices[title] = dict(
                method="operation",
                primary=title,
                source=ref,
                signals=dict(action=ref, instruction=note),
            )
    return choices


def outcome(groups):
    docs, sentences = instructions(groups)
    choices = workflow_matches(docs, sentences)
    if not choices and sentences:
        choices = operation_matches(groups, sentences)
    if choices:
        if len(choices) > 1:
            raise ValueError(
                "Multiple tasks match. Choose a narrower folder or use manual mode."
            )
        return next(iter(choices.values()))
