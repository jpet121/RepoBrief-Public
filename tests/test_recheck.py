"""Regression checks for staging and import rewrite costs."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote

from src.layout import plan
from src.publication import readme_links, rewrite

ROOT = Path(__file__).resolve().parents[1]


class Staging(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.source = base / "project"
        self.source.mkdir()
        self.stage = base / "stage"
        self.facts = base / "facts.json"
        self.preview = base / "preview"

    def publish(self, help_text):
        facts = json.loads((ROOT / "examples/ai-readable-copies/brief.json").read_bytes())
        facts["help"] = help_text
        self.facts.write_text(json.dumps(facts))
        cmd = [sys.executable, "-B", ROOT / "brief.py", self.facts,
               "--repo", self.source, "--manual"]
        subprocess.run(cmd + ["--out", self.preview], check=True, capture_output=True)
        subprocess.run(cmd + ["--check", self.preview, "--stage", self.stage],
                       check=True, capture_output=True)

    def test_links(self):
        name = "sample-(1).csv"
        (self.source / name).write_bytes(b"1")
        self.publish("[sample](sample-(1).csv) [nested](sample-(1).csv#data)")
        page = (self.stage / "README.md").read_text(encoding="utf8")
        target = page.split("[sample](", 1)[1].split(")", 1)[0]
        self.assertEqual(unquote(target), "examples/" + name)
        self.assertEqual((self.stage / unquote(target)).read_bytes(), b"1")
        self.assertIn("[nested](" + target + "#data)", page)
        text = "[bad](a(b) [ok](x((y))) [web](https://example.org/a(b))"
        self.assertEqual(readme_links(text, {"x((y))": "docs/x((y))"}, self.facts, self.source),
                         text.replace("](x((y)))", "](docs/x%28%28y%29%29)"))

    def test_adjacent_link(self):
        text = "`](`[guide](GUIDE.md) and `](`[guide](GUIDE.md)`)`"
        self.assertEqual(readme_links(text, {"GUIDE.md": "docs/GUIDE.md"}, self.facts, self.source),
                         text.replace("GUIDE.md", "docs/GUIDE.md"))

    def test_literal_examples(self):
        link = "[sample](sample-(1).csv)"
        literal = f"`{link}` and ``{link}``\n```md\n{link}\n```\n~~~\n{link}\n~~~\n"
        files = {"sample-(1).csv": "examples/sample-(1).csv", "GUIDE.md": "docs/GUIDE.md"}
        self.assertEqual(readme_links(literal + "[guide](GUIDE.md)", files, self.facts, self.source),
                         literal + "[guide](docs/GUIDE.md)")

    def test_escaped_delimiters(self):
        text = r"\`[guide](GUIDE.md)\`"
        files = {"GUIDE.md": "docs/GUIDE.md"}
        self.assertEqual(readme_links(text, files, self.facts, self.source),
                         text.replace("GUIDE.md", "docs/GUIDE.md"))

    def test_bracket_in_path(self):
        name = "sample-](1).csv"
        files = {name: "examples/" + name, "1": "docs/1"}
        self.assertEqual(readme_links("[sample](" + name + ")", files, self.facts, self.source),
                         "[sample](examples/sample-%5D%281%29.csv)")

    def test_imported_test(self):
        (self.source / "test.py").write_text("local_marker = 7361")
        (self.source / "main.py").write_text("from test import local_marker\nprint(local_marker)")
        (self.source / "test_app.py").write_text("pass")
        self.publish("See main.py")
        self.assertTrue((self.stage / "test.py").is_file())
        self.assertTrue((self.stage / "tests/test_app.py").is_file())
        self.assertEqual(subprocess.check_output([sys.executable, "-B", "main.py"],
                                                 cwd=self.stage).strip(), b"7361")
        for dest in ("test.py", "custom/test.py"):
            self.assertEqual(plan(self.source, {"test.py": dest})["files"]["test.py"], dest)
        (self.source / "pyproject.toml").touch()
        self.assertEqual(plan(self.source)["files"]["test.py"], "test.py")


class RewriteCosts(unittest.TestCase):
    def check_growth(self, line, expected):
        # Count bytes sliced, independent of CPU speed. Keep counting after concatenation.
        class Buffer(bytes):
            def __getitem__(self, key):
                nonlocal copied, suffixes
                part = super().__getitem__(key)
                if isinstance(key, slice):
                    if key.stop is None:
                        suffixes += 1
                    copied += len(part)
                    return Buffer(part)
                return part

            def __add__(self, other):
                return Buffer(super().__add__(other))

        for count in (5000, 10000):
            copied = suffixes = 0
            prefix = "# café\r\n".encode()
            raw = Buffer(prefix + line * count)
            result = rewrite(raw, ast.parse(raw.decode()), {"helper"})
            self.assertEqual(result, prefix + expected * count)
            if line.startswith(b"from "):
                self.assertLessEqual(suffixes, 1)  # Only the final tail.
            self.assertLessEqual(copied, 2 * len(raw), (line, count, copied))

    def test_import(self):
        self.check_growth(b"import helper\r\n", b"import src.helper as helper\r\n")

    def test_from(self):
        self.check_growth(b"from helper import value as v\r\n",
                          b"from src.helper import value as v\r\n")


class MultilineMarkdown(unittest.TestCase):
    guide = "[guide](GUIDE.md)"
    moved = "[guide](docs/GUIDE.md)"

    def links(self, text):
        return readme_links(text, {"GUIDE.md": "docs/GUIDE.md"}, ROOT / "facts.json", ROOT)

    def test_between_spans(self):
        for newline in ("\n", "\r\n"):
            for ticks in ("`", "``"):
                with self.subTest(newline=newline, ticks=ticks):
                    left = f"{ticks}first{newline}end{ticks} "
                    right = f" {ticks}next{newline}last{ticks}"
                    self.assertEqual(self.links(left + self.guide + right),
                                     left + self.moved + right)

    def test_inside_span(self):
        for prefix in ("", "1. ", "> "):
            continuation = {"": "", "1. ": "   ", "> ": "> "}[prefix]
            literal = f"{prefix}``first\r\n{continuation}` {self.guide}\r\n{continuation}last`` "
            with self.subTest(prefix=prefix):
                self.assertEqual(self.links(literal + self.guide), literal + self.moved)
        escaped = "\\`first\n" + self.guide + "\nend`"
        self.assertEqual(self.links(escaped), escaped.replace(self.guide, self.moved))

    def test_block_boundaries(self):
        for left, right in [
            ("`open\n\n", " close`"),
            ("1. `open\n2. ", " close`"),
            ("- `open\n- ", " close`"),
            ("# `title\n", " close`"),
            ("`open\n~~~md\n" + self.guide + "\n~~~\n", " close`"),
            ("`open\n", "\nclose``"),
        ]:
            with self.subTest(left=left):
                self.assertEqual(self.links(left + self.guide + right), left + self.moved + right)

    def test_quoted_fence_content(self):
        literal = "```md\n> " + self.guide + "\n```\n"
        self.assertEqual(self.links(literal + self.guide), literal + self.moved)

    def test_nested_steps(self):
        for outer, indent in [("10. Outer", "    "), ("100. Outer", "     "),
                              ("10. Outer\n    - Child", "      ")]:
            for first, second in [("1.", "2."), ("-", "-"), ("1)", "2)")]:
                with self.subTest(outer=outer, marker=first):
                    left = f"{outer}\n{indent}{first} `open\n{indent}{second} "
                    text = left + self.guide + " close`"
                    self.assertEqual(self.links(text), text.replace(self.guide, self.moved))

    def test_nested_continuation(self):
        text = "10. Outer\n    1. `open\n       " + self.guide + " close` "
        self.assertEqual(self.links(text + self.guide), text + self.moved)

    def test_list_block_boundaries(self):
        for left in ("10. Outer\n    # `title\n    ",
                     "10. # `title\n    ",
                     "10. Outer\n    - # `title\n      ",
                     "10. Outer\n    `title\n    ---\n    ",
                     "10. Outer\n    > # `title\n    > "):
            with self.subTest(left=left):
                text = left + self.guide + " close`"
                self.assertEqual(self.links(text), text.replace(self.guide, self.moved))

    def test_list_fences(self):
        for opening in ("10. Outer\n    ~~~md", "10. ~~~md"):
            literal = opening + "\n    " + self.guide + "\n    ~~~\n    "
            with self.subTest(opening=opening):
                self.assertEqual(self.links(literal + self.guide), literal + self.moved)

    def test_lazy_continuation(self):
        for prefix in ("1. ", "> "):
            with self.subTest(prefix=prefix):
                literal = prefix + "`start\n" + self.guide + "\nend` "
                self.assertEqual(self.links(literal + self.guide), literal + self.moved)

    def test_html_boundaries(self):
        for block in ("<!-- boundary -->", "<!--\ncomment\n-->", "<hr>", "<div>Title</div>\n",
                      "<details>\n<summary>Details</summary>\n</details>\n"):
            with self.subTest(block=block):
                text = f"`open\n{block}\n{self.guide} close`"
                self.assertEqual(self.links(text), text.replace(self.guide, self.moved))

    def test_comment_boundaries(self):
        for example in ("    <!--", "\t<!--", "> <!--", "1. <!--", "    ```"):
            with self.subTest(example=example):
                text = example + "\n\n" + self.guide + "\n"
                self.assertEqual(self.links(text), text.replace(self.guide, self.moved))


class MarkdownTables(unittest.TestCase):
    guide = "[guide](GUIDE.md)"
    moved = "[guide](docs/GUIDE.md)"

    def check(self, text, expected):
        files = {"GUIDE.md": "docs/GUIDE.md"}
        self.assertEqual(readme_links(text, files, ROOT / "facts.json", ROOT), expected)

    def test_reported_rows(self):
        text = "| Example |\n| --- |\n| `open |\n| [guide](GUIDE.md) close` |"
        self.check(text, text.replace(self.guide, self.moved))

    def test_separate_cells(self):
        for prefix in ("", "> ", "10. "):
            with self.subTest(prefix=prefix):
                indent = "    " if prefix == "10. " else prefix
                row = "`open | [guide](GUIDE.md) close`"
                text = prefix + row + "\r\n" + indent + ":--- | ---:\r\n" + indent + row
                self.check(text, text.replace(self.guide, self.moved))

    def test_header_and_short_rows(self):
        text = "A | B\n---|---\n`start\n[guide](GUIDE.md) end`\n"
        self.check(text, text.replace(self.guide, self.moved))

    def test_escaped_pipe_and_code(self):
        literal = "| A\\|B | C |\n| :---: | --- |\n| `a\\|[guide](GUIDE.md)` | "
        self.check(literal + self.guide + " |", literal + self.moved + " |")
        self.check("```md\n" + literal + self.guide + " |\n```",
                   "```md\n" + literal + self.guide + " |\n```")

    def test_paragraph_controls(self):
        for middle in ("a | b", "A | B\n---|---|---", "| xyz |"):
            with self.subTest(middle=middle):
                literal = "`start\n" + middle + "\n" + self.guide + " end` "
                self.check(literal + self.guide, literal + self.moved)
        text = "| A |\n| --- |\n| `code` |\n\n`start\n" + self.guide + " end` "
        self.check(text + self.guide, text + self.moved)

    def test_destination_boundary(self):
        header = "|A|B|\n|---|---|\n"
        split = header + "|[guide](GUIDE.md#part|other)|"
        self.check(split, split)

    def test_complete_destinations(self):
        header = "|A|B|\n|---|---|\n"
        complete = header + r"|[guide](GUIDE.md#part\|other)|[guide](GUIDE.md)|"
        self.check(complete, complete.replace("GUIDE.md", "docs/GUIDE.md"))
        prose = "[guide](GUIDE.md#part|other)"
        self.check(prose, prose.replace("GUIDE.md", "docs/GUIDE.md"))

    def test_short_delimiter(self):
        text = "A | B\n- | -\n`one | [guide](GUIDE.md) two`"
        self.check(text, text.replace(self.guide, self.moved))

    def test_escaped_header(self):
        text = "|A\\|B|C|\n|---|---|\n|`one|[guide](GUIDE.md) two`|"
        self.check(text, text.replace(self.guide, self.moved))

    def test_whitespace_after_table(self):
        for blank in ("    ", "\t", "   \t  "):
            with self.subTest(blank=blank):
                text = f"| A |\n| --- |\n| x |\n{blank}\n`start\n{self.guide} end`"
                self.check(text, text)
                self.check(text + " " + self.guide, text + " " + self.moved)
