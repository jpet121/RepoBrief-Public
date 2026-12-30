import tempfile
import unittest
from pathlib import Path

from src.citations import review, words
from src.discover import enrich


class EvidenceTests(unittest.TestCase):
    def test_acronyms_and_double_s(self):
        self.assertTrue({"dns", "class", "process"} <= words("DNS class process"))

    def test_unrelated_quotes_require_explanation(self):
        citations = [dict(path="main.py", quote="def render():"), dict(path="guide.md", quote="Choose a file.")]
        with self.assertRaises(ValueError):
            review("image export", citations)
        self.assertEqual(review("image export", citations, "Render a file for image export."),
                         ["workflow", "confirmation"])

    def test_local_package_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "debian" / "control"
            path.parent.mkdir()
            facts = dict(name="demo", about="Try {keyword}.")
            path.write_text("Package: demo\nDescription: Document viewer that supports PDF")
            self.assertEqual(enrich(facts, root)[0]["keyword"], "Document viewer")
            for content in ("Package: other\nDescription: Document viewer",
                            "Package: demo\nDescription: No longer supports PDF",
                            "Package: demo\nDescription: File viewer\nPackage: other"):
                path.write_text(content)
                with self.assertRaises(ValueError):
                    enrich(facts, root)
