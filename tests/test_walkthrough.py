"""Exercise the documented commands on a private, disposable example project."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Walkthrough(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.repo = self.home / "My Project"
        self.repo.mkdir()
        (self.repo / "package.json").write_text('{"description":"A document conversion tool"}')
        (self.repo / "main.py").write_text("def convert_document(): pass")
        (self.repo / "GUIDE.md").write_text("Convert a document locally.")
        (self.repo / ".env").write_text("private")
        self.sample = ROOT / "examples/ai-readable-copies/brief.json"
        self.full = json.loads(self.sample.read_bytes())
        self.facts = self.home / "project.json"
        self.guide = (ROOT / "docs/GUIDE.md").read_text(encoding="utf-8")

    def commands(self, text):
        for command in re.findall(r"^python3? -B brief\.py .+$", text, re.M):
            args = shlex.split(command)[3:]
            for i, value in enumerate(args):
                if value.startswith("-"):
                    continue
                if value == "examples/ai-readable-copies/brief.json":
                    args[i] = str(self.sample)
                    continue
                self.assertTrue(value.startswith("../"), command)
                path = self.home / value[3:]
                self.assertEqual(path.resolve().parent, self.home)
                args[i] = str(path)
            proc = subprocess.run([sys.executable, "-B", ROOT / "brief.py", *args],
                                  capture_output=True, text=True, cwd=self.home)
            self.assertEqual(proc.returncode, 0, command + proc.stderr)
            if "--check" in args:
                self.assertIn("Verified", proc.stdout)
            yield args

    def test_sample_commands(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```(?:sh|powershell)\n(.*?)```", text, re.S)
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0].replace("python ", "python3 "), blocks[1])
        self.assertEqual(len(list(self.commands(blocks[sys.platform != "win32"]))), 2)
        for name in ("README.md", "about.json"):
            self.assertEqual((self.home / "repobrief-preview" / name).read_bytes(),
                             (self.sample.parent / name).read_bytes())

    def route(self, heading, facts, count=2):
        self.facts.write_text(json.dumps(facts), encoding="utf-8")
        section = self.guide.split("## " + heading + "\n", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(len(list(self.commands(section))), count)

    def test_quick_and_manual(self):
        quick = json.loads(self.guide.split("```json\n", 1)[1].split("```", 1)[0])
        self.route("Quick preview", quick)
        self.route("Keep your own keywords", self.full, 4)
        for directory, count in (("manual", 2), ("reviewed", 3), ("short-preview", 4)):
            self.assertEqual(len(list((self.home / directory).iterdir())), count)

    def test_discovery_proposal_and_stage(self):
        facts = self.full.copy()
        for key in ("keyword", "topics"):
            del facts[key]
        facts["about"] = "Try {keyword}."
        self.route("Discover keywords", facts)
        proposal = {k: self.full[k] for k in ("keyword", "topics", "about")}
        proposal["evidence"] = [
            dict(path=n, line=1, quote=(self.repo / n).read_text())
            for n in ("main.py", "GUIDE.md")
        ]
        (self.home / "proposal.json").write_text(json.dumps(proposal))
        self.route("Use the assistant with offline fallback", facts)
        proof = json.loads((self.home / "ai-preview/keywords.json").read_bytes())
        self.assertEqual(proof["method"], "skill")
        self.route("Prepare the public folder", facts, 1)
        self.assertEqual((self.home / "ready/README.md").read_bytes(),
                         (self.home / "preview/README.md").read_bytes())
        self.assertTrue((self.home / "ready/docs/GUIDE.md").is_file())
        self.assertFalse((self.home / "ready/.env").exists())
        self.assertEqual((self.repo / ".env").read_text(), "private")
        self.assertFalse((self.repo / "README.md").exists())
