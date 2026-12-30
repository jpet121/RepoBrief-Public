import json
import tempfile
import unittest
from pathlib import Path
from src.discover import enrich
from src.skill import apply_skill


class Workflow(unittest.TestCase):
    def test_support_tools_cannot_replace_root_task(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            root.mkdir()
            files = {"SKILL.md": "---\nname: tidy\ndescription: Simplify modules and documentation.\n---\n# Clean code and docs\nRemove dead paths. Rewrite Markdown paragraphs.",
                     "check.py": "compare(original, edited)", "report.py": "print('comparison report')"}
            for name, text in files.items():
                (root / name).write_text(text)
            proposal = Path(folder) / "proposal.json"
            proposal.write_text(json.dumps(dict(keyword="code comparison", topics=["comparison"],
                about="Use code comparison.", evidence=[dict(path=p, line=1, quote=files[p])
                for p in ("check.py", "report.py")])))
            with self.assertRaisesRegex(ValueError, "root SKILL"):
                apply_skill(proposal, root, files, {})
            page, _ = enrich(dict(name="Tidy", about="Use {keyword}."), root, files)
            self.assertEqual(page["keyword"], "code and documentation cleanup")
            self.assertIn("markdown", page["topics"])
