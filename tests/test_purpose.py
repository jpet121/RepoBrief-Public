"""Discovery must work without reference keywords, README text or a known name."""
import json
from pathlib import Path
import tempfile
import unittest

from src.discover import enrich


class PurposeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.data = {"name": "Orchid", "about": "Explore {keyword}."}

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(text, encoding="utf8")

    def discover(self):
        return enrich(self.data, self.root)

    def test_unseen_project_and_original_line(self):
        self.write("package.json", json.dumps(
            {"name": "orchid", "description": "A satellite image viewer."}, indent=2))
        self.write("main.py", "def recover_accounts(): pass")
        self.write("notes.md", "Recover accounts.")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "satellite image viewer")
        self.assertEqual(data["topics"], ["satellite-image-viewer"])
        self.assertEqual(proof["source"], "package.json:3")

    def test_answer_fields_cannot_override_source(self):
        self.data.update(keyword="garden tools", topics=["plants"])
        self.write("pyproject.toml", '[project]\ndescription = "A route optimization tool."')
        self.assertEqual(self.discover()[0]["keyword"], "route optimization")

    def test_workflow_precedence(self):
        self.write("package.json", '{"description":"A satellite image viewer."}')
        self.write("GUIDE.md", "Compare workloads. Verify performance gains.")
        self.assertEqual(self.discover()[0]["keyword"], "performance optimization")

    def test_manual_page(self):
        self.write("man/orchid.1", ".SH NAME\norchid \\- a network monitor\n")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "network monitor")
        self.assertEqual(proof["source"], "man/orchid.1:2")

    def test_workspace_siblings_are_not_the_product(self):
        self.write("packages/widgets/package.json", '{"description":"A satellite image viewer."}')
        self.write("vendor/Orchid/package.json", '{"description":"A log parser."}')
        self.write("tests/fixtures/package.json", '{"description":"A route optimization tool."}')
        with self.assertRaises(ValueError):
            self.discover()

    def test_nested_metadata(self):
        self.write("package.json", '{"scripts":{"description":"An image viewer."}}')
        self.write("Cargo.toml", '[dependencies.example]\ndescription = "A log parser"')
        self.write("action.yml", "inputs:\n  picture:\n    description: An image viewer")
        with self.assertRaises(ValueError):
            self.discover()

    def test_disallowed_inputs(self):
        for value in ["Not an image viewer.", "Deprecated image viewer.",
                      "Never run this image viewer.", "A package.", "A web framework" * 100000]:
            with self.subTest(value=value[:30]):
                self.write("package.json", json.dumps({"description": value}))
                with self.assertRaises(ValueError):
                    self.discover()

    def test_malformed_json(self):
        self.write("package.json", '{"description":"A network monitor"')
        with self.assertRaises(ValueError):
            self.discover()

    def test_slug_only(self):
        self.data["name"] = "orchid-gate"
        self.write("main.py", 'print("orchid-gate")')
        with self.assertRaises(ValueError):
            self.discover()

    def test_ignored_manifest(self):
        self.write("package.json", '{"description":"A network monitor."}')
        self.write("main.py", "pass")
        with self.assertRaises(ValueError):
            enrich(self.data, self.root, {"main.py": "main.py"})

    def test_different_containers_same_purpose(self):
        for container in ("desktop application", "recommended tool", "Python library", "plugin"):
            with self.subTest(container=container):
                self.write("package.json", json.dumps({
                    "description": f"A {container} for tracking migrating birds."
                }))
                self.assertEqual(self.discover()[0]["keyword"], "tracking migrating birds")

    def test_leading_action(self):
        self.write("action.yml", "description: Upload a weather report that colleagues can share.")
        self.assertEqual(self.discover()[0]["keyword"], "Upload weather report")

    def test_relational_predicate_keeps_both_sides(self):
        self.write("package.json", '{"description":"Check if a station is inside another region."}')
        self.assertEqual(self.discover()[0]["keyword"], "station is inside another region")

    def test_do_not_promote_generic_container(self):
        self.write("package.json", '{"description":"A lightweight library."}')
        with self.assertRaises(ValueError):
            self.discover()

    def test_setup_description_not_command_description(self):
        self.write("setup.py", 'class Build:\n    description = "Build unit tests"\n'
                   'setup(description="A script to compare tidal readings.")\n')
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "compare tidal readings")
        self.assertEqual(proof["source"], "setup.py:3")

    def test_negative_task(self):
        self.write("package.json", '{"description":"A tool that cannot convert measurements."}')
        with self.assertRaises(ValueError):
            self.discover()

    def test_name_fragment(self):
        self.data["name"] = "orchid-river-gate"
        self.write("main.py", 'print("orchid-river-gate")')
        with self.assertRaises(ValueError):
            self.discover()

    def test_root_definition_identifies_the_project(self):
        self.write("overview.md", "Tulip is a diagram editor.\nOrchid is a speech recognition app.")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "speech recognition")
        self.assertEqual(proof["source"], "overview.md:2")

    def test_ignore_unrelated_declarations(self):
        self.write("overview.md", "Tulip is a diagram editor.")
        self.write("vendor/orchid.desktop", "Comment=Spreadsheet editor")
        self.write("README.md", "Orchid is a train simulator.")
        self.write("js/app.min.js", "function validate(order){ JSON.parse(order); }")
        with self.assertRaises(ValueError):
            self.discover()

    def test_desktop_entry(self):
        self.write("orchid.desktop", "[Desktop Entry]\nComment=Thermal image viewer")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "Thermal image viewer")
        self.assertEqual(proof["source"], "orchid.desktop:2")

    def test_assembly_metadata(self):
        self.write("Orchid/Properties/AssemblyInfo.cs",
                   '[assembly: AssemblyDescription("A network monitor")]')
        self.assertEqual(self.discover()[0]["keyword"], "network monitor")

    def test_coordinate_verbs(self):
        self.write("package.json", '{"description":"Parse, validate, and display recipes."}')
        self.assertEqual(self.discover()[0]["keyword"], "Parse and display recipes")

    def test_cache_noun_is_not_an_imperative(self):
        for value in ("Cache for HTTP requests", "Cache management for Python",
                      "Cache invalidation library"):
            with self.subTest(value=value):
                self.write("package.json", json.dumps({"description": value}))
                self.assertEqual(self.discover()[0]["keyword"], value)

    def test_complete_nominal_tasks(self):
        for text, expected in (
            ("Mail server log parsing and compression", "Mail server log parsing and compression"),
            ("A self-hosted video converter with REST interfaces", "video converter"),
            ("A plugin system that serves as the core framework", "plugin system"),
            ("High-level database command execution", "database command execution"),
            ("A toolkit that enables control of remote cameras", "control of remote cameras"),
            ("A collection of tools for building Android packages", "building Android packages"),
        ):
            with self.subTest(text=text):
                self.write("package.json", json.dumps({"description": text}))
                self.assertEqual(self.discover()[0]["keyword"], expected)

    def test_platform_qualifies_both_roles(self):
        self.write("package.json", '{"description":"TCP publisher/subscriber framework"}')
        self.assertEqual(self.discover()[0]["keyword"], "TCP publisher and subscriber")

    def test_setup_object(self):
        self.write("package.json", '{"description":"Set up a CI workflow with a version of Lua"}')
        self.assertEqual(self.discover()[0]["keyword"], "Lua setup")

    def test_generic_interface(self):
        self.write("package.json", '{"description":"Command line interface to Orchid"}')
        with self.assertRaises(ValueError):
            self.discover()

    def test_protocol_number_is_not_a_second_task(self):
        self.write("package.json", '{"description":"SMTP/3 protocol implementation"}')
        self.assertEqual(self.discover()[0]["keyword"], "SMTP 3 protocol implementation")

    def test_internal_package_summary(self):
        self.write("orchid.go", "// Package orchid provides application constants and version information")
        with self.assertRaises(ValueError):
            self.discover()

    def test_index_entry_does_not_describe_main_task(self):
        self.write("engine.py", "def forecast_harvests(): pass")
        self.write("directory.md", "Forecast harvests")
        with self.assertRaises(ValueError):
            self.discover()

    def test_preposition_is_not_an_object(self):
        self.write("engine.py", "def match_with(): pass")
        self.write("guide.md", "Match with another sample.")
        with self.assertRaises(ValueError):
            self.discover()

    def test_specific_declaration_wins_over_generic_one(self):
        self.write("pyproject.toml", '[project]\ndescription = "Web framework"')
        self.write("package.json", '{"description":"Satellite image viewer"}')
        self.assertEqual(self.discover()[0]["keyword"], "Satellite image viewer")

    def test_agreement_beats_manifest_order(self):
        self.write("pyproject.toml", '[project]\ndescription = "Weather monitor"')
        self.write("package.json", '{"description":"Forecast viewer"}')
        self.write("overview.md", "Orchid is a forecast viewer.")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "Forecast viewer")
        self.assertEqual(proof["source"], "package.json:1")

    def test_dotted_protocol(self):
        self.write("package.json", '{"description":"River.Bus integration for greenhouse applications"}')
        self.assertEqual(self.discover()[0]["keyword"], "River Bus integration for greenhouse")

    def test_predicate_semantics(self):
        self.write("package.json", '{"description":"Is the input a calendar date?"}')
        self.assertEqual(self.discover()[0]["keyword"], "calendar date detection")

    def test_negative_alternative_is_not_an_escape_hatch(self):
        self.write("package.json", '{"description":"Never send account records to a server."}')
        with self.assertRaises(ValueError):
            self.discover()

    def test_guide_fragment_is_not_a_task(self):
        self.write("guide.md", "It could rain tomorrow.")
        self.write("main.py", 'print("It could")')
        with self.assertRaises(ValueError):
            self.discover()

    def test_json_value_line_and_escapes(self):
        self.write("package.json", r'''{
          "nested": {"description": "Image conversion tool"},
          "description":
             "Image \u0063onversion tool"
        }''')
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "Image conversion")
        self.assertEqual(proof["source"], "package.json:4")

    def test_json_description_wrapped(self):
        self.write("package.json", '{"description":\n"Image conversion tool"}')
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "Image conversion")
        self.assertEqual(proof["source"], "package.json:2")

    def test_negated_descriptions(self):
        for negative in ("can’t", "can't", "doesn’t", "won’t"):
            with self.subTest(negative=negative):
                self.write("package.json", json.dumps({"description": f"Orchid {negative} provide a network monitor."}))
                with self.assertRaises(ValueError):
                    self.discover()

    def test_negated_workflow(self):
        for negative in ("doesn't", "can't", "don’t", "isn’t able to"):
            with self.subTest(negative=negative):
                self.write("GUIDE.md", f"This tool {negative} generate GitHub README, About, topics or keywords.")
                with self.assertRaises(ValueError):
                    self.discover()

    def test_parenthetical_disclaimer(self):
        for label in ("deprecated", "no longer supported", "not supported"):
            self.write("package.json", json.dumps({"description": f"Image viewer ({label})"}))
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.discover()

    def test_test_documents_are_not_project_definitions(self):
        self.write("test_guide.md", "Orchid is a database migration tool.")
        self.write("benchmark.rst", "Orchid is a network monitor.")
        with self.assertRaises(ValueError):
            self.discover()

    def test_criterion_keeps_the_object(self):
        self.write("action.yml", "description: Ensure your release name matches the team policy.")
        self.assertIn("release name validation", self.discover()[0]["keyword"])

    def test_preserve_both_installation_targets(self):
        self.write("action.yml", "description: Set up a specific version of Lua and Java and add them to the path")
        self.assertEqual(self.discover()[0]["keyword"], "Lua and Java setup")

    def test_folded_description_cites_content(self):
        self.write("action.yml", "description: >-\n  Upload test reports\ninputs:\n  token:\n    description: Run builds")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "Upload test reports")
        self.assertEqual(proof["source"], "action.yml:2")

    def test_role_needs_subject(self):
        self.write("package.json", '{"description":"A Python wrapper"}')
        with self.assertRaises(ValueError):
            self.discover()
        self.write("package.json", '{"description":"A Python wrapper around SQLite"}')
        self.assertIn("SQLite", self.discover()[0]["keyword"])

    def test_label_must_introduce_instruction(self):
        self.write("main.py", 'print("Edit records")')
        self.write("guide.md", "The examples mention edit records as a label.")
        with self.assertRaises(ValueError):
            self.discover()

    def test_condition_does_not_erase_predicate(self):
        self.write("package.json", '{"description":"Returns true if the given number is positive, and does not change it."}')
        self.assertEqual(self.discover()[0]["keyword"], "positive number detection")

    def test_mock_object_over_benefit(self):
        self.write("package.json", '{"description":"Automatically mock delivery requests to speed up testing"}')
        self.assertEqual(self.discover()[0]["keyword"], "mock delivery requests")

    def test_named_crate_intro(self):
        self.write("src/lib.rs", "// Header\n//! Orchid is a library to print annotated data.")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "print annotated data")
        self.assertEqual(proof["source"], "src/lib.rs:2")

    def test_nested_landing_page(self):
        self.write("docs/source/en/index.rst", "Welcome\n**Orchid** is a satellite image viewer.")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "satellite image viewer")
        self.assertEqual(proof["source"], "docs/source/en/index.rst:2")

    def test_no_incidental_introductions(self):
        self.write("docs/examples/index.md", "Orchid is a satellite image viewer.")
        self.write("docs/index.rst", "Tulip is a satellite image viewer.")
        self.write("src/lib.rs", "// Orchid is a satellite image viewer.")
        self.write("cmd/extra/root.go", 'Short: "A satellite image viewer",')
        self.write("docs/en/index.md", "Orchid is a discontinued tool that does not generate invoices.")
        with self.assertRaises(ValueError):
            self.discover()

    def test_root_command(self):
        self.write("cmd/root.go", 'Short: "A web-based file browser",')
        self.assertEqual(self.discover()[0]["keyword"], "web-based file browser")

    def test_negated_task_object(self):
        self.write("package.json", '{"description":"Never mock delivery requests to speed up testing"}')
        with self.assertRaises(ValueError):
            self.discover()

    def test_conversion_and_deduplication(self):
        for text, expected in (("Convert a stream to a buffer without a copy", "Convert stream to buffer"),
                               ("Create a list without duplicates", "list deduplication")):
            with self.subTest(text=text):
                self.write("package.json", json.dumps({"description": text}))
                self.assertEqual(self.discover()[0]["keyword"], expected)

    def test_versioned_protocol_keeps_identity(self):
        self.write("docs/source/index.rst", "Orchid is an SMTP/1.1 protocol library written in Python.")
        self.assertEqual(self.discover()[0]["keyword"], "SMTP protocol library")

    def test_wrapped_object(self):
        self.write("docs/en/index.md", "Orchid is a command-line tool for searching your invoice history and past\norders.")
        self.assertEqual(self.discover()[0]["keyword"], "searching invoice history")

    def test_intro_below_banner(self):
        self.write("docs/en/index.md", "\n" * 42 + "Orchid is a modern, fast (high-performance), web framework for building apps with Python.")
        data, proof = self.discover()
        self.assertEqual(data["keyword"], "building apps with Python")
        self.assertEqual(proof["source"], "docs/en/index.md:43")

    def test_project_administration_is_not_a_task(self):
        for summary in ("project with limited funding", "project supported by volunteers",
                        "library sponsored by a cloud provider"):
            with self.subTest(summary=summary):
                self.write("docs/intro.md", f"Orchid is a {summary}.")
                with self.assertRaises(ValueError):
                    self.discover()
