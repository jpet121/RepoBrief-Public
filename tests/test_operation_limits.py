import unittest
from collections import defaultdict

from src.outcomes import outcome


class OperationLimits(unittest.TestCase):
    def test_sentence_boundaries(self):
        groups = defaultdict(list, code=[("code", "app.py", 1, "def reconcile_invoices(): pass")])
        for text in ("Reconcile invoices. Do not publish.", "Never publish! Reconcile invoices."):
            with self.subTest(text=text):
                groups["guide"] = [("guide", "notes.md", 201, text)]
                report = outcome(groups)
                self.assertEqual(report["primary"], "invoice reconciliation")
                self.assertEqual(report["signals"]["instruction"], "notes.md:201")
        groups["guide"] = [("guide", "notes.md", 201, "Review totals. Never reconcile invoices.")]
        self.assertIsNone(outcome(groups))
