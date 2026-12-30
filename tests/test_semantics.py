"""Contrastive checks on invented declarations, independent of repository IDs."""
import json
from pathlib import Path
import tempfile
import unittest

from src.discover import enrich, read_lines
from src.semantics import refine


class TaskContext(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.report = dict(method="description", primary="baseline", source="package.json:1")

    def refine(self, description, support=None, **metadata):
        files = {"package.json": json.dumps(dict(description=description, **metadata))}
        files.update(support or {})
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf8")
        return refine(self.report, self.root, files, read_lines)

    def test_platform_and_action_transfer(self):
        examples = (
            ("Install Ruby tools in isolated environments", "isolated Ruby application installation"),
            ("A router for creating IMAP services", "IMAP request routing"),
            ("Detect security flaws in Kotlin source code", "Kotlin code security scanning"),
            ("A Markdown library capable of splitting, merging and exporting documents",
             "Markdown splitting and merging"),
            ("Money fields for Rails models", "Rails money fields"),
            ("Flask plugin for importing and exporting data", "Flask data import and export"),
            ("Async client for Azure services", "asynchronous Azure service access"),
        )
        for desc, target in examples:
            with self.subTest(description=desc):
                self.assertEqual(self.refine(desc)["primary"], target)

    def test_use_the_documented_framework(self):
        data = self.refine("A store for Elm", {"docs/index.md": "Introduction\nState management for browser applications."})
        self.assertEqual(data["primary"], "Elm state management")
        self.assertEqual(data["signals"]["support_1"], "docs/index.md:2")

    def test_replay_requires_both_operations(self):
        text = "Mock HTTP traffic"
        record = "Records outgoing HTTP requests."
        self.assertEqual(self.refine(text, {"docs/start.md": record}), self.report)
        for end in ("No support for replaying responses.", "Never replay the response."):
            self.assertEqual(self.refine(text, {"docs/start.md": record + "\n" + end}), self.report)
        found = self.refine(text, {"docs/start.md": record + "\nReplays previous responses."})
        self.assertEqual(found["primary"], "HTTP request recording and replay")

    def test_ignore_nonproduction_evidence(self):
        for name in ("README.md", "README_en.md", "src/tests/cases.py", "examples/demo.md",
                     "vendor/start.md", "dist/bundle.js", "docs/history.md", "src/app.min.js"):
            with self.subTest(path=name):
                self.assertEqual(self.refine("A store for Elm", {name: "State management"}), self.report)

    def test_nested_metadata_cannot_supply_evidence(self):
        for extra in ({"devDependencies": {"router": "http"}},
                      {"other": {"description": "Ruby library for building user interfaces"}},
                      {"scripts": {"router": "http"}}, {"name": "router", "homepage": "http"}):
            self.assertEqual(self.refine("web framework", **extra), self.report)
        self.assertEqual(self.refine("web framework", keywords=["http", "router"])["primary"],
                         "web request routing")

    def test_nonmatching_workflow(self):
        for text in ("description: Setup Indigo", "description: Do not setup Amber",
                     "inputs:\n  description: Setup Amber"):
            self.assertEqual(self.refine("GitHub Actions for Amber", {"action.yml": text}), self.report)
        result = self.refine("GitHub Actions for Amber", {"action.yml": "description: Setup Amber"})
        self.assertEqual(result["primary"], "Amber setup")
        self.assertEqual(result["signals"]["action"], "action.yml:1")

    def test_negations(self):
        for prefix in ("Never ", "Does not ", "Formerly ", "Unlike "):
            self.assertEqual(self.refine(prefix + "find security issues in Swift code"), self.report)

    def test_foreign_test_framework(self):
        result = self.refine("Python testing framework", engines={"node": "18"})
        self.assertEqual(result, self.report)

    def test_documented_publication(self):
        intro = "A guide to multi-page books."
        self.assertEqual(self.refine("Computational narratives", {"docs/index.md": intro}), self.report)
        guide = intro + "\nPublish your book."
        result = self.refine("Computational narratives", {"docs/index.md": guide})
        self.assertEqual(result["primary"], "computational book publishing")

    def test_clear_declaration_keeps_its_limit(self):
        result = self.refine("No support for state management", {"docs/index.md": "State management"})
        self.assertEqual(result, self.report)

    def test_workflow_precedence(self):
        self.report["method"] = "workflow"
        self.assertEqual(self.refine("Install Ruby tools in isolated environments"), self.report)

    def test_unknown_and_unrelated_terms(self):
        for desc in ("Python package", "Cloud storage", "a recipe manager", "editor for maps"):
            self.assertEqual(self.refine(desc, {"docs/index.md": "State management for browser applications."}), self.report)

    def test_end_to_end_independent_of_project_name(self):
        self.refine("A Java library for building user interfaces.")
        for name in ("Orchid", "Fable"):
            data, proof = enrich(dict(name=name, about="Try {keyword} today."), self.root)
            self.assertEqual(data["about"], "Try Java user interface development today.")
            self.assertEqual(data["topics"], ["java-user-interface-development"])
            self.assertEqual(proof["signals"]["declaration"], "package.json:1")

    def test_http_router_requires_package_keywords(self):
        files = {"db.py": 'exports = ["router"]', "urls.py": 'schemes = ["http", "https"]'}
        for tags in ([], ["router"], ["http"], "http router"):
            self.assertEqual(self.refine("Python web framework", files, keywords=tags), self.report)
        self.assertEqual(self.refine("Web framework", keywords=["http","router"])["primary"],
                         "web request routing")

    def test_protocol_framing_takes_precedence_over_payload(self):
        files = {"frame.py": "# Used to carry HTTP request payloads."}
        for task in ("Pure-Python HTTP/2 framing", "Python HTTP server", "Python HTTP proxy"):
            self.assertEqual(self.refine(task, files), self.report)
        self.assertEqual(self.refine("Python HTTP for Humans.", files)["primary"],
                         "HTTP requests in Python")

    def test_budgeting_needs_explicit_evidence(self):
        files = {"app.js": "getTransactions(); transactionAmount = balances[0]",
                 "docs/index.md": "https://budget.example.org/server"}
        self.assertEqual(self.refine("A syncing server", files)["primary"],
                         "financial transaction sync server")
        files["docs/index.md"] = "Manage your budgets across devices."
        self.assertEqual(self.refine("A syncing server", files)["primary"],
                         "budget management sync server")

    def test_phrases_fit_a_noun_slot(self):
        cases = (
            ("A syntax-highlighting pager for git, diff, and grep", {}, "syntax-highlighted Git diffs"),
            ("pytest xdist plugin for distributed testing across multiple CPUs", {}, "parallel pytest execution"),
            ("Saving web pages", {"guide.md": "A read-it-later service."}, "saving web pages for later reading"),
            ("Convert a camelized string using a separator", {}, "camel case splitting"),
            ("Create an array of unique values from input arrays", {}, "merging arrays without duplicates"),
        )
        for description, support, expected in cases:
            with self.subTest(description=description):
                term = self.refine(description, support)["primary"]
                self.assertEqual(term, expected)
                self.assertNotIn(" with ", term)
