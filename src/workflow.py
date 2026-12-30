"""Identify a root agent workflow before ranking its supporting commands."""
import re


def root_workflow(root, files, read_lines):
    if "SKILL.md" not in files:
        return
    lines = read_lines(root / "SKILL.md")
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return
    end = lines.index("---", 1)
    description = next((s[12:].strip() for s in lines[1:end] if s.startswith("description:")), "")
    title = next(((i, s[2:].strip().lower()) for i, s in enumerate(lines, 1)
                  if i > end + 1 and s.startswith("# ")), None)
    if not title or not description:
        return
    number, task = title
    body = "\n".join(lines[number:]).lower()
    tags = {}
    if re.match(r"^(clean(?: up)?|simplify|refactor) ", task) and re.match(
            r"^(clean|simplify|refactor)", description, re.I):
        if (re.search(r"\bcode\b", task) and re.search(r"\b(docs|documentation)\b", task)
                and re.search(r"\b(remove|inline|refactor|simplify)\b", body)
                and re.search(r"\b(paragraphs|sentences|prose|markdown)\b", body)):
            task = "code and documentation cleanup"
            tags = {"code-cleanup": f"SKILL.md:{number}", "documentation": f"SKILL.md:{number}"}
    if not tags:
        # Prefer a specific, corroborated task heading over a brand or generic title.
        terms = set(re.findall(r"[a-z]{4,}", task)) - {"agent", "skill", "workflow", "tools"}
        if len([w for w in terms if w in description.lower() and w in body]) < 2:
            return
    if not re.fullmatch(r"[a-z0-9]+(?:[ -][a-z0-9]+)+", task) or len(task) > 50:
        return
    for topic in ("python", "rust", "markdown"):
        for i, line in enumerate(lines, 1):
            if re.search(rf"\b{topic}\b", line, re.I):
                tags[topic] = f"SKILL.md:{i}"
                break
    return {"primary": task, "method": "workflow", "source": f"SKILL.md:{number}", "related": tags}
