import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from brief import render
from src.discover import enrich

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests/fixtures/repobrief"


class TestBrief(unittest.TestCase):
    def test_self_discovery(self):
        facts = json.loads((SAMPLE / "brief.json").read_text(encoding="utf8"))
        discovered, _ = enrich(facts, ROOT)
        self.assertEqual(discovered, facts)

    def test_starter(self):
        facts = json.loads((SAMPLE / 'brief.json').read_text(encoding='utf8'))
        files = render(facts)
        self.assertEqual(files['README.md'], (SAMPLE / 'README.md').read_text(encoding='utf8'))
        metadata = json.loads(files['about.json'])
        self.assertEqual(metadata['description'], facts['about'])
        self.assertEqual(metadata['topics'], facts['topics'])

    def test_examples(self):
        for dest in (SAMPLE, ROOT / "examples/ai-readable-copies"):
            facts = json.loads((dest / "brief.json").read_text(encoding="utf8"))
            files = render(facts)
            for key, value in files.items():
                self.assertEqual(value, (dest / key).read_text(encoding='utf8'))
            self.assertEqual(files['README.md'].splitlines()[2],
                             json.loads(files['about.json'])['description'])

    def test_rejections(self):
        facts = json.loads((SAMPLE / 'brief.json').read_text(encoding='utf8'))
        for change in [dict(value=''), dict(about='No match'), dict(steps=[]),
                       dict(topics=['csv', 'csv']), dict(topics=['bad topic']),
                       dict(name='a\nb'), dict(about=facts['about'] * 2),
                       dict(keyword='git'), dict(steps=[None])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                render(facts | change)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / 'preview'

            def run(mode):
                return subprocess.run([sys.executable, '-B', ROOT / 'brief.py',
                                       SAMPLE / 'brief.json', mode, dest],
                                      capture_output=True).returncode
            self.assertEqual(run('--out'), 0)
            for name in ('README.md', 'about.json'):
                self.assertEqual((dest / name).read_bytes(), (SAMPLE / name).read_bytes())
            self.assertFalse((dest / 'keywords.json').exists())
            self.assertEqual(run('--check'), 0)
            page = dest / 'README.md'
            page.write_bytes(page.read_bytes().replace(b"\n", b"\r\n"))
            self.assertEqual(run("--check"), 2)
            page.write_text('keep')
            self.assertEqual(run('--check'), 2)
            self.assertEqual(run('--out'), 2)
            self.assertEqual(page.read_text(), 'keep')

    def test_unexpected_preview_file(self):
        from src.cli import verify_preview
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            (dest / "README.md").write_bytes(b"same")
            (dest / "keywords.json").write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "file list"):
                verify_preview(dest, {"README.md": b"same"})
