"""Preview a README and GitHub About."""
import argparse
from html import unescape
from discover import enrich, require
import json
import re
from pathlib import Path

FIELDS = "name keyword about audience problem value needs result limits help".split()


TOPIC = re.compile("[a-z0-9][a-z0-9-]{0,49}")
ABOUT = re.compile(r"[^\x60*<>\[\]]{1,160}")
PAGE = """# {name}

{about}

**Who it helps**

{audience}

## Why it matters

{problem}

{value}

## Quick start

{needs}

{steps}

**Expected result**

{result}

## Limits

{limits}

## Help

{help}
"""


def line(key, value):
    if not isinstance(value, str) or not value.strip() or value.splitlines() != [value]:
        raise ValueError(f"Supply one line for {key}.")
    require("\u2014" not in unescape(value), f"Remove the em dash from {key}.")
    return value.strip()


def render(data):
    require(isinstance(data, dict), "Use a JSON object.")
    extra = data.keys() - set(FIELDS + ["steps", "topics"])
    require(not extra, f"Unknown fields {sorted(extra)}")
    f = {k: line(k, data.get(k)) for k in FIELDS}
    for k in ("steps", "topics"):
        require(isinstance(data.get(k), list) and data[k], f"Supply a nonempty {k} list.")
    topics = [line("topic", t) for t in data["topics"]]
    require(len(set(topics)) == len(topics) <= 20, "Use up to 20 distinct topics.")
    for t in topics:
        require(TOPIC.fullmatch(t), f"Invalid topic: {t}")

    about = f["about"]
    require(ABOUT.fullmatch(about), "Use plain text up to 160 characters.")
    pattern = r"(?<!\w)" + re.escape(f["keyword"]) + r"(?!\w)"
    require(len(re.findall(pattern, about, re.I)) == 1, "Use the keyword once in About.")
    require(f["problem"].casefold() != f["value"].casefold(), "State a distinct benefit.")
    steps = "\n".join(f"{i}. {line('step', s)}" for i, s in enumerate(data["steps"], 1))
    page = PAGE.format(**f, steps=steps)
    meta = json.dumps(dict(description=about, topics=topics), indent=2, ensure_ascii=False)
    return {"README.md": page, "about.json": meta + "\n"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("facts", type=Path)
    cli.add_argument("--repo", type=Path, help="Scan local source")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--out", type=Path, help="New preview folder")
    modes.add_argument("--check", type=Path, help="Compare preview")
    args = cli.parse_args()
    try:
        facts = json.loads(args.facts.read_text(encoding="utf-8"))
        files = {}
        if args.repo:
            facts, report = enrich(facts, args.repo)
            files["keywords.json"] = json.dumps(report, indent=2) + "\n"
        files = render(facts) | files
        if args.check:
            for k, v in files.items():
                require((args.check / k).read_bytes() == v.encode(), f"Changed: {k}")
            print("Verified", ", ".join(files))
            return
        if not args.out:
            print(*files.values(), sep="\n")
            return
        args.out.mkdir()
        for name, content in files.items():
            with (args.out / name).open("xb") as f:
                f.write(content.encode())
    except (OSError, ValueError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
