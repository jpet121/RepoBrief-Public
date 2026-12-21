"""Infer discoverable tasks from related implementation signals in one source file."""
import re
from collections import defaultdict
from operator import itemgetter

# Normalize implementation vocabulary into terms a prospective user might search.
ACTIONS = {
    "validation": r"validate|check|lint|audit|evaluate|screen",
    "conversion": r"convert|transform|transcode|render",
    "extraction": r"extract|collect|scrape",
    "comparison": r"compare|diff|reconcile",
    "import": r"import|ingest|load",
    "export": r"export|emit|save",
    "deduplication": r"deduplicate|dedup",
}
FORMATS = {
    "JSON": r"\b(?:serde_)?json(?:::|\.)(?:parse|load[s]?|dump[s]?|from_(?:slice|str)|to_string)\b",
    "CSV": r"\bcsv(?:::|\.)(?:DictReader|DictWriter|Reader(?:Builder)?|Writer|read|parse)\b",
    "PDF": r"\b(?:PdfReader|PdfWriter|pdfplumber\.open|fitz\.open|pymupdf\.open)\b",
    "XML": r"\b(?:ElementTree|ET|xml)(?:\.|::)(?:parse|fromstring|iterparse|load)\b",
    "Excel": r"\b(?:read_excel|to_excel|load_workbook|ExcelWriter)\b",
}
# Prefer domain objects over generic records and files.
OBJECTS = "event invoice order payment message transaction customer alert shipment ticket report transcript image document record row"
EXTRAS = {
    "cli": r"\b(?:args_os|argparse|ArgumentParser|process\.argv|clap::Parser)\b",
    "ndjson": r"\b(?:Format::Ndjson|ndjson\.(?:load|dump)|jsonlines\.open)\b",
    "cloudevents": r"\b(?:Format::CloudEvents|CloudEvent\s*\(|cloudevents\.http)\b",
    "json-schema": r"json-schema\.org/|\bjsonschema\.validate\b",
    "linux": r"\bSYS_openat2\b|/proc/self/|target_os\s*=\s*[\"']linux",
    "integrity": r"\bsha256\s*\(|\bSha256::digest",
    "verify": r"\b(?:fn|def|function)\s+verify\w*\s*\(",
    "outcome": r"\b(?:Status::(?:Valid|Invalid)|rejected_records|invalid_rows|failed_rules)\b",
}
FUNCTION = r"\b(?:fn|def|function|func)\s+(?:\w+_)?(?:{})(?:_\w+)?\s*\("
PATTERNS = {
    **{k: FUNCTION.format(v) for k, v in ACTIONS.items()},
    **FORMATS, **EXTRAS,
    **{k: rf"\b{k}(?:s|_(?:id|type|data|total|number|name|schema))?\b" for k in OBJECTS.split()},
}
SIGNALS = re.compile("|".join(f"(?P<s{i}>{rx})" for i, rx in enumerate(PATTERNS.values())), re.I)
NAMES = tuple(PATTERNS)


def signals(rows):
    """Prefer direct operations and payload reads over generic helpers and settings."""
    by_file = defaultdict(dict)
    all_refs = {}
    for _, path, number, text in rows:
        for hit in SIGNALS.finditer(text):
            label = NAMES[hit.lastindex - 1]
            ref = f"{path}:{number}"
            weight = 1
            if label in ACTIONS:
                weight += int("_" not in hit[0])
                weight += 2 * int(text.lstrip().startswith(("pub ", "public ", "export ")))
            if label in FORMATS:
                weight += int(bool(re.search(r"\((?:record|row|event|payload|input|data)\b", text)))
            evidence = by_file[path]
            if label not in evidence or weight > evidence[label][0]:
                evidence[label] = weight, ref
            all_refs.setdefault(label, ref)
    return by_file, all_refs


def infer(rows):
    """Require action, format and object in a single implementation file."""
    files, refs = signals(rows)
    candidates = []
    for path, seen in files.items():
        actions = list(filter(seen.__contains__, ACTIONS))
        formats = list(filter(seen.__contains__, FORMATS))
        objects = list(filter(seen.__contains__, OBJECTS.split()))
        if not all((actions, formats, objects)):
            continue
        weights = {k: v[0] for k, v in seen.items()}
        verb = max(actions, key=weights.get)
        fmt = max(formats, key=weights.get)
        noun = objects[0]
        priority = (noun not in ("record", "row"), seen[verb][0], seen[fmt][0])
        candidates.append((priority, verb, fmt, noun, path))

    if not candidates:
        return None
    _, action, fmt, noun, path = max(candidates, key=itemgetter(0))
    evidence = {k: files[path][k][1] for k in (action, fmt, noun)}
    return dict(method="capability", primary=f"{fmt} {noun}s", source=evidence[noun],
                signals=evidence, related=related(action, fmt, noun, evidence, refs))


def related(action, fmt, noun, evidence, refs):
    """Keep every suggested topic tied to the behavior that supports it."""
    task = f"{noun}-{action}"
    tags = {task: f"{evidence[action]} and {evidence[noun]}"}
    tags[fmt.lower()] = evidence[fmt]

    if action == "validation":
        tags["data-validation"] = evidence[action]
        if "outcome" in refs:
            tags["data-quality"] = f"{evidence[action]} and {refs['outcome']}"

    if {"integrity", "verify"} <= refs.keys():
        tags["data-integrity"] = f"{refs['verify']} and {refs['integrity']}"

    return tags | {k: refs[k] for k in ("json-schema", "ndjson", "cloudevents", "cli", "linux") if k in refs}
