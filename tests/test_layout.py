import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from src.layout import plan, stage

HERE = Path(__file__).resolve().parents[1]


class LayoutTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "src"
        self.root.mkdir()
        self.ready = self.base / "ready"
        self.write("app.py", "print('hello')")

    def write(self, name, data="text"):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(data, encoding="utf8")

    def test_defaults_and_exclusions(self):
        for name in ["README.md", "LICENSE", "setup.py", "GUIDE.md", "build.cmd",
                     "test_app.py", "sample.csv", ".github/workflows/verify.yml",
                     ".env", "keywords.json", "Test Reports/log.txt", "node_modules/a", "Builds/app.zip"]:
            self.write(name)
        stage(self.root, self.ready, plan(self.root))
        self.assertEqual({p.relative_to(self.ready).as_posix()
                          for p in self.ready.rglob("*") if p.is_file()},
                         {"README.md", "LICENSE", "setup.py", "app.py", "docs/GUIDE.md",
                          "scripts/build.cmd", "tests/test_app.py", "examples/sample.csv",
                          ".github/workflows/verify.yml"})
        self.assertTrue((self.root / "test_app.py").exists())
        self.assertEqual(plan(self.ready)["files"], {p: p for p in plan(self.ready)["files"]})

    def test_override(self):
        self.write("build.cmd")
        self.write("stress.py")
        moves = {"build.cmd": "build.cmd", "stress.py": "tests/stress.py"}
        self.assertEqual(plan(self.root, moves)["files"], moves | {"app.py": "app.py"})

    def test_collisions(self):
        self.write("GUIDE.md")
        self.write("docs/guide.md")
        with self.assertRaises(ValueError):
            plan(self.root)

    def test_unsafe_paths(self):
        for name in ("../file", "/tmp/x", "C:/x", ".git/config", "x\\y", ".env"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                plan(self.root, {"app.py": name})

    def test_reject_links(self):
        try:
            (self.root / "linked").symlink_to(self.root / "app.py")
        except OSError:
            self.skipTest("Link creation unavailable")
        with self.assertRaises(ValueError):
            plan(self.root)

    def test_never_overwrite(self):
        report = plan(self.root)
        with self.assertRaises(ValueError):
            stage(self.root, self.root / "nested", report)
        self.ready.mkdir()
        with self.assertRaises(FileExistsError):
            stage(self.root, self.ready, report)

    def test_stale_copy(self):
        report = plan(self.root)
        self.write("app.py", "changed")
        with self.assertRaises(ValueError):
            stage(self.root, self.ready, report)
        self.assertFalse(self.ready.exists())

    @unittest.skipUnless(shutil.which("git"), "Git unavailable")
    def test_git_uses_tracked_working_files(self):
        for args in (["init", "-q"], ["add", "app.py"]):
            subprocess.run(["git", *args], cwd=self.root, check=True)
        self.write("private.txt")
        self.write("app.py", "current")
        stage(self.root, self.ready, plan(self.root))
        self.assertFalse((self.ready / "private.txt").exists())
        self.assertEqual((self.ready / "app.py").read_text(), "current")

    def test_cli(self):
        preview = self.base / "preview"
        shutil.copytree(HERE, self.root, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
        cmd = [sys.executable, "-B", HERE / "brief.py", HERE / "tests/fixtures/repobrief/brief.json", "--repo", self.root]
        subprocess.run(cmd + ["--out", preview], check=True)
        report = json.loads((preview / "layout.json").read_bytes())
        self.assertEqual(report["files"]["docs/GUIDE.md"], "docs/GUIDE.md")
        check = cmd + ["--check", preview, "--stage", self.ready]
        subprocess.run(check, check=True)
        self.assertTrue((self.ready / "tests/test_brief.py").is_file())
        self.write("app.py", "changed")
        result = subprocess.run(check[:-1] + [self.base / "again"], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.base / "again").exists())
