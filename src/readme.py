"""Compose a README from supplied facts. No project commands are executed."""
import re
import sys
from html import unescape

TITLES = {
    "overview": "What it does",
    "start": "Quick start",
    "result": "Check the result",
    "limits": "Limitations",
    "help": "Next steps",
}


def clean(field, item):
    if not isinstance(item, str) or not item.strip() or item.splitlines() != [item]:
        raise ValueError(f"Enter one nonempty line in {field}.")
    if "\u2014" in unescape(item):
        raise ValueError(f"Replace the em dash in {field} with a comma or period.")
    try:
        item.encode("utf-8")
    except UnicodeError as exc:
        raise ValueError(f"Replace invalid Unicode in {field} and save as UTF-8.") from exc
    return item.strip()


def entries(field, items):
    if not isinstance(items, list) or not items:
        raise ValueError(f"Use a JSON array with at least one text entry for {field}.")
    return [clean(f"{field} entry {i}", item) for i, item in enumerate(items, 1)]


def command_blocks(blocks):
    if not isinstance(blocks, list) or not blocks:
        raise ValueError("Use an array of command blocks in commands.")
    for i, block in enumerate(blocks, 1):
        field = f"commands entry {i}"
        if not isinstance(block, dict) or set(block) != {"label", "language", "lines"}:
            raise ValueError(f"Supply label, language and lines for {field}.")
        label = clean(field + " label", block["label"])
        language = clean(field + " language", block["language"])
        if not re.fullmatch(r"[a-zA-Z0-9_+-]+", language):
            raise ValueError(f"Use a code language such as sh or powershell for {field}.")
        lines = block["lines"]
        entries(field + " lines", lines)
        # Retain significant indentation and prevent commands closing their fence.
        body = "\n".join(lines)
        fence = "`" * (1 + max([2] + [len(m) for m in re.findall(r"`+", body)]))
        yield f"**{label}**\n\n{fence}{language}\n{body}\n{fence}"


def overview(page, features):
    """Drop exact repeats only. Different numbers, paths and case can matter."""
    seen = set()

    def unique(text):
        key = " ".join(text.split()).rstrip(".")
        if key in seen:
            return ""
        seen.add(key)
        return text

    unique(page["about"])
    parts = []
    if "value" in page:
        parts.append(unique(page["value"]))
    if "audience" in page:
        parts.append(" ".join(filter(None, (unique(page["audience"]), unique(page["problem"])))))
    bullets = [f"- {item}" for item in features if unique(item)]
    parts.append("\n".join(bullets))
    return "\n\n".join(filter(None, parts))


def numbered_steps(steps):
    """Format a standalone, explicitly quoted command in place, preserving order."""
    parts = []
    for number, step in enumerate(steps, 1):
        command = re.fullmatch(r"Run `([^`]+ [^`]+)`\.?", step)
        if command:
            indent = " " * (len(str(number)) + 2)
            parts.append(f"{number}. Run this command.\n\n{indent}```\n{indent}{command[1]}\n{indent}```\n")
        else:
            parts.append(f"{number}. {step}")
    return "\n".join(parts).rstrip()


PLATFORMS = {
    "Run.cmd": "**Windows** · Double-click `Run.cmd`.",
    "Run.sh": "**Linux** · Choose **Run in Terminal** for `Run.sh` or run `sh Run.sh` from the project folder.",
}


def launcher_sections(options, page, titles, intro, steps):
    """Keep the main task visible and reserve the disclosure for optional commands."""
    setup = options["launcher"]
    if not isinstance(setup, dict) or setup.keys() - {"files", "sample", "task", "note"}:
        raise ValueError("Use files, sample, task or note in the launcher object.")
    names = setup.get("files", [])
    if (not isinstance(names, list) or any(not isinstance(n, str) or n not in PLATFORMS for n in names)
            or len(names) != len(set(names))):
        raise ValueError("List each available launcher once using Run.cmd or Run.sh.")
    title = clean("launcher.task", setup.get("task", "How to use it"))
    if intro:
        yield f"## {titles['overview']}\n\n{intro}"
    start = [page["needs"]]
    if names:
        start.append("\n".join("- " + PLATFORMS[name] for name in names))
    elif "sample" not in setup:
        start.append(steps)
    yield "## " + titles["start"] + "\n\n" + "\n\n".join(start)
    if "sample" in setup:
        yield "## Try the sample\n\n" + clean("launcher.sample", setup["sample"])
    if names or "sample" in setup:
        yield f"## {title}\n\n{steps}"
    yield "## " + titles["result"] + "\n\n" + page["result"]
    yield "## " + titles["limits"] + "\n\n" + page["limits"]
    if "commands" in options:
        blocks = ["<details>\n<summary>Advanced command-line usage</summary>"]
        if "note" in setup:
            blocks.append(clean("launcher.note", setup["note"]))
        blocks.extend(command_blocks(options["commands"]))
        yield "\n\n".join([*blocks, "</details>"])
    elif "note" in setup:
        raise ValueError("Supply commands with the launcher note.")
    if page.get("help"):
        yield "## " + titles["help"] + "\n\n" + page["help"]


def compose(page, options):
    titles = options.get("headings", {})
    if not isinstance(titles, dict) or titles.keys() - TITLES.keys():
        raise ValueError("Use overview, start, result, limits or help as keys in headings.")
    defaults = TITLES
    if "launcher" in options:
        defaults = TITLES | {"result": "What you get", "help": "Documentation"}
    titles = defaults | {key: clean("headings." + key, value) for key, value in titles.items()}
    features = entries("features", options["features"]) if "features" in options else []
    intro = overview(page, features)
    steps = numbered_steps(page["steps"])
    if "launcher" in options:
        sections = launcher_sections(options, page, titles, intro, steps)
        return "\n\n".join(["# " + page["name"], page["about"], *sections]) + "\n"
    start = [page["needs"], steps]
    if "commands" in options:
        start.extend(command_blocks(options["commands"]))
    sections = [("overview", intro), ("start", "\n\n".join(start)),
                ("result", page["result"]), ("limits", page["limits"]), ("help", page.get("help"))]
    parts = ["# " + page["name"], page["about"]]
    parts.extend(f"## {titles[key]}\n\n{text}" for key, text in sections if text)
    return "\n\n".join(parts) + "\n"


def review_copy(text):
    """Call attention to weak drafts without guessing claims or changing metadata."""
    opening = text.splitlines()[2]
    if re.match(r"(?i)^(explore .+ with this project\.|(?:a |an )?(?:powerful|innovative|cutting[- ]edge) )", opening):
        print("Review About. Name the input, action and observable result in the opening sentence.", file=sys.stderr)
    words = set(re.findall(r"\w+", opening.casefold()))
    for paragraph in text.split("\n\n")[2:]:
        if paragraph.startswith("## "):
            continue
        other = set(re.findall(r"\w+", paragraph.casefold()))
        if len(words) >= 5 and len(words & other) >= .75 * len(words | other):
            print("Review the overview. Replace repeated opening text with a distinct capability.", file=sys.stderr)
        break
