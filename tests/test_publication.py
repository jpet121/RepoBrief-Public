import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.layout import plan

ROOT = Path(__file__).resolve().parents[1]


class PublicCopy(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        base = Path(workspace.name)
        self.src = base / "project"
        self.src.mkdir()
        self.out = base / "preview"
        self.ready = base / "ready"
        self.facts = base / "facts.json"
        data = json.loads((ROOT / "examples/ai-readable-copies/brief.json").read_bytes())
        data["help"] = "See the [guide](GUIDE.md#start)."
        self.facts.write_text(json.dumps(data))
        self.write("GUIDE.md", "# Start")
        self.write("test_app.py", "import unittest\nclass Test(unittest.TestCase):\n    def test_ok(self): pass")

    def write(self, name, text):
        (self.src / name).write_bytes(text.encode())

    def publish(self, manual=True):
        cmd = [sys.executable, "-B", ROOT / "brief.py", self.facts, "--repo", self.src]
        if manual:
            cmd.append("--manual")
        subprocess.run(cmd + ["--out", self.out], check=True, capture_output=True)
        subprocess.run(cmd + ["--check", self.out, "--stage", self.ready],
                       check=True, capture_output=True)

    def test_flat_application(self):
        self.write("README.md", "Keep the original")
        self.write("main.py", '# café\r\nimport os, helper as h\r\nprint(h.answer())\r\n')
        self.write("helper.py", "from values import number\n\ndef answer(): return number\n")
        self.write("values.py", "number = 42\n")
        self.write("test_app.py", "import unittest\nimport helper\nclass Check(unittest.TestCase):\n"
                   "    def test_answer(self): self.assertEqual(helper.answer(), 42)\n")
        self.write("sample.csv", "Order\n123")
        self.write("LICENSE", "Notice")
        self.publish()
        for name in ("src/helper.py", "src/values.py", "src/__init__.py", "tests/test_app.py",
                     "tests/__init__.py", "examples/sample.csv", "docs/GUIDE.md", "LICENSE"):
            self.assertTrue((self.ready / name).is_file(), name)
        page = (self.ready / "README.md").read_bytes()
        self.assertEqual(page, (self.out / "README.md").read_bytes())
        self.assertIn(b"(docs/GUIDE.md#start)", page)
        self.assertEqual([s for s in page.decode().splitlines() if s.startswith("## ")],
                         ["## What it does", "## Quick start", "## Check the result", "## Limitations", "## Next steps"])
        self.assertEqual((self.src / "README.md").read_text(), "Keep the original")
        self.assertTrue((self.src / "helper.py").exists())
        self.assertFalse((self.ready / "layout.json").exists())
        self.assertEqual(subprocess.check_output([sys.executable, "-B", "main.py"],
                                                 cwd=self.ready).strip(), b"42")
        result = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover"],
                                cwd=self.ready, capture_output=True, check=True)
        self.assertIn(b"Ran 1 test", result.stderr)

    def test_discovery_without_readme(self):
        self.write("GUIDE.md", "Compare workloads. Verify performance gains.")
        self.facts.write_text(self.facts.read_text().replace("document conversion", "{keyword}"))
        self.publish(manual=False)
        page = (self.ready / "README.md").read_text()
        self.assertIn("performance optimization", page)
        self.assertIn("## Check the result", page)
        self.assertFalse((self.ready / "keywords.json").exists())

    def test_protected_layout(self):
        self.write("main.py", "import helper")
        self.write("helper.py", "pass")
        self.assertEqual(plan(self.src, {"helper.py": "helper.py"})["modules"], [])
        self.write("pyproject.toml", "")
        self.assertEqual(plan(self.src)["modules"], [])

    def test_reserved_readme(self):
        self.write("main.py", "pass")
        from src.publication import publication
        with self.assertRaises(ValueError):
            publication(plan(self.src, {"main.py": "README.md"}), b"generated")

    def test_non_python(self):
        self.write("index.js", "require('./lib.js')")
        self.write("lib.js", "module.exports = 1")
        self.write("package.json", "{}")
        self.write("example.json", "{}")
        self.publish()
        for name in ("index.js", "lib.js", "package.json", "examples/example.json"):
            self.assertTrue((self.ready / name).is_file())
