import tempfile
import unittest
from pathlib import Path

from src.discover import enrich


class OutcomeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.code = self.root / "engine.py"
        self.task = self.root / "TASKER.md"
        self.code.write_text('print("JSON messages")\ndef validate(messages): return json.loads(messages)')

    def scan(self):
        return enrich(dict(name="JSON Messages", about="Review {keyword}."), self.root)

    def test_internal_only(self):
        with self.assertRaises(ValueError):
            self.scan()

    def test_workflow_beats_transport(self):
        self.task.write_text("Compare workloads. Verify performance gains.")
        data, report = self.scan()
        self.assertEqual(data["keyword"], "performance optimization")
        self.assertEqual(report["source"], "TASKER.md:1")
        self.assertNotIn("json", data["topics"])

    def test_no_join(self):
        self.task.write_text("Compare workloads.")
        (self.root / "MISSION.md").write_text("Measure performance gains.")
        with self.assertRaises(ValueError):
            self.scan()

    def test_ambiguous(self):
        self.task.write_text("Compare workloads. Verify performance gains.")
        (self.root / "MISSION.md").write_text("Block release when approval is missing.")
        with self.assertRaisesRegex(ValueError, "Multiple"):
            self.scan()

    def test_unknown_domain(self):
        self.code.write_text("def forecast_harvests(): pass")
        self.task.write_text("Forecast harvests before booking transport.")
        data, report = self.scan()
        self.assertEqual(data["keyword"], "harvest forecasting")
        self.assertEqual(report["signals"]["instruction"], "TASKER.md:1")

    def test_negative_statement(self):
        self.code.write_text("def reconcile_invoices(): pass")
        self.task.write_text("Do not reconcile invoices.")
        with self.assertRaises(ValueError):
            self.scan()

    def test_marketing_alone(self):
        (self.root / "README.md").write_text("Compare workloads. Measure performance gains.")
        with self.assertRaises(ValueError):
            self.scan()

    def test_project_instructions(self):
        (self.root / "PROJECT_INSTRUCTIONS.txt").write_text("Hold release if approval is missing.")
        self.assertEqual(self.scan()[0]["keyword"], "approval controls")

    def test_unrelated_limit(self):
        self.task.write_text("Compare workloads. Verify speed gains. Do not publish results.")
        self.assertEqual(self.scan()[0]["keyword"], "performance optimization")

    def test_topic_evidence(self):
        self.task.write_text("Convert PDF and DOCX to Markdown.\nXLSX PPTX spreadsheets batch Office.")
        data, proof = self.scan()
        self.assertTrue(8 <= len(data["topics"]) <= 15)
        self.assertEqual(proof["topics"]["xlsx"], "TASKER.md:2")
        self.assertNotIn("ocr", data["topics"])

    def test_conversion_summary_in_batch_guide(self):
        self.task.write_text("Convert a batch of PDF, DOCX, XLSX and PPTX files.\n"
                             "Use Windows or Debian.\nOpen Output/Conversion Summary.md.")
        data, proof = self.scan()
        self.assertEqual(data["keyword"], "document conversion")
        self.assertEqual(proof["topics"]["linux"], "TASKER.md:2")
        self.assertIn("TASKER.md:3", proof["signals"].values())
        self.task.write_text("Open Output/Conversion Summary.md.")
        with self.assertRaises(ValueError):
            self.scan()
