import tempfile
import unittest
from pathlib import Path

from src.discover import enrich


class RootGuideTests(unittest.TestCase):
    def discover(self, files, name="Demo"):
        with tempfile.TemporaryDirectory() as folder:
            for path, text in files.items():
                target = Path(folder, path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
            return enrich({"name": name, "about": "Use {keyword}."}, folder)

    def test_each_guide_supports_operations(self):
        for path in ("README.md", "AGENTS.md", "ReadMe.MD"):
            with self.subTest(path=path):
                data, report = self.discover({
                    path: "# Overview\nForecast harvests before transport.",
                    "main.py": "def forecast_harvests(): pass"})
                self.assertEqual(data["keyword"], "harvest forecasting")
                self.assertEqual(report["signals"]["instruction"], path + ":2")

    def test_code_label_with_original_references(self):
        data, report = self.discover({
            "README.md": "## Legacy\nStock alerts\n### History\nStock alerts\n## Tide charts",
            "AGENTS.md": "Tide charts guide navigation.",
            "main.py": 'print("Stock alerts")\nprint("Tide charts")'})
        self.assertEqual(data["keyword"].lower(), "tide charts")
        self.assertEqual(report["documentation"],
                         {"README.md": "README.md:5", "AGENTS.md": "AGENTS.md:1"})

    def test_matching_workflow_without_code(self):
        data, report = self.discover({
            "README.md": "Benchmark workloads. Measure performance gains.",
            "AGENTS.md": "Compare workloads and verify speed improvements."})
        self.assertEqual(data["keyword"], "performance optimization")
        self.assertEqual(report["signals"]["corroboration"], "README.md:1")

    def test_unrelated_or_obsolete(self):
        for text in ("## Roadmap\nForecast harvests.", "Formerly forecast harvests.",
                     "Do not forecast harvests.", "## Examples\nForecast harvests.",
                     "~~~python\nForecast harvests.\n~~~", "<!--\nForecast harvests.\n-->",
                     "## Related projects\nForecast harvests.", "> Forecast harvests.",
                     "Keywords: forecast harvests.", "We no longer forecast harvests."):
            for path in ("README.md", "AGENTS.md"):
                with self.subTest(text=text, path=path), self.assertRaisesRegex(ValueError, "No supported"):
                    self.discover({path: text, "main.py": "def forecast_harvests(): pass"})

    def test_current_code_beats_unmarked_stale_ai_claim(self):
        data, _ = self.discover({"README.md": "Build AI workflows with agents and tools.",
            "main.py": 'print("Tide charts")'}, name="Tide Charts")
        self.assertEqual(data["keyword"].lower(), "tide charts")
        self.assertNotIn("ai-workflows", data["topics"])

    def test_nested_readme_cannot_supply_operation(self):
        with self.assertRaisesRegex(ValueError, "No supported"):
            self.discover({"vendor/README.md": "Forecast harvests.",
                           "main.py": "def forecast_harvests(): pass"})
