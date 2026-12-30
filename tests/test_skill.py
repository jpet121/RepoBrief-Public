import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class SkillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.repo = self.home / "Order Report"
        self.repo.mkdir()
        (self.repo / "main.py").write_text('print("Order reports")')
        (self.repo / "test.py").write_text('def test_orders(): pass')
        self.facts = self.home / "facts.json"
        self.facts.write_text(json.dumps(dict(about="Create {keyword}.", needs="Python", steps=["Run it"], result="Orders", limits="Local")))
        self.path = self.home / "proposal.json"
        self.proposal = dict(keyword="order summaries", about="Build order summaries.", topics=["orders"],
                             evidence=[dict(path=p.name, line=1, quote=p.read_text()) for p in sorted(self.repo.iterdir())])
        self.preview = self.home / "preview"

    def run_cli(self, *extra, code=0):
        result = subprocess.run([sys.executable, "-B", Path(__file__).resolve().parents[1] / "brief.py",
                                 self.facts, "--quick", "--repo", self.repo, "--skill", self.path, *extra],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout + result.stderr

    def test_prefer_and_verify(self):
        self.path.write_text(json.dumps(self.proposal))
        self.run_cli("--out", self.preview)
        self.assertEqual(json.loads((self.preview / "keywords.json").read_bytes())["method"], "skill")
        self.run_cli("--check", self.preview)
        (self.repo / "test.py").write_text("pass")
        self.assertIn("offline discovery", self.run_cli("--check", self.preview, code=2))

    def test_fallback(self):
        self.assertIn("Order reports", self.run_cli())
        ev = self.proposal["evidence"]
        for raw in ["{", "null", *[json.dumps(self.proposal | patch) for patch in [
            dict(topics=[{}]), dict(about="wrong"), dict(evidence=ev[:1]*2),
            dict(evidence=[ev[0],ev[1] | dict(path="../facts.json")]), dict(evidence=[ev[0],ev[1] | dict(line=0)])]]]:
            self.path.write_text(raw)
            self.assertIn('"engine": "offline"', self.run_cli())

    def test_manual_conflict(self):
        self.assertIn("without --manual", self.run_cli("--manual", code=2))

    def test_reject_repeated_or_support_only_evidence(self):
        ev = self.proposal["evidence"]
        (self.repo / "test.py").write_text(ev[0]["quote"])
        for cases in [[ev[0], ev[1] | {"quote": ev[0]["quote"]}],
                      [ev[1] | {"quote": ev[0]["quote"]}, ev[0]]]:
            self.path.write_text(json.dumps(self.proposal | {"evidence": cases}))
            self.assertIn('"engine": "offline"', self.run_cli())

    def test_unrelated_claim_needs_an_explanation(self):
        self.proposal.update(keyword="purchase summary", about="Show a purchase summary.")
        for extra in [{}, {"rationale": "This is a purchase summary."}]:
            self.path.write_text(json.dumps(self.proposal | extra))
            self.assertIn('"engine": "offline"', self.run_cli())
        self.proposal["rationale"] = "The order reports and test_orders cover a purchase summary."
        self.path.write_text(json.dumps(self.proposal))
        self.run_cli("--out", self.preview)
        proof = json.loads((self.preview / "keywords.json").read_bytes())
        self.assertEqual(proof["review"], ["workflow", "confirmation"])
        self.assertEqual(proof["rationale"], self.proposal["rationale"])

    def test_benchmark_first_rejected(self):
        ev = self.proposal["evidence"]
        (self.repo / "benchmarks").mkdir()
        (self.repo / "benchmarks/demo.py").write_text(ev[0]["quote"])
        ev[0]["path"] = "benchmarks/demo.py"
        self.path.write_text(json.dumps(self.proposal))
        self.assertIn("shipped workflow", self.run_cli())

    def test_normalize_keyword_in_proof(self):
        self.proposal["keyword"] = " order summaries "
        self.path.write_text(json.dumps(self.proposal))
        self.run_cli("--out", self.preview)
        proof = json.loads((self.preview / "keywords.json").read_bytes())
        self.assertEqual(proof["primary"], "order summaries")

    def test_invalid_unicode_falls_back(self):
        self.proposal["evidence"][0]["quote"] = "\ud800"
        self.path.write_text(json.dumps(self.proposal))
        self.assertIn('"engine": "offline"', self.run_cli())
