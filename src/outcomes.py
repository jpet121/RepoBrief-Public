import re, json
from pathlib import Path
from collections import defaultdict
from src.purpose import NEGATIVE

C = json.loads(Path(__file__).with_name("catalog.json").read_bytes())


def citation(expr, lines):
    regex = re.compile(r"\b(?:" + expr + r")\b", re.I)
    return next((ref for ref, s in lines if regex.search(s)), None)


def opening_instructions(path, number):
    return number <= 160 and Path(path).stem.lower() in C["outcomes_OPERATIONS"].split()


def instructions(groups):
    docs = defaultdict(list)
    sentences = []
    for _, path, n, line in groups["guide"]:
        for s in re.split(r"(?<=[?!.])\s+", line):
            if NEGATIVE.search(s):
                continue
            sentences.append((f"{path}:{n}", s))
            if opening_instructions(path, n):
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
        if obj in {"for", "from", "with", "into", "and", "the"}:
            continue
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


def outcome(groups, load_code=None, description=None):
    docs, sentences = instructions(groups)
    choices = workflow_matches(docs, sentences)
    if not choices and description:
        report = description()
        if report:
            return report
    if not choices and load_code:
        load_code()
    if not choices and sentences:
        # An index or glossary can name a function without describing a task.
        indexes = {"directory", "glossary", "contents", "abbreviations", "symbols", "changelog"}
        support = [(ref, line) for ref, line in sentences
                   if Path(ref.rsplit(":", 1)[0]).stem.casefold() not in indexes]
        choices = operation_matches(groups, support)
    if choices:
        if len(choices) > 1:
            raise ValueError(
                "Multiple tasks match. Choose a narrower folder or supply keyword and topics, then repeat with --manual."
            )
        return next(iter(choices.values()))


# Match a task and independent supporting instructions in the same guide.
PROMPT_TASK = (
    r"prompt[ -]engineering|(?:engineer|compile|design|build|create|optimi[sz]e|generate)"
    r" (?:an? |the )?(?:(?:reusable|AI|LLM|structured|XML) )?prompts?"
)
STRUCTURE = r"structured[ -]prompt(?:ing|s)?|prompt[ -]templates?"
AI_TASK = r"(?:AI|LLM|agentic|AI agent)[ -](?:workflows?|pipelines?|orchestration)"
AI_RULES = (
    ("prompt engineering", PROMPT_TASK + r";AI|LLMs?|Codex|language models?|chat|chatbots?|ChatGPT;"
     r"compile|reusable|templates?|evaluate|test|optimi[sz]e|validation|validate|structured"),
    ("structured prompting", STRUCTURE + r";context|instructions?|rules?;inputs?|variables?|fields?"),
    ("AI workflows", AI_TASK + r";run|build|automate|orchestrate|execute|chain;"
     r"agents?|models?|prompts?|tools?|steps?|tasks?"),
)


def ai_workflow(groups):
    docs = defaultdict(list)
    for ref, text in instructions(groups)[1]:
        path, number = ref.rsplit(":", 1)
        if opening_instructions(path, int(number)) or (int(number) <= 160
                and path.lower() in {"agents.md", "readme.md"}):
            docs[path].append((ref, text))
    for path in sorted(docs, key=lambda p: (p.count("/"), p.lower() == "readme.md", p)):
        lines = docs[path]
        matches = {title: refs for title, rules in AI_RULES
                   if (refs := required_signals(rules, lines))}
        if not matches:
            continue
        title = next(iter(matches))
        refs = matches[title]
        tags = {key.lower().replace(" ", "-"): next(iter(value.values()))
                for key, value in matches.items()}
        if "prompt engineering" in matches:
            structure = citation(STRUCTURE, lines)
            if not structure and required_signals(r"context;rules?;inputs?", lines):
                structure = citation(r"XML|JSON", lines)
            if structure:
                tags["structured-prompting"] = structure
            if required_signals(r"compile;run;validated?|validation", lines):
                tags["ai-workflows"] = citation("run", lines)
        # Allow the root README to corroborate platforms after establishing the task.
        support = lines + [row for name, rows in docs.items()
                           if name.lower() == "readme.md" and name != path for row in rows]
        tags.update(workflow_topics("codex xml json python linux windows", support))
        return dict(method="workflow", primary=title, source=next(iter(refs.values())),
                    signals=refs, related=tags)
