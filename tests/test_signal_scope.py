import unittest

from src.discover import capability


def scan(*sources):
    return capability([
        ("code", f"file{i}.py", n, text)
        for i, source in enumerate(sources)
        for n, text in enumerate(source.splitlines(), 1)
    ])


class TestCapabilities(unittest.TestCase):
    validation = "def validate(data):\n    order = json.loads(data)"

    def test_repeated_local_evidence(self):
        result = scan("order = json.loads(data)" + "\n" * 40 + self.validation)
        self.assertEqual(result["source"], "file0.py:42")
        self.assertEqual(result["signals"]["JSON"], "file0.py:42")

    def test_adjacent_functions(self):
        self.assertIsNone(scan("def validate(order): pass\ndef other(data): return json.loads(data)"))

    def test_unrelated_files(self):
        tags = scan(self.validation, "invalid_rows = []", "def verify(): pass", "sha256(data)")["related"]
        self.assertNotIn("data-quality", tags)
        self.assertNotIn("data-integrity", tags)

    def test_linked_evidence(self):
        tags = scan(self.validation + "\n    invalid_rows = []", "def verify(data): return sha256(data)")["related"]
        self.assertEqual(tags["data-quality"], "file0.py:1 and file0.py:3")
        self.assertEqual(tags["data-integrity"], "file1.py:1 and file1.py:1")
