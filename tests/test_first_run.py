"""User-visible outcomes for getting a preview and recovering from common mistakes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FirstRun(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.preview = self.home / "my preview"
        self.facts = self.home / "my project.json"
        self.sample = json.loads((ROOT / "examples/ai-readable-copies/brief.json").read_bytes())
        self.facts.write_text(json.dumps(self.sample), encoding="utf8")
        self.repo = self.home / "my repo"
        self.repo.mkdir()
        (self.repo / "entry.py").write_text("pass")

    def cli(self, *args, status=0):
        run = subprocess.run([sys.executable, "-B", ROOT / "brief.py", self.facts, *args],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, status, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        return run.stderr.split("error: ")[-1] if status else run.stdout

    def test_create_and_locate(self):
        msg = self.cli("--out", self.preview)
        for token in ("my preview", "README.md", "--check"):
            self.assertIn(token, msg)

    def test_check(self):
        self.cli("--out", self.preview)
        self.assertIn("Verified README.md, about.json", self.cli("--check", self.preview))

    def test_collision(self):
        self.preview.mkdir()
        msg = self.cli("--out", self.preview, status=2)
        self.assertIn("my preview", msg)
        self.assertIn("--out", msg)

    def test_invalid_json(self):
        self.facts.write_text('{\n"name":}')
        msg = self.cli("--out", self.preview, status=2)
        self.assertIn(self.facts.name, msg)
        self.assertIn("line 2", msg)

    def test_missing_field(self):
        del self.sample["audience"]
        self.facts.write_text(json.dumps(self.sample))
        self.assertIn("audience", self.cli("--out", self.preview, status=2))

    def test_missing_preview(self):
        msg = self.cli("--check", self.preview, status=2)
        self.assertIn("--out", msg)
        self.assertIn("my preview", msg)

    def test_unexpected_file(self):
        self.cli("--out", self.preview)
        (self.preview / "scratch.txt").write_text("my notes")
        msg = self.cli("--check", self.preview, status=2)
        self.assertIn("scratch.txt", msg)
        self.assertEqual((self.preview / "scratch.txt").read_text(), "my notes")

    def test_no_task_recovery(self):
        args = ("--repo", self.repo, "--out", self.preview)
        self.assertIn("--manual", self.cli(*args, status=2))
        self.cli(*args, "--manual")
        self.assertTrue((self.preview / "layout.json").is_file())

    def test_auto_review(self):
        (self.repo / "package.json").write_text('{"description":"A thermal image viewer"}')
        msg = self.cli("--repo", self.repo, "--out", self.preview)
        self.assertIn("thermal image viewer", msg)
        self.assertIn("keywords.json", msg)

    def test_stage(self):
        args = ("--repo", self.repo, "--manual")
        self.cli(*args, "--out", self.preview)
        dest = self.home / "ready copy"
        msg = self.cli(*args, "--check", self.preview, "--stage", dest)
        self.assertIn(dest.name, msg)
        self.assertEqual((dest / "README.md").read_bytes(), (self.preview / "README.md").read_bytes())

    def quick_facts(self):
        data = {k: self.sample[k] for k in ("about", "needs", "steps", "result", "limits")}
        data["about"] = "Use {keyword} to inspect a scan."
        self.facts.write_text(json.dumps(data))
        (self.repo / "package.json").write_text('{"description":"A thermal image viewer"}')
        return data

    def test_five_facts(self):
        self.quick_facts()
        args = ("--repo", self.repo, "--quick")
        self.cli(*args, "--out", self.preview)
        self.cli(*args, "--check", self.preview)
        page = (self.preview / "README.md").read_text(encoding="utf8")
        self.assertTrue(page.startswith("# my repo\n\nUse thermal image viewer"))
        self.assertIn(self.sample["result"], page)
        self.assertNotIn("## Next steps", page)
        self.assertNotIn("## What it does", page)
        self.assertNotIn("{keyword}", page)

    def test_quick_manual_and_help(self):
        data = self.quick_facts()
        for key in ("name", "keyword", "topics", "about", "help"):
            data[key] = self.sample[key]
        self.facts.write_text(json.dumps(data))
        args = ("--repo", self.repo, "--quick", "--manual")
        self.cli(*args, "--out", self.preview)
        self.cli(*args, "--check", self.preview)
        page = (self.preview / "README.md").read_text(encoding="utf8")
        self.assertIn("## Next steps\n\n" + data["help"], page)
        self.assertTrue(page.startswith("# " + data["name"]))

    def test_quick_guardrails(self):
        data = self.quick_facts()
        self.assertIn("--repo", self.cli("--quick", status=2))
        del data["limits"]
        self.facts.write_text(json.dumps(data))
        self.assertIn("limits", self.cli("--quick", "--repo", self.repo, status=2))
        self.assertIn("Enter name and about", self.cli("--repo", self.repo, status=2))
