import tempfile
import unittest
from pathlib import Path

from src.discover import enrich


class AiDiscoveryTests(unittest.TestCase):
    def discover(self, files):
        with tempfile.TemporaryDirectory() as folder:
            for path, text in files.items():
                Path(folder, path).write_text(text, encoding="utf-8")
            return enrich({"name": "Demo", "about": "Use {keyword}."}, folder)

    def test_prompt_compiler(self):
        data, report = self.discover({"AGENTS.md": (
            "Chat instructions. Engineer the prompt. Compile to XML. "
            "Separate context, rules and inputs. Run the validated result.")})
        self.assertEqual(data["keyword"], "prompt engineering")
        self.assertTrue({"structured-prompting", "ai-workflows", "xml"} <= set(data["topics"]))
        self.assertEqual(report["source"], "AGENTS.md:1")

    def test_structured(self):
        data, _ = self.discover({"README.md": "Structured prompting with context and input fields."})
        self.assertEqual(data["keyword"], "structured prompting")

    def test_ai(self):
        data, _ = self.discover({"guide.md": "Build AI workflows. Chain models and tools."})
        self.assertEqual(data["keyword"], "AI workflows")

    def test_weak_signals(self):
        for files in [
            {"README.md": "AI and XML. Run tests."},
            {"README.md": "We do not build AI workflows with tools."},
            {"AGENTS.md": "Engineer the prompt.", "README.md": "Run reusable AI templates."},
            {"README.md": "Compile prompts for the command line."},
        ]:
            with self.subTest(files=files), self.assertRaisesRegex(ValueError, "No supported task"):
                self.discover(files)
