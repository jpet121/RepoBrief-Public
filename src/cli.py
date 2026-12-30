"""Create or verify a local preview. Review private evidence before sharing."""

import argparse
import json
import re
import sys
from pathlib import Path

from src.retention import REPORT, advanced, report as retention_report
from src.readme import clean, compose, entries, review_copy


def validated_fields(data, quick=False):
    if not isinstance(data, dict):
        raise ValueError("Use a JSON object like examples/ai-readable-copies/brief.json.")
    fields = ["name", "about", "keyword", "needs", "result", "limits"]
    launcher = "launcher" in data
    if launcher and quick:
        raise ValueError("Use full facts without --quick for the launcher layout.")
    if not quick:
        fields.append("value")
        if not launcher or "audience" in data or "problem" in data:
            fields.extend(("audience", "problem"))
    if not (quick or launcher) or "help" in data:
        fields.append("help")
    required = set(fields) | {"steps", "topics"}
    optional = {"features", "commands", "headings", "launcher"}
    missing = sorted(required - data.keys())
    extra = sorted(data.keys() - required - optional)
    problems = []
    if missing:
        problems.append("Add " + ", ".join(missing) + ".")
    if extra:
        problems.append("Remove unknown fields " + ", ".join(extra) + ".")
    if problems:
        raise ValueError(" ".join(problems))
    page = {key: clean(key, data[key]) for key in fields}
    for key in ("steps", "topics"):
        page[key] = entries(key, data[key])
    return page


def validate_topics(tags):
    if (
        len(tags) > 20
        or len(set(tags)) != len(tags)
        or any(not re.fullmatch("[a-z0-9][-a-z0-9]{0,49}", s) for s in tags)
    ):
        raise ValueError(
            "Use up to 20 unique lowercase topic slugs of 1 to 50 characters."
        )


def validate_about(page):
    desc = page["about"]
    if len(desc) > 160 or set(desc).intersection("[]<>*`"):
        raise ValueError("Write About in plain text within 160 characters.")
    if (
        len(re.findall(r"(?<!\w)" + re.escape(page["keyword"]) + r"(?!\w)", desc, re.I))
        != 1
    ):
        raise ValueError("Include the exact keyword once in About.")
    if "problem" in page and page["problem"].casefold() == page["value"].casefold():
        raise ValueError("Explain how the project solves the problem in value.")
    return desc


def render(data, quick=False):
    page = validated_fields(data, quick)
    tags = page.pop("topics")
    validate_topics(tags)
    desc = validate_about(page)
    return {
        "README.md": compose(page, data),
        "about.json": json.dumps(
            {"description": desc, "topics": tags}, ensure_ascii=False, indent=2
        )
        + "\n",
    }


def write_preview(folder, content):
    folder.mkdir()
    created = []
    try:
        for name, b in content.items():
            target = folder / name
            with target.open("xb") as stream:
                created.append(target)
                stream.write(b)
    except BaseException:
        for file in created:
            file.unlink(missing_ok=True)
        folder.rmdir()
        raise


def verify_preview(folder, content):
    if not folder.is_dir():
        raise ValueError(f"No preview folder at {folder}. Check the path or create one with --out.")
    found = {p.name for p in folder.iterdir()}
    if found != set(content):
        details = []
        for label, names in (("Missing", content.keys() - found), ("Unexpected", found - content.keys())):
            if names:
                details.append(label + " " + ", ".join(sorted(names)[:5]) + ".")
        raise ValueError("Preview file list changed. " + " ".join(details) +
                         " Use the original options or create a fresh preview with --out.")
    for name, expected in content.items():
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != expected:
            raise ValueError(f"{name} differs in {folder}. Keep this copy and use --out with a new folder to compare.")
    print("Verified", ", ".join(content), "in", folder)


def arguments():
    p = argparse.ArgumentParser(
        description=__doc__,
        epilog="Start with examples/ai-readable-copies/brief.json --out ../preview. "
               "Repeat with --check ../preview to verify. See docs/GUIDE.md for project facts.")
    p.add_argument("facts", type=Path, help="JSON project facts")
    p.add_argument("--repo", type=Path, help="Project folder for file planning and local keyword discovery")
    p.add_argument("--private-term", action="append", default=[], metavar="TEXT",
                   help="Mask a literal in retention.txt and reject it in other preview files")
    p.add_argument("--keep", action="append", default=[], metavar="SECTION",
                   help="Repeat to fold original README sections or labelled lines (9-10=Setup) into the draft")
    p.add_argument("--moves", type=Path, help="JSON source-to-destination overrides")
    p.add_argument("--stage", type=Path, help="Organize a new source copy with --check")
    p.add_argument("--quick", action="store_true",
                   help="With --repo, supply about, needs, steps, result and limits. Optional help and name (defaults to folder).")
    p.add_argument("--skill", type=Path, help="Prefer a cited assistant proposal and fall back to offline discovery")
    p.add_argument("--manual", action="store_true", help="Use the keyword and topics from your facts file")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--out", type=Path, help="Write a preview to a new folder")
    group.add_argument("--check", type=Path, help="Compare an existing preview with the same inputs")
    args = p.parse_args()
    return p, args


