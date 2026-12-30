"""Recovery steps must leave user inputs and earlier previews intact."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from src.cli import write_preview
from src.layout import plan

ROOT = Path(__file__).resolve().parents[1]


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.facts = self.home / "our facts.json"
        self.sample = (ROOT / "examples/ai-readable-copies/brief.json").read_bytes()
        self.facts.write_bytes(self.sample)
        self.repo = self.home / "Project A"
        self.repo.mkdir()
        (self.repo / "main.py").write_text("pass")
        self.out = self.home / "new preview"

    def failure(self, *options):
        args = [sys.executable, "-B", ROOT / "brief.py", self.facts, *options, "--out", self.out]
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(self.out.exists())
        return result.stderr.split("error: ")[-1]

    def test_missing_or_directory_input(self):
        self.facts.unlink()
        self.assertIn(self.facts.name, self.failure())
        self.facts.mkdir()
        self.assertIn("JSON file", self.failure())

    def test_missing_parent(self):
        self.out = self.home / "absent" / "preview"
        message = self.failure()
        self.assertIn("parent", message)
        self.assertIn("absent", message)

    def test_invalid_input(self):
        for raw, message in [(b"[" * 10000 + b"]" * 10000, "nested"),
                             (b'{"name":"a","name":"b"}', "Duplicate"),
                             (b'{"x":{"a":0,"a":1}}', "Duplicate"),
                             (b"\xff", "UTF-8")]:
            with self.subTest(message=message):
                self.facts.write_bytes(raw)
                self.assertIn(message, self.failure())
                self.assertEqual(self.facts.read_bytes(), raw)

    def test_move_overrides(self):
        moves = self.home / "private moves.json"
        for raw, hint in [('null', 'object'), ('{"no.py":"other.py"}', 'no.py'),
                          ('{"main.py":"a","main.py":"b"}', 'Duplicate')]:
            with self.subTest(raw=raw):
                moves.write_text(raw)
                self.assertIn(hint, self.failure("--repo", self.repo, "--manual", "--moves", moves))
                self.assertEqual((self.repo / "main.py").read_text(), "pass")

    def test_locate_bad_entry(self):
        for steps, hint in [(["run", " "], "entry 2"), ("run", "array"), (["\ud800"], "Unicode")]:
            self.facts.write_text(json.dumps(json.loads(self.sample) | {"steps": steps}))
            self.assertIn(hint, self.failure())

    def test_partial_write_cleanup(self):
        with self.assertRaises(OSError):
            write_preview(self.out, {"first": b"ok", "absent/second": b"more"})
        self.assertFalse(self.out.exists())
        self.assertEqual(self.facts.read_bytes(), self.sample)

    def test_git_unavailable(self):
        (self.repo / ".git").mkdir()
        with patch("src.layout.shutil.which", return_value=None):
            with self.assertRaisesRegex(ValueError, "Git.*PATH"):
                plan(self.repo)
