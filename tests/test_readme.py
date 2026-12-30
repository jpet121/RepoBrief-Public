"""Exercise the same formatting and publication safeguards across project types."""
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.anchors import lost_links, preserve_sections
from src.cli import render
from src.readme import review_copy

ROOT = Path(__file__).resolve().parents[1]
QUICK = dict(name="Row Match", keyword="CSV comparison", topics=["csv"],
             about="Use CSV comparison to find price changes.", needs="Python 3.11",
             steps=["Save both exports.", "Run `python compare.py old.csv new.csv`.", "Read the report."],
             result="Check the row count.", limits="Prices must be numeric.")
FULL = QUICK | dict(value="Keep the input files intact.", audience="For store managers.",
                    problem="The same row can move between exports.", help="See the store manual.")


class Drafts(unittest.TestCase):
    def test_repetition_and_commands_in_existing_facts(self):
        page = render(FULL | dict(value=FULL["about"]))["README.md"]
        self.assertEqual(page.count(FULL["about"]), 1)
        self.assertIn("   ```\n   python compare.py old.csv new.csv\n   ```", page)
        self.assertLess(page.index("compare.py"), page.index("3. Read the report."))
        self.assertNotIn("powershell", page)

    def test_copy_review(self):
        text = "A powerful CSV comparison for daily exports."
        files = render(FULL | dict(about=text, value="A powerful CSV comparison for daily exports today."))
        warnings = StringIO()
        with redirect_stderr(warnings):
            review_copy(files["README.md"])
        self.assertIn("Review About", warnings.getvalue())
        self.assertIn("Review the overview", warnings.getvalue())
        self.assertEqual(json.loads(files["about.json"])["description"], text)

    def test_gui_does_not_infer_commands(self):
        facts = QUICK | dict(name="Map viewer", keyword="map viewer", about="Open a map viewer.",
                             steps=["Click `Open map`.", "Choose a layer."], topics=["maps"])
        page = render(facts, quick=True)["README.md"]
        self.assertNotIn("```", page)
        self.assertNotIn("What it does", page)

    def test_command_lines_and_features(self):
        commands = [dict(label="Shell", language="sh", lines=["printf '```'", "  echo end"])]
        for quick, facts in ((True, QUICK), (False, FULL)):
            page = render(facts | dict(commands=commands, features=["Export TSV.", "Export TSV."],
                                        headings={"start": "First run"}), quick)["README.md"]
            self.assertEqual(page.count("- Export TSV."), 1)
            self.assertIn("## First run", page)
            self.assertIn("````sh\nprintf '```'\n  echo end\n````", page)

    def test_reject_invalid_optional_fields(self):
        for change in [dict(commands="run"), dict(features=[]), dict(headings={"typo": "Title"}),
                       dict(commands=[dict(label="CLI", language="sh", lines=["x\ny"])]),
                       dict(commands=[dict(label="CLI", language="sh```", lines=["cmd"])])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                render(FULL | change)

    def test_old_links_and_moved_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# App\n\n## Start here\n")
            (root / "guide.md").write_text(
                "[Start](README.md#start-here)\n\n`[inline](README.md#start-here)`\n"
                "\n```\n[example](README.md#start-here)\n```\n[site](https://example.org/README.md#start-here)")
            files = {"guide.md": "guide.md", "README.md": "README.md"}
            self.assertEqual(lost_links(root, files, "## Quick start"), ["guide.md:1 #start-here"])
            self.assertFalse(lost_links(root, files, "## Start here"))
            files["guide.md"] = "docs/guide.md"
            self.assertEqual(len(lost_links(root, files, "## Start here")), 1)

    def test_retain_linked_subtree_in_both_previews(self):
        import guided
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            block = "## Review\n\nKeep me.\n\n### Details\n\n```sh\n## Example\n```\n"
            (root / "README.md").write_text("# App\n" + block + "## Other\nPrivate draft")
            (root / "guide.md").write_text("[Go](README.md#review) [child](README.md#details) "
                                           "[again](README.md#review) `[fake](README.md#other)`")
            files = {"README.md": "README.md", "guide.md": "guide.md"}
            for text in (guided.preview(FULL, root, files)["README.md"].decode(),
                         preserve_sections(root, files, "# App\n\n## Review\nNew text.\n")):
                self.assertEqual(text.count("## Review"), 1)
                self.assertEqual(text.count("Keep me."), 1)
                self.assertIn("### Details\n\n```sh\n## Example\n```", text)
                self.assertNotIn("Private draft", text)
                self.assertEqual(preserve_sections(root, files, text), text)
                self.assertFalse(lost_links(root, files, text))

    def test_reference_and_html_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("## One\nFirst\n## Two\nSecond\n## Other\n")
            (root / "ref.md").write_text("[link][id]\n\n[id]: <README.md#one>\n")
            (root / "help.html").write_text('<a href="./README.md#two">Go</a>')
            files = {p.name: p.name for p in root.iterdir()}
            text = preserve_sections(root, files, "# App\n")
            self.assertIn("First", text)
            self.assertIn("Second", text)
            self.assertNotIn("Other", text)

    def test_check_before_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            root = home / "Project"
            (root / "docs").mkdir(parents=True)
            (root / "docs/help.md").write_text("[Go](../README.md#first-run)")
            (root / "README.md").write_text("## First run")
            facts = home / "input.json"
            args = [sys.executable, "-B", ROOT / "brief.py", facts, "--repo", root, "--manual"]
            for name, change in [("old", {}), ("new", {"headings": {"start": "First run"}})]:
                facts.write_text(json.dumps(FULL | change))
                preview = home / name
                proc = subprocess.run(args + ["--out", preview], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertNotIn("#first-run", proc.stderr)
                self.assertEqual((preview / "README.md").read_text().count("## First run"), 1)
                proc = subprocess.run(args + ["--check", preview, "--stage", home / ("ready-" + name)],
                                      capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertTrue((home / ("ready-" + name)).exists())
                self.assertEqual((root / "README.md").read_text(), "## First run")

    def test_launcher_layout_rejects_invalid_facts(self):
        for value in [True, {"files": "Run.cmd"}, {"files": ["Other.cmd"]}, {"sample": ""},
                      {"files": ["Run.sh", "Run.sh"]}, {"files": [{}]}, {"note": "No commands"}]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                render(FULL | {"launcher": value})
        with self.assertRaises(ValueError):
            render(QUICK | {"launcher": {}}, quick=True)


class AdaptiveCopy(unittest.TestCase):
    def test_platform_context_and_numbering(self):
        steps = ["On Linux, run `./go`. See [help](https://example.org). On macOS, open `Go.app`.",
                 "Run `python check.py`.", "Compare totals."]
        page = render(FULL | dict(steps=steps))["README.md"]
        self.assertIn("- **Linux** - Run `./go`. See [help](https://example.org).\n- **macOS** - Open `Go.app`.", page)
        self.assertIn("1. Run this command.", page)
        self.assertIn("2. Compare totals.", page)

    def test_no_platform_guessing(self):
        for step in ("On Windows, open the app.", "Check `echo 'On Linux, run it. On Windows, click.'`.",
                     "On Linux, run A. On Windows, run B. On Linux, run C."):
            self.assertIn("1. " + step, render(FULL | dict(steps=[step]))["README.md"])

    def test_overlapping_intro(self):
        about = "Enter a filename to run a CSV comparison."
        facts = FULL | dict(about=about, steps=["Enter your input filename."],
                            value=about + " Export TSV. Keep 2 rows.", features=["Keep 2 rows.", "Keep 3 rows."])
        files = render(facts)
        self.assertEqual(json.loads(files["about.json"])["description"], about)
        self.assertIn("Run a CSV comparison.\n\n## What it does\n\nExport TSV. Keep 2 rows.", files["README.md"])
        self.assertIn("- Keep 3 rows.", files["README.md"])
        self.assertIn(about, render(FULL | dict(about=about))["README.md"])

    def test_contextual_help(self):
        for help_text, title in (("If upload fails, retry.", "Troubleshooting"),
                                 ("Access requires a key.", "Requirements"),
                                 ("A key is required. Try again.", "Requirements and troubleshooting"),
                                 ("Explore more examples.", "Next steps")):
            facts = FULL | dict(help=help_text)
            self.assertIn("## " + title, render(facts)["README.md"])
            self.assertIn("## Support", render(facts | dict(headings={"help": "Support"}))["README.md"])
