import json
import tempfile
import unittest
from pathlib import Path

from brief import render
from src.discover import enrich


class TestDiscovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.facts = json.loads((Path(__file__).resolve().parents[1] / "tests/fixtures/repobrief/brief.json").read_text())
        self.facts.update(name="Order Report", about="Compare {keyword} before shipping.")
        self.root.joinpath("main.py").write_text('print("Order reports")\nimport sqlite3\n')

    def test_source_replaces_old_tags(self):
        data, proof = enrich(self.facts, self.root)
        self.assertEqual(data["keyword"], "Order reports")
        self.assertEqual(proof["source"], "main.py:1")
        self.assertIn("sqlite", data["topics"])
        self.assertNotIn("github-readme", data["topics"])
        self.assertEqual(render(data)["README.md"].splitlines()[2], data["about"])

    def test_build_changes(self):
        self.root.joinpath("main.py").write_text('print("Stock alerts")')
        self.root.joinpath("guide.md").write_text("Stock alerts flag shortages.")
        data, _ = enrich(self.facts, self.root)
        self.assertEqual(data["keyword"], "Stock alerts")
        self.assertNotIn("sqlite", data["topics"])

    def test_ignore_unsupported_claims(self):
        self.root.joinpath("main.py").write_text("pass")
        self.root.joinpath("README.md").write_text("Order reports " * 50)
        self.root.joinpath("archive").mkdir()
        self.root.joinpath("archive/main.py").write_text('print("Order reports")')
        with self.assertRaises(ValueError):
            enrich(self.facts, self.root)

    def test_rank(self):
        self.facts["name"] = "Order Report Builder"
        self.root.joinpath("second.py").write_text('print("Report builder")')
        self.root.joinpath("test_builder.py").write_text('print("Report builder")')
        data, _ = enrich(self.facts, self.root)
        self.assertEqual(data["keyword"], "Report builder")

    def test_nonproduction(self):
        (self.root / "main.py").write_text("# Order reports")
        (self.root / "app.spec.ts").write_text('log("Order reports")')
        with self.assertRaises(ValueError):
            enrich(self.facts, self.root)

    def test_brand_and_citations(self):
        self.facts["name"] = "YouTubeTranscriptTasker"
        (self.root / "main.py").write_text(
            '# import sqlite3\nimport youtube_api\nprint("YouTube transcripts")')
        (self.root / "requirements.txt").write_text("youtube-api==1")
        data, proof = enrich(self.facts, self.root)
        self.assertEqual(data["keyword"], "YouTube transcripts")
        self.assertNotIn("sqlite", data["topics"])
        self.assertEqual(proof["topics"]["python"], "main.py:2")
        self.assertEqual(proof["topics"]["youtube-api"], "requirements.txt:1 and main.py:2")

    def test_test_strings_are_not_instructions(self):
        (self.root / "main.py").write_text('print("Not found")')
        (self.root / "test_app.py").write_text('assert "Not found"')
        with self.assertRaisesRegex(ValueError, "manual"):
            enrich(self.facts, self.root)

    def test_release_notes_are_not_a_current_task(self):
        (self.root / "main.py").write_text("def reconcile_invoices(): pass")
        (self.root / "CHANGELOG.md").write_text("Reconcile invoices.")
        with self.assertRaisesRegex(ValueError, "manual"):
            enrich(self.facts, self.root)

    def test_distant_evidence(self):
        (self.root / "main.py").write_text(
            "def convert(value): pass\n" + "\n" * 50 +
            "order = 1\n" + "\n" * 50 + "data = json.loads(text)"
        )
        with self.assertRaisesRegex(ValueError, "manual"):
            enrich(self.facts, self.root)

    def test_negative_guide_label(self):
        (self.root / "main.py").write_text('print("Stock alerts")')
        (self.root / "guide.md").write_text("Stock alerts are not supported.")
        with self.assertRaisesRegex(ValueError, "manual"):
            enrich(self.facts, self.root)
