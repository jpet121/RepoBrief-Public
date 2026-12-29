import json
import tempfile
import unittest
from pathlib import Path

from brief import render
from src.discover import enrich


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.facts = json.loads((Path(__file__).resolve().parents[1] / "tests/fixtures/repobrief/brief.json").read_text())
        del self.facts["keyword"], self.facts["topics"]
        self.facts.update(name="Atlas", about="Review {keyword} before import.")

    def test_inference_without_metadata(self):
        self.root.joinpath("engine.rs").write_text(
            "fn collect() {}\npub fn validate(record: Record) {\n"
            "let event_type = json::parse(record);\n}")
        data, report = enrich(self.facts, self.root)
        self.assertEqual(data["keyword"], "JSON events")
        self.assertIn("event-validation", data["topics"])
        self.assertEqual(report["signals"]["validation"], "engine.rs:2")
        self.assertEqual(report["signals"]["JSON"], "engine.rs:3")
        self.assertNotIn("event-extraction", data["topics"])

    def test_new_domain(self):
        self.root.joinpath("main.py").write_text(
            "def reconcile(data):\n    invoices = csv.DictReader(data)\n")
        data, report = enrich(self.facts, self.root)
        self.assertEqual(data["keyword"], "CSV invoices")
        self.assertIn("invoice-comparison", report["topics"])
        self.assertNotIn("data-validation", data["topics"])

    def test_do_not_join_unrelated_files(self):
        self.root.joinpath("check.py").write_text("def validate(events): pass")
        self.root.joinpath("reader.py").write_text("payload = json.loads(data)")
        self.root.joinpath("qualification").mkdir()
        self.root.joinpath("qualification/probes.py").write_text(
            "def check(data): events = json.loads(data)")
        with self.assertRaises(ValueError):
            enrich(self.facts, self.root)

    def test_punctuation(self):
        data = json.loads((Path(__file__).resolve().parents[1] / "tests/fixtures/repobrief/brief.json").read_text())
        for token in ("\u2014", "&mdash;", "&#8212;"):
            for key in ("about", "problem", "name", "help"):
                with self.assertRaisesRegex(ValueError, "em dash"):
                    render(data | {key: data[key] + token})
            with self.assertRaisesRegex(ValueError, "em dash"):
                render(data | {"steps": ["Run" + token + "check"]})
