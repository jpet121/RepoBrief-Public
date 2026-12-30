"""Interactive local README preview for the Windows and Linux launchers."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

APP = Path(__file__).resolve().parent
# The launchers use isolated Python. Only the installed application supplies imports.
sys.path.insert(0, str(APP))

from src.retention import REPORT, advanced, report
from src.anchors import original_readme, lost_links, preserve_sections
from src.cli import read_json, render, validate_about, validate_topics, verify_preview, write_preview
from src.discover import enrich
from src.layout import plan
from src.readme import PLATFORMS, clean, review_copy


def ask(label, default=""):
    text = input(label + (f" [{default}]" if default else "") + " > ").strip()
    if text.lower() == "/quit":
        raise EOFError
    return text or default


def field(label, default=""):
    while True:
        try:
            return clean(label, ask(label, default))
        except ValueError as exc:
            print(exc)


def browse():
    if sys.platform.startswith("linux") and shutil.which("zenity") and (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        result = subprocess.run(["zenity", "--file-selection", "--directory",
                                 "--title=Choose your project folder"], capture_output=True, text=True)
        if not result.returncode:
            return result.stdout.rstrip("\n")
        if result.returncode == 1:
            return ""
    try:
        import tkinter
        from tkinter import filedialog
    except ImportError:
        return None
    try:
        window = tkinter.Tk()
        window.withdraw()
        try:
            return filedialog.askdirectory(parent=window, title="Choose your project folder")
        finally:
            window.destroy()
    except tkinter.TclError:
        return None


def folder(label, sample=False):
    while True:
        value = ask(label)
        if not value and sample:
            return None
        if value.lower() == "/browse":
            value = browse()
            if value is None:
                print("No folder picker available. Paste the folder path instead.")
        if not value:
            continue
        path = project_path(value)
        if path is not None:
            return path
        print("Choose an existing project folder, not a file or a drive root.")


def project_path(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    try:
        path = Path(value).expanduser().resolve()
        if os.name == "posix" and not path.exists() and "\\ " in value:
            path = Path(value.replace("\\ ", " ")).expanduser().resolve()
        if path.is_dir() and path.parent != path:
            return path
    except (OSError, ValueError, RuntimeError):
        return None


def suggestions(root):
    print("Looking for the main task in your project...")
    try:
        files = plan(root)["files"]
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Project scan unavailable ({exc}). You can still enter the details yourself.")
        return {}, {}
    try:
        page, proof = enrich({"name": root.name, "about": "{keyword}"}, root, files)
    except (OSError, ValueError, RecursionError):
        print("No clear suggestion. Describe the task in your own words.")
        return {}, files
    print(f"Suggested phrase: {page['keyword']}  ({proof['source']})")
    return page, files


def description(suggestion):
    print("Write one plain sentence about what the user can do. Up to 160 characters.")
    while True:
        text = field("About")
        if len(text) > 160 or set(text).intersection("[]<>*`"):
            print("Use plain text without Markdown, up to 160 characters.")
            continue
        phrase = suggestion
        while True:
            try:
                if not phrase:
                    raise ValueError
                validate_about({"about": text, "keyword": phrase})
                return text, phrase
            except ValueError:
                print("Choose a word or phrase that appears once in your sentence.")
                phrase = ask("Phrase (Enter to rewrite the sentence)")
                if not phrase:
                    break


def topics(default):
    while True:
        text = ask("Topics, separated by commas", ", ".join(default))
        values = [re.sub(r"\s+", "-", item.lower().strip()) for item in text.split(",") if item.strip()]
        try:
            validate_topics(values)
            if values:
                return values
        except ValueError as exc:
            print(exc)
        print("Try a short list like csv, reports, windows.")


def steps():
    print("Enter one instruction at a time. Press Enter on an empty line to finish.")
    result = [field("Step 1")]
    while True:
        text = ask(f"Step {len(result) + 1}")
        if not text:
            return result
        try:
            result.append(clean("step", text))
        except ValueError as exc:
            print(exc)


def optional(label):
    while True:
        text = ask(label)
        try:
            return clean(label, text) if text else ""
        except ValueError as exc:
            print(exc)


def set_optional(data, key, label):
    text = optional(label + " (blank removes it)")
    if text:
        data[key] = text
    else:
        data.pop(key, None)


def edit_commands(page):
    print("Optional commands are collapsed on GitHub. Enter one per line, then a blank line.")
    blocks = []
    for label, language in (("Windows PowerShell", "powershell"), ("Linux", "sh")):
        lines = []
        while line := optional(f"{label} command {len(lines) + 1}"):
            lines.append(line)
        if lines:
            blocks.append(dict(label=label, language=language, lines=lines))
    if blocks:
        page["commands"] = blocks
        set_optional(page["launcher"], "note", "Instructions for these commands")
    else:
        page.pop("commands", None)
        page["launcher"].pop("note", None)


DOCS = {
    "docs/RUNNERS.md": "Launcher help",
    "docs/GUIDE.md": "Project guide",
    "docs/REVIEW.md": "Review before sharing",
    "docs/SETUP.md": "Setup",
    "docs/USAGE.md": "Usage",
    "docs/index.md": "Documentation",
}


def edit_audience(page):
    audience = optional("Who is this for? (blank removes both lines)")
    if audience:
        problem = field("What problem does it solve?")
        while problem.casefold() == page["value"].casefold():
            problem = field("Describe the problem without repeating the benefit.")
        page.update(audience=audience, problem=problem)
    else:
        page.pop("audience", None)
        page.pop("problem", None)


def extras(page, files):
    setup = page["launcher"]
    print("Optional details. Press Enter to return to your draft.")
    print("1 Sample   2 Documentation   3 Advanced commands   4 Launchers")
    choice = ask("5 Task heading   6 Audience and problem")
    if choice == "1":
        set_optional(setup, "sample", "How can someone try a sample?")
    elif choice == "2":
        set_optional(page, "help", "Documentation or support links")
    elif choice == "3":
        edit_commands(page)
    elif choice == "4":
        setup["files"] = [
            n for n in PLATFORMS if n in files and ask(f"Include {n}? y/n", "y").lower() in ("yes", "y")
        ]
        if not setup["files"]:
            print("Include any required launch instructions in Steps.")
    elif choice == "5":
        if setup["files"] or "sample" in setup:
            set_optional(setup, "task", "Heading for the steps")
        else:
            print("The steps appear under Quick start for this project.")
    elif choice == "6":
        edit_audience(page)
    elif choice:
        print("Choose 1 to 6 next time.")


def collect(root, suggested, files):
    page = {"name": field("Project name", root.name)}
    page["about"], page["keyword"] = description(suggested.get("keyword"))
    page["topics"] = topics(suggested.get("topics", []))
    page["value"] = field("What can users accomplish? Give a concrete benefit beyond the About line.")
    names = [name for name in PLATFORMS if name in files]
    page["launcher"] = {"files": names}
    links = [f"[{label}]({path})" for path, label in DOCS.items() if path in files]
    if links:
        page["help"] = " · ".join(links)
    if names:
        print("Quick start includes " + " and ".join(names) + ". Describe what to do after opening the app.")
    page["needs"] = field("What do users need before starting?")
    page["steps"] = steps()
    page["result"] = field("What should they see when it works?")
    page["limits"] = field("Any known limitations?", "No limitations documented yet.")
    return page


def preview(page, root=None, files=None, keep=()):
    docs = render(page)
    source = original_readme(root, files) if files else ""
    docs["README.md"] = advanced(source, docs["README.md"], keep)
    if files:
        docs["README.md"] = preserve_sections(root, files, docs["README.md"], keep)
    about = json.loads(docs["about.json"])
    copy = "GitHub About\n" + about["description"] + "\n\nTopics\n" + ", ".join(about["topics"]) + "\n"
    content = {"README.md": docs["README.md"].encode(), "GitHub.txt": copy.encode()}
    if source:
        content[REPORT] = report(source, docs["README.md"]).encode()
    return content


def review(page, root, files):
    keep = []
    while True:
        draft = preview(page, root, files, keep)
        readme = draft["README.md"].decode()
        print("\n--- README preview ---\n" + readme)
        print("Topics: " + ", ".join(page["topics"]))
        review_copy(readme)
        if files:
            links = lost_links(root, files, readme)
            if links:
                print("Before replacing the README, repair links in " + ", ".join(links[:5]))
        if REPORT in draft:
            print(draft[REPORT].decode())
            print("K Keep a section or lines in a collapsible block. U Undo last selection.")
            if keep:
                print("Selected:", ", ".join(keep))
        print("Enter to save, or edit a number. Type /quit to cancel.")
        print("1 Name   2 About   3 Topics   4 Requirements   5 Steps   6 Result   7 Limits")
        choice = ask("8 Benefit   9 More options (sample, docs, commands and launchers)")
        if not choice:
            return draft
        if REPORT in draft and choice.lower() == "k":
            spec = ask("Section key or first-last=Title (example 9-10=Setup)")
            try:
                advanced(original_readme(root, files), "", [*keep, spec])
            except ValueError as exc:
                print(exc)
            else:
                keep.append(spec)
        elif REPORT in draft and choice.lower() == "u":
            if keep:
                keep.pop()
        else:
            edit_answer(choice, page, files)


def edit_answer(choice, page, files):
    if choice == "2":
        page["about"], page["keyword"] = description(page["keyword"])
    elif choice == "3":
        page["topics"] = topics(page["topics"])
    elif choice == "5":
        page["steps"] = steps()
    elif choice == "9":
        extras(page, files)
    elif key := {"1": "name", "4": "needs", "6": "result", "7": "limits", "8": "value"}.get(choice):
        replacement = field(key.capitalize(), page[key])
        if key == "value" and replacement.casefold() == page.get("problem", "").casefold():
            print("Keep the benefit distinct from the problem.")
        else:
            page[key] = replacement
    else:
        print("Choose 1 to 9, or press Enter to save.")


def save(root, page, sample, content=None):
    parent = root.parent
    stem = "RepoBrief sample" if sample else root.name[:64] + " - RepoBrief"
    content = content or preview(page)
    while True:
        if parent.is_relative_to(root) or parent.is_relative_to(APP):
            print("Keep the preview outside the project and RepoBrief.")
        else:
            try:
                target = write_new_folder(parent, stem, content)
            except OSError as exc:
                print(f"Cannot save there ({exc}). Choose a writable folder.")
            else:
                verify_preview(target, content)
                return target
        parent = folder("Where should the preview folder go? Paste a path or type /browse")


def write_new_folder(parent, stem, content):
    number = 1
    while True:
        target = parent / (stem if number == 1 else f"{stem} ({number})")
        try:
            write_preview(target, content)
            return target
        except FileExistsError:
            number += 1


def main():
    print("\nRepoBrief  |  Local README and GitHub details")
    print("Nothing is uploaded or overwritten. Type /quit at any prompt to cancel.")
    print("Paste a project folder, type /browse to choose one, or press Enter for a sample.")
    root = folder("Project folder", sample=True)
    sample = root is None
    draft = None
    if sample:
        root = APP
        page = read_json(APP / "examples/ai-readable-copies/brief.json")
        print("Creating the AI-Readable Copies sample...")
    else:
        suggested, files = suggestions(root)
        page = collect(root, suggested, files)
        draft = review(page, root, files)
    path = save(root, page, sample, draft)
    print("\nReady. Open README.md for the draft and GitHub.txt for the description and topics.")
    print(path)
    if sys.stdin.isatty() and input("Open the folder now? [Y/n] ").strip().lower() in ("", "y", "yes"):
        try:
            if os.name == "nt":
                os.startfile(path)
            else:
                subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            print("Open the folder above in your file manager.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nClosed.")
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Could not finish. {exc}", file=sys.stderr)
        sys.exit(2)
