"""Find user tasks in operational instructions. Never execute the instructions."""
from collections import defaultdict
from pathlib import Path
import re

# Each rule pairs required signals with optional topics and their evidence patterns.
TASKS = {
    "GitHub README": (
        "generate|create;github readme;about;topics;keywords?",
        "readme-generator:generate documentation github-topics:topics keyword-discovery:keywords technical-writing:writing markdown cli python"),
    "Oracle Fusion Cloud": (
        "oracle fusion;hcm;erp;rfps?|proposals?;advisor|advice",
        "oracle-hcm:hcm oracle-erp:erp proposal-management:rfps? public-sector:government education payroll integration reporting security implementation"),
    "approval controls": (
        "approval;absent|missing|required;hold|block|withhold|held;release|manifest|awards?",
        "human-in-the-loop:approval audit-trail:receipts? workflow-automation:runner governance:approvals? verification provenance xml json python"),
    "Codex context": (
        "codex;handoff|continuation;originals?|source;tokens?|compact|read|reads",
        "context-management:handoff codex token-management:tokens? developer-tools:helpers? handoff prompts research linux windows python"),
    "Oracle calendars": (
        "oracle;calendars?;workbooks?;events?|shared-event;membership|assignment|validates",
        "calendar-management:calendars? oracle excel workbook validation:validates scheduling:dates events bulk-operations:batch|bulk payroll python"),
    "Codex instructions": (
        "codex;audit|inspect;instructions|agents[.]md;clean|cleanup",
        "configuration-audit:audit codex agents-md:agents[.]md skills cleanup:clean offline connectors git python"),
    "YouTube transcripts": (
        "youtube;transcripts?;captions?;collection|collect|download",
        "youtube-captions:captions? youtube caption-extraction:collection batch-processing:batch source-links:links? resume verification captions python windows linux"),
    "requirements review": (
        "review requirements|requirements review;scope|boundaries;exclusions;approval",
        "requirements-engineering:requirements? acceptance-criteria:acceptance traceability scope evidence validation review approval python"),
    "document conversion": (
        "pdf;docx|office;markdown;convert|converting|converter",
        "pdf markdown docx xlsx pptx spreadsheets batch-processing:batch office"),
    "solution design": (
        "select|choose;simplest|least complex;solution;handoff|hand off;requirements?",
        "requirements-engineering:requirements? solution-selection:select handoff traceability acceptance-criteria:acceptance decision-making:decisions? verification review python"),
    "workflow design": (
        "human workflow|user workflow;design;requirements;handoff",
        "requirements-engineering:requirements? human-workflow:human.workflow handoff reconciliation validation verification planning delivery design"),
    "clean code": (
        "clean|refactor;code;docs|documentation;preserve behavior|preserving behavior;tests",
        "refactoring:preserve.behavior code-quality:code documentation:docs testing:tests? python rust pytest unittest code-review:review"),
    "project handoff": (
        "workspace;resume|resuming;deliver|delivery;requirements?;without this chat|handoff",
        "requirements:requirements? workspace project-planning:plan verification acceptance-criteria:acceptance recovery checkpointing:checkpoint implementation markdown python"),
    "build quality": (
        "build quality|quality checks;cleanup;audit;tests;code",
        "code-quality:code test-automation:automated.tests audit cleanup documentation:docs tests verification scope python rust"),
    "performance optimization": (
        "speed|performance;workloads?;compare|benchmark;gains|improvements",
        "benchmarking:workloads? performance:speed verification:verify quality-assurance:assertions? recovery testing:tests? debugging:debug optimization:optimize python"),
}
OPERATIONS = set("guide tasker start_here mission skill method requirements project_instructions quick_start design verification workflow".split())


def evidence(pattern, rows):
    rx = re.compile(rf"\b(?:{pattern})\b", re.I)
    return next((f"{p}:{n}" for p, n, text in rows if rx.search(text)), None)


def instructions(rows):
    docs = defaultdict(list)
    guides = []
    for _, path, n, line in rows:
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            if NEGATIVE.search(sentence):
                continue
            guides.append((path, n, sentence))
            if n <= 160 and Path(path).stem.lower() in OPERATIONS:
                docs[path].append(guides[-1])
    return docs, guides


def required_hits(signals, lines):
    hits = {}
    for signal in signals.split(";"):
        source = evidence(signal, lines)
        if not source:
            return None
        hits[signal] = source
    return hits


def workflow_candidates(docs, guides):
    for path, lines in docs.items():
        for phrase, (signals, topics) in TASKS.items():
            hits = required_hits(signals, lines)
            if not hits:
                continue
            first = next(iter(hits.values()))
            priority = path.count("/"), int(first.rsplit(":", 1)[1]) > 5
            pairs = (entry.partition(":") for entry in topics.split())
            tags = {k: evidence(rx or k, guides) for k, _, rx in pairs}
            yield priority, dict(method="workflow", primary=phrase, source=first, signals=hits, related=tags)


ACTIONS = {
    "reconcile": "reconciliation", "schedule": "scheduling", "forecast": "forecasting",
    "approve": "approval", "track": "tracking", "route": "routing", "allocate": "allocation",
    "recover": "recovery", "prioritize": "prioritization", "match": "matching",
    "deduplicate": "deduplication", "assign": "assignment", "estimate": "estimation",
}
FUNCTION = re.compile(r"\b(?:def|fn|function|func)\s+([a-z]+)_([a-z]{3,32})\s*\(")
INTERNAL = set("data file log json message record event row token request job task object config cache".split())
NEGATIVE = re.compile(r"\b(?:never|unsupported|cannot|does not|do not|not supported|won.t)\b", re.I)
internal = re.compile(r"(?:json|csv|xml|sql|yaml|sqlite) (?:messages?|records?|rows?|documents?|files?|objects?|payloads?)$", re.I).fullmatch


def operations(groups, guides):
    for _, path, n, line in groups["code"]:
        match = FUNCTION.search(line)
        if not match:
            continue
        verb, noun = match.groups()
        stem = noun.removesuffix("s")
        if verb not in ACTIONS or stem in INTERNAL:
            continue
        obj = noun if noun.endswith(("ss", "ies", "ses", "us", "is")) else stem
        phrase = f"{obj} {ACTIONS[verb]}"
        instruction = re.compile(rf"\b(?:{verb} (?:the )?{obj}s?|{phrase})\b", re.I)
        for guide, i, text in guides:
            if instruction.search(text):
                yield (0, False), dict(method="operation", primary=phrase, source=f"{path}:{n}",
                    signals={"action": f"{path}:{n}", "instruction": f"{guide}:{i}"})
                break


def outcome(groups):
    docs, guides = instructions(groups["guide"])
    candidates = list(workflow_candidates(docs, guides)) or list(operations(groups, guides))
    if not candidates:
        return None
    best = min(priority for priority, _ in candidates)
    winners = {r["primary"]: r for priority, r in candidates if priority == best}
    if len(winners) > 1:
        raise ValueError("Multiple tasks. Narrow the folder or select keywords manually.")
    return next(iter(winners.values()))
