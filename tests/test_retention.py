import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.retention import advanced, compare, report


class RetentionTests(unittest.TestCase):
    def test_match_once_and_show_changed_numbers(self):
        old = "Keep this. Keep this.\nWait for 15 minutes.\n"
        new = "Keep this.\nWait for 30 minutes.\nOpen settings."
        groups = compare(old, new)
        self.assertEqual([len(v) for v in groups.values()], [1, 1, 1, 1])
        self.assertIn("30 minutes", groups["Rewritten"][0])
        self.assertIn("15 minutes", groups["Rewritten"][0])

    def test_subtree_fences_and_ranges(self):
        old = "# X\nIntro\n## Setup\n~~~\n## fake\n~~~\n### CLI\nRun.\n## Other\nSkip."
        draft = advanced(old, "# New\n", ["setup", "2-2=A & B"])
        self.assertEqual(draft.count("<details>"), 2)
        self.assertIn("A &amp; B", draft)
        self.assertIn("### CLI", draft)
        self.assertNotIn("Skip.", draft)
        self.assertIn("L5  ## fake", report(old, draft))
        for bad in [["setup", "cli"], ["fake"], ["0-3=X"], ["3-11=X"], ["2-1=X"]]:
            with self.assertRaises(ValueError):
                advanced(old, "", bad)

    def test_duplicate_heading_and_nested_details(self):
        old = "## Setup\nFirst\n## Setup\nSecond\n"
        self.assertNotIn("First", advanced(old, "", ["setup-1"]))
        with self.assertRaises(ValueError):
            advanced("## Setup\n<details>\n</details>", "", ["setup"])

    def test_cli_report_verified_and_private(self):
        app = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            src = root / "README.md"
            src.write_text("# Tool\nPrivate note. →\n## Settings\nKeep me.\n", encoding="utf-8")
            (root / "help.md").write_text("[Settings](README.md#settings)")
            dest, stage = Path(tmp) / "preview", Path(tmp) / "stage"
            cmd = [sys.executable, "-B", "brief.py", "examples/ai-readable-copies/brief.json",
                   "--repo", root, "--manual", "--keep", "settings"]
            def run(*args):
                return subprocess.run([*cmd, *args], cwd=app, capture_output=True, env=dict(os.environ, PYTHONIOENCODING="ascii"))
            protected = tmp + "/protected"
            self.assertEqual(run("--private-term", "private NOTE", "--out", protected).returncode, 0)
            self.assertNotIn(b"Private note", (Path(protected) / "retention.txt").read_bytes())
            self.assertNotEqual(run("--private-term", "keep me", "--out", dest).returncode, 0)
            self.assertFalse(dest.exists())
            result = run("--out", dest)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"Omitted", result.stdout)
            self.assertIn("→", (dest / "retention.txt").read_text(encoding="utf-8"))
            self.assertEqual(run("--check", dest, "--stage", stage).returncode, 0)
            self.assertFalse((stage / "retention.txt").exists())
            page = (stage / "README.md").read_bytes()
            self.assertEqual(page.count(b"Keep me."), 1)
            self.assertNotIn(b"Private note.", page)
            self.assertIn("Private note.", src.read_text(encoding="utf-8"))
            (dest / "retention.txt").write_text("changed")
            self.assertNotEqual(run("--check", dest).returncode, 0)

    def test_remove_complete_guidance_only(self):
        old = "## Help\nWait 15 minutes. Keep notes.\nWait 30 minutes.\nRun `test -B`.\n"
        draft = advanced(old, "Wait 15 minutes. Run `test -b`.\n", ["help"])
        self.assertEqual(draft.count("Wait 15 minutes."), 1)
        for text in ("Wait 30 minutes.", "Keep notes.", "test -b", "test -B", 'id="help"'):
            self.assertIn(text, draft)
        self.assertNotIn("## Help", draft)

    def test_platform_and_code(self):
        old = ("## Modes\n- **Windows** — Open it. Keep a backup.\n"
               "- **Linux** — Open it.\n~~~\nOpen it.\n~~~\n")
        draft = advanced(old, "On Windows, open it.\n", ["modes"])
        self.assertIn("**Windows** — Keep a backup.", draft)
        self.assertIn("**Linux** — Open it.", draft)
        self.assertIn("~~~\nOpen it.\n~~~", draft)

    def test_no_empty_panels(self):
        old = "## First\nRead it. Save it.\n## Second\nRead it.\n"
        draft = advanced(old, "Save it.\n", ["first", "second"])
        self.assertEqual(draft.count("<details>"), 1)
        self.assertEqual(draft.count("Read it."), 1)
        self.assertEqual(draft.count("Save it."), 1)
