"""Run the actual platform launcher with scripted answers, without opening a desktop."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import guided

ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.home = Path(work.name).resolve()
        self.app = self.home / "App & examples"
        self.app.mkdir()
        for name in ("src", "examples"):
            shutil.copytree(ROOT / name, self.app / name)
        for name in ("guided.py", "Run.cmd", "Run.sh"):
            shutil.copy2(ROOT / name, self.app / name)
        self.target = self.home / "My Résumé & tools"
        self.target.mkdir()
        (self.target / "README.md").write_text("# Keep me")
        (self.target / "entry.py").write_text("raise RuntimeError('must never run')")
        self.out = self.home / (self.target.name + " - RepoBrief")

    def launch(self, *answers):
        original = (self.target / "README.md").read_bytes()
        if os.name == "nt":
            cmd = [os.environ["COMSPEC"], "/d", "/c", "Run.cmd"]
            cwd = self.app
        else:
            cmd = [str(self.app / "Run.sh")]
            if not os.access(cmd[0], os.X_OK):
                cmd.insert(0, "sh")
            cwd = self.home
        env = dict(os.environ)
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
        result = subprocess.run(cmd, cwd=cwd, input=("\n".join(answers) + "\n").encode(),
                                capture_output=True, timeout=45, env=env)
        text = (result.stdout + result.stderr).decode(errors="replace")
        self.assertEqual(result.returncode, 0, text)
        self.assertNotIn("Traceback", text)
        self.assertEqual((self.target / "README.md").read_bytes(), original)
        return text

    def test_sample_and_repeat(self):
        for suffix in ("", " (2)"):
            self.assertIn("Verified README.md, GitHub.txt", self.launch(""))
            dest = self.home / ("RepoBrief sample" + suffix)
            self.assertEqual((dest / "README.md").read_bytes(),
                             (self.app / "examples/ai-readable-copies/README.md").read_bytes())
            self.assertEqual({p.name for p in dest.iterdir()}, {"README.md", "GitHub.txt"})

    def test_suggestion_review_and_save(self):
        (self.target / "package.json").write_text('{"description":"A thermal image viewer"}')
        message = self.launch('"' + str(self.target) + '"', "", "Open a thermal image viewer.", "",
                              "Inspect a scan before exporting.", "A camera", "Open an image.", "Check its scale.", "", "Read the label.",
                              "", "6", "Find the temperature.", "")
        self.assertIn("Suggested phrase: thermal image viewer", message)
        page = (self.out / "README.md").read_text(encoding="utf-8")
        self.assertIn("# My Résumé & tools", page)
        self.assertIn("2. Check its scale.", page)
        self.assertIn("Find the temperature.", page)
        self.assertNotIn("Read the label.", page)
        self.assertIn("thermal-image-viewer", (self.out / "GitHub.txt").read_text(encoding="utf-8"))

    def test_manual_when_no_suggestion(self):
        message = self.launch(str(self.home / "missing"), str(self.target), "Reports",
                              "Read a report.", "report", "!", "Reports, File tools",
                              "View one row per client.", "A file", "Open the file.", "", "A table", "PDF only", "")
        self.assertIn("existing project folder", message)
        self.assertIn("No clear suggestion", message)
        self.assertIn("reports, file-tools", (self.out / "GitHub.txt").read_text())

    def test_keep_and_undo(self):
        (self.target / "README.md").write_text("# Tool\n## Options\nKeep this.\n")
        message = self.launch(str(self.target), "Reports", "Read a report.", "report", "reports",
                              "Review the totals.", "A file", "Open it.", "", "A table", "",
                              "k", "options", "u", "k", "3-3=Settings", "")
        self.assertIn("Omitted", message)
        self.assertIn("Retained", (self.out / "retention.txt").read_text(encoding="utf-8"))
        page = (self.out / "README.md").read_text(encoding="utf-8")
        self.assertIn("<summary>Settings</summary>", page)
        self.assertNotIn("## Options", page)

    def test_cancel_review(self):
        self.launch(str(self.target), "Reports", "Read a report.", "report", "reports",
                    "Review the totals.", "A file", "Open it.", "", "A table", "", "/quit")
        self.assertFalse(self.out.exists())

    def test_folder_picker_fallback(self):
        with patch.object(guided, "browse", side_effect=[None, ""]), \
                patch("builtins.input", side_effect=["/browse", "/browse", str(self.target)]):
            self.assertEqual(guided.folder("Choose"), self.target.resolve())

    def test_readonly_parent_and_unsafe_alternative(self):
        sample = guided.read_json(self.app / "examples/ai-readable-copies/brief.json")
        other = self.home / "output"
        other.mkdir()
        with patch.object(guided, "write_preview", side_effect=[PermissionError(), None]) as write, \
                patch.object(guided, "verify_preview"), \
                patch("builtins.input", side_effect=[str(self.app), str(other)]):
            self.assertEqual(guided.save(self.app, sample, True), other / "RepoBrief sample")
            self.assertEqual(write.call_count, 2)

    def test_full_default_without_launchers(self):
        self.launch(str(self.target), "Reports", "Read a report.", "report", "reports",
                    "Compare totals by month.", "A file", "Open it.", "", "A table", "", "")
        page = (self.out / "README.md").read_text()
        self.assertIn("## What it does\n\nCompare totals by month.", page)
        self.assertIn("## Quick start\n\nA file\n\n1. Open it.", page)
        self.assertIn("## What you get\n\nA table", page)
        self.assertIn("## Limitations", page)
        for token in ("Run.cmd", "Run.sh", "Try the sample", "<details>", "## Documentation"):
            self.assertNotIn(token, page)

    def test_launcher_and_advanced_commands(self):
        (self.target / "Run.sh").write_text("exit 123")
        (self.target / "docs").mkdir()
        (self.target / "docs/GUIDE.md").write_text("Instructions")
        self.launch(str(self.target), "Reports", "Read a report.", "report", "reports",
                    "See monthly costs.", "A file", "Open it.", "", "A table", "",
                    "9", "1", "Try the included CSV.", "9", "5", "View costs",
                    "9", "3", "", "report --help", "", "For experienced users.", "")
        page = (self.out / "README.md").read_text(encoding="utf8")
        items = ["## What it does", "## Quick start", "Run.sh", "## Try the sample",
                 "## View costs", "## What you get", "## Limitations", "<details>",
                 "<summary>Advanced command-line usage</summary>", "report --help",
                 "</details>", "## Documentation", "(docs/GUIDE.md)"]
        self.assertEqual([page.index(i) for i in items], sorted(page.index(i) for i in items))
        self.assertNotIn("Run.cmd", page)
        self.assertNotIn("PowerShell", page)
        self.assertEqual(page.count("report --help"), 1)
