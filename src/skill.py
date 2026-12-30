"""Validate assistant metadata against two local files before using it."""
import json

from src.citations import review
from src.discover import read_lines


def _citations(root, files, evidence):
    if not isinstance(evidence, list) or len(evidence) != 2:
        raise ValueError("Supply two citations.")
    citations = {}
    for item in evidence:
        if not isinstance(item, dict) or set(item) != {"path", "line", "quote"}:
            raise ValueError("Each citation needs path, line and quote.")
        name, number, quote = item["path"], item["line"], item["quote"]
        if not isinstance(name, str) or name not in files or name in citations:
            raise ValueError("Cite two distinct files included by the layout. Check excluded folders and spelling.")
        lines = read_lines(root / name)
        if (type(number) is not int or not 1 <= number <= len(lines)
                or not isinstance(quote, str) or not quote.strip()
                or lines[number - 1].strip() != quote.strip()):
            raise ValueError(f"Check the exact quote and line number for {name}.")
        citations[name] = f"{name}:{number}"
    return citations.values()


def apply_skill(path, root, files, data):
    if path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Keep the skill proposal outside the project.")
    if not path.is_file():
        raise ValueError("No proposal file. Check --skill or generate one outside the project.")
    if path.stat().st_size > 65536:
        raise ValueError("Keep the proposal within 64 KiB.")
    proposal = json.loads(path.read_bytes())
    if not isinstance(proposal, dict) or set(proposal) - {"rationale"} != {"keyword", "about", "topics", "evidence"}:
        raise ValueError("Expected keyword, about, topics and evidence.")
    json.dumps(proposal, ensure_ascii=False).encode("utf-8")
    evidence = proposal.pop("evidence")
    first, second = _citations(root, files, evidence)
    rationale = proposal.pop("rationale", None)
    if isinstance(proposal["keyword"], str):
        proposal["keyword"] = proposal["keyword"].strip(" \t")
    indirect = review(proposal["keyword"], evidence, rationale)
    from src.workflow import root_workflow
    workflow = root_workflow(root, files, read_lines)
    if workflow and evidence[0]["path"] != "SKILL.md":
        raise ValueError("Cite the root SKILL.md workflow before describing supporting tools.")
    if not isinstance(data, dict):
        raise ValueError("Expected a facts object.")
    return data | proposal, {
        **({"review": indirect} if indirect else {}),
        **({"rationale": rationale} if rationale else {}),
        "primary": proposal["keyword"], "method": "skill", "source": first,
        "signals": {"workflow": first, "confirmation": second},
        "topics": dict.fromkeys(proposal["topics"], first)
        if isinstance(proposal["topics"], list) and all(isinstance(t, str) for t in proposal["topics"]) else {},
    }