def validate_options(p, args):
    if args.private_term and (not args.repo or args.stage or not all(t.strip() for t in args.private_term)):
        p.error("Use nonempty --private-term with --repo for preview or verification only.")
    if args.stage and not (args.repo and args.check):
        p.error("Use --stage with --repo and --check.")
    if not args.repo:
        for option in ("quick", "skill", "manual", "moves", "keep"):
            if getattr(args, option):
                p.error(f"Use --{option} with --repo.")
    if args.skill and args.manual:
        p.error("Use --skill with --repo and without --manual.")
    for option, path in (("--out", args.out), ("--stage", args.stage)):
        if path and not path.parent.is_dir():
            p.error(f"Missing parent folder {path.parent}. Create it or choose an existing parent for {option}.")
    if args.stage and args.stage.resolve().is_relative_to(args.check.resolve()):
        p.error("Stage outside the private preview folder.")
    preview = args.out or args.check
    if args.repo and preview and preview.resolve().is_relative_to(args.repo.resolve()):
        p.error("Keep the private preview outside the source folder.")


def read_json(path):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate key {key!r} in {path}. Keep one value per key.")
            result[key] = value
        return result

    if not path.is_file():
        raise ValueError(f"Expected a JSON file at {path}. Check the path and filename.")
    try:
        data = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
    except RecursionError as exc:
        raise ValueError(f"JSON in {path} is nested too deeply. Check the brackets and use a flat facts or moves object.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path} at line {exc.lineno}, column {exc.colno}. {exc.msg}.") from exc
    except UnicodeError as exc:
        raise ValueError(f"Check the text encoding of {path}. Save it as UTF-8.") from exc

    if isinstance(data, list):
        raise ValueError(f"Use one JSON object in {path}. Keep arrays nested inside it.")
    if not isinstance(data, dict):
        raise ValueError(f"Use a JSON object in {path}. Check the example in docs/GUIDE.md.")
    return data


def render_project(args, facts, files):
    if args.skill:
        from src.skill import apply_skill
        try:
            candidate, proof = apply_skill(args.skill, args.repo, files, facts)
            return render(candidate, quick=args.quick), proof
        except (OSError, ValueError, RecursionError) as exc:
            print(f"Skill unavailable ({exc}). Using offline discovery.", file=sys.stderr)

    if args.manual:
        return render(facts, quick=args.quick), None
    from src.discover import enrich
    facts, proof = enrich(facts, args.repo, files)
    if args.skill:
        proof["engine"] = "offline"
    return render(facts, quick=args.quick), proof


def generate(args):
    facts = read_json(args.facts)
    if args.quick:
        facts.setdefault("name", args.repo.resolve().name)
    if not args.repo:
        return render(facts), None

    from src.layout import plan
    from src.publication import publication, readme_links

    moves = read_json(args.moves) if args.moves else None
    report = plan(args.repo, moves)
    docs, proof = render_project(args, facts, report["files"])
    from src.anchors import original_readme, preserve_sections
    source = original_readme(args.repo, report["files"])
    docs["README.md"] = advanced(source, docs["README.md"], args.keep)
    docs["README.md"] = preserve_sections(args.repo, report["files"], docs["README.md"], args.keep)
    docs["README.md"] = readme_links(docs["README.md"], report["files"], args.facts, args.repo)
    publication(report, docs["README.md"].encode())
    docs["layout.json"] = json.dumps(report, indent=2) + "\n"
    if not args.manual:
        docs["keywords.json"] = json.dumps(proof, indent=2) + "\n"
    if source:
        docs[REPORT] = retention_report(source, docs["README.md"])
    for term in args.private_term:
        pattern = re.compile(re.escape(term), re.I)
        if any(pattern.search(value) for name, value in docs.items() if name != REPORT):
            raise ValueError("Private term found in preview. Review facts, proposal and selected sections.")
        if REPORT in docs:
            docs[REPORT] = pattern.sub("[redacted]", docs[REPORT])
    return docs, report


def create_preview(folder, content):
    write_preview(folder, content)
    print(f"Created {folder} with " + ", ".join(content) + ".")
    if "keywords.json" in content:
        proof = json.loads(content["keywords.json"])
        if proof.get("review"):
            print("Check indirect citation evidence for " + ", ".join(proof["review"]) + ".")
        print(f"Review [{proof['primary']}] from {proof['source']} in keywords.json.")
    print("Open README.md and about.json in that folder. To verify, replace --out with --check and keep the same path and options.")


def run(args):
    docs, report = generate(args)
    review_copy(docs["README.md"])
    if report:
        from src.anchors import lost_links
        broken = lost_links(args.repo, report["files"], docs["README.md"])
        if broken:
            details = ", ".join(broken[:5])
            message = (f"{len(broken)} README links would break ({details}). "
                       "Keep the original section titles with headings or update the links.")
            if args.stage:
                raise ValueError(message)
            print("Review:", message, file=sys.stderr)
    if not (args.out or args.check):
        print(*docs.values(), sep="\n")
        return

    content = {name: text.encode("utf-8") for name, text in docs.items()}
    if args.out and REPORT in docs:
        print(docs[REPORT], flush=True)
    if args.out:
        create_preview(args.out, content)
        return

    verify_preview(args.check, content)
    if args.stage:
        from src.layout import stage
        stage(args.repo, args.stage, report, content["README.md"])
        print(f"Staged the project in {args.stage}. Review notices, links and tests before publishing.")


def main():
    # Redirected Windows consoles can use a legacy encoding. Keep files UTF-8.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    p, args = arguments()
    try:
        validate_options(p, args)
        run(args)
    except FileExistsError:
        option = "--stage" if args.stage else "--out"
        p.error(f"{args.stage or args.out} already exists. Choose a new folder for {option}.")
    except PermissionError as exc:
        p.error(f"Access denied for {exc.filename}. Check permissions and close files in use.")
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
