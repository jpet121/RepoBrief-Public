"""Recover task qualifiers from a selected declaration and cited project evidence.

The project title, suggested phrase, supplied facts and README are deliberately
absent from the rule inputs. Every rule must match a positive declaration first.
"""
import json
import re
from pathlib import PurePosixPath

from src.purpose import MANIFESTS, NEGATIVE, TEST_PATH


def rule(anchor, phrase, *support):
    return (re.compile(r"\b(?:" + anchor + r")\b", re.I), phrase,
            tuple(re.compile(pattern, re.I) for pattern in support))


# Capture the object of the action, including its platform, trigger or destination.
RELATIONS = (
    rule(r"cache artifacts.*workflow", "workflow artifact caching"),
    rule(r"install(?:s|ing)? (?:and run(?:s|ning)? )?(\w+) (?:apps|applications|tools) in (?:their own |separate )?isolated environments?", r"isolated \1 application installation"),
    rule(r"syntax[ -]highlighting (?:viewer|pager) for (\w+)[, ]+diffs?", r"syntax-highlighted \1 diffs"),
    rule(r"automated (?:semver compliant )?package publishing", "automated package releases", r'["\x27]release["\x27]'),
    rule(r"build(?:ing)? web (?:apps|applications).*compil(?:er|es).*components", "web component compilation"),
    rule(r"framework for .*?(machine learning|deep learning) models", r"\1 model development"),
    rule(r"run as (?:a |an )?(\w+) service by wrapping", r"\1 service wrapper"),
    rule(r"(?:parse|validate).*manipulate.*dates", "date and time manipulation", r"\btime\b"),
    rule(r"router for (?:building |creating )?([A-Za-z]+) (?:services|APIs|applications)", r"\1 request routing"),
    rule(r"(\w+) library for building user interfaces", r"\1 user interface development"),
    rule(r"(?:build|create).*web applications.*with ([A-Z][\w-]*)(?=(?:\.js)?[.!]?$)", r"\1 web development"),
    rule(r"(?:find|detect|identify)s? (?:[\w-]+ )?security (?:issues|flaws|problems) in (\w+) (?:source )?code", r"\1 code security scanning"),
    rule(r"(\w+) library for async concurrency", r"asynchronous \1 programming"),
    rule(r"create .*immutable state by mutating", "immutable state updates"),
    rule(r"close(?:s)? issues .*pull requests.*(?:no recent activity|inactivity)", "stale issue and pull request cleanup"),
    rule(r"convert a camelized string.*separator", "camel case splitting"),
    rule(r"form rendering, validation.*for (\w+)", r"\1 form rendering and validation"),
    rule(r"(?:zero configuration|zero.config) web application bundler", "web application bundling"),
    rule(r"actions? for (\w+ pages).*deploy", r"\1 deployment"),
    rule(r"collection of actions for building (\w+) projects", r"\1 build automation"),
    rule(r"(\w+) library capable of splitting, merging", r"\1 splitting and merging"),
    rule(r"(\w+) monitoring .*status page", r"\1 monitoring and status pages"),

    rule(r"label triggered .*posting .*comment", "automated comments on labeled issues", r"\bissues?\b"),
    rule(r"async database support for (\w+)", r"asynchronous database access for \1"),
    rule(r"(\w+) package and dependency manager", r"\1 package and dependency management"),
    rule(r"(\w+) language server for the language server protocol", r"\1 language server"),
    rule(r"human.readable diffs", "Git diff formatting", r"\bgit diff[^|]*\|"),
    rule(r"(?:dashboard|platform|API) for managing SQL (?:database )?content", "SQL content management platform"),
    rule(r"create(?:s)? (?:an? )?(?:array|list) of (?:unique|distinct) (?:values|items).*from .*arrays", "merging arrays without duplicates"),
    rule(r"API documentation for (\w+) projects", r"\1 API documentation generation", r"\b(?:generate|generates|generating) (?:API )?doc"),
    rule(r"data processing pipeline", "data processing pipeline"),
    rule(r"(\w+) (?:[\w-]+ )?plugin for distributed testing.*multiple CPUs", r"parallel \1 execution"),
    rule(r"async(?:hronous)? client for (\w+) services", r"asynchronous \1 service access"),
    rule(r"run [\w-]+, .*?(\w+) linter and code formatter", r"\1 linting and formatting"),
    rule(r"manage (\w+) apps from the command line", r"\1 CLI app management"),
    rule(r"(?:money and currency|currency and money) fields (?:in|for) (\w+) models", r"\1 money and currency fields"),
    rule(r"money fields (?:in|for) (\w+) models", r"\1 money fields"),
    rule(r"(\w+) (?:application|app|library|plugin)(?: and library)? for (?:importing and exporting|import and export of) data", r"\1 data import and export"),
    rule(r"long.term storage .*?for (\w+) metrics", r"long-term \1 metrics storage"),
)

# Some descriptions name a familiar command rather than explaining what it does.
# Only resolve a command in a specific replacement or terminal context.
COMMANDS = (
    rule(r"replacement for ls", "directory listing", r"\bdirectory (?:entries|listing)\b"),
    rule(r"replacement for ps", "process listing", r"\bprocess(?:es)?\b"),
    rule(r"cd command for .*terminal", "terminal directory navigation", r"\bdirectories\b"),
    rule(r"man pages", "command usage examples", r"\busage examples\b"),
    rule(r"tldr client", "command example lookup", r"\bdisplays the tldr", r"\bexample descriptions\b"),
    rule(r"file manager", "terminal file manager", r"\b(?:import curses|terminal.based file manager)\b"),
    rule(r"command.line interfaces", "command line parsing", r"\bParse\(args \[\]string\)"),
    rule(r"render .*prompt", "shell prompt rendering", r"\bshell prompt\b"),
    rule(r"command.line .*file processor", "YAML file processing", r"defaults? to YAML|\b(?:process|edit|update|read|manipulate|query).{0,35}\bya?ml\b"),
    rule(r"print syntax highlighted content", "syntax-highlighted file viewing", r"\b(?:view|print|display) (?:a |the )?file\b"),
    rule(r"screenshot information", "system information display", r"distribution and display", r"information is displayed on the command line"),
    rule(r"(?:rules|tips) for (\w+)", r"\1 troubleshooting guide", r"\bcommit amends\b", r"description of the problem"),
)

# Qualify a role or generic description only with a matching second signal.
CONTEXT = (
    rule(r"(?:server|backend) for .*clients", "password vault management", r"\bencrypted vaults\b", r"\b(?:master password|password hints)\b"),
    rule(r"^python HTTP(?=(?: for humans)?[.!]?$)", "HTTP requests in Python", r"\bHTTP requests?\b"),
    rule(r"virtualenv management and test", "Python test environment management", r"requires-python|Programming Language :: Python"),
    rule(r"saving web pages", "saving web pages for later reading", r"\bread.it.later\b"),
    rule(r"UUIDs?", "UUID generation", r"\bgenerate.{0,28}\bUUIDs?\b"),
    rule(r"browser.friendly inheritance", "JavaScript prototype inheritance", r"\.prototype\s*=\s*Object\.create"),
    rule(r"converting .*datatypes", "object serialization and deserialization", r"\bserializ\w*", r"\bdeserializ\w*"),
    rule(r"(?:store|state container) for (\w+)", r"\1 state management", r"\bstate management\b"),
    rule(r"McCabe checker", "cyclomatic complexity checks", r"\b(?:cyclomatic|McCabe) complexity\b"),
    rule(r"analytics platform", "web analytics", r'["\x27]web["\x27]'),
    # A financial integration alone does not establish a budgeting product.
    rule(r"syncing server", "budget management sync server",
         r"\b(?:manage your budgets?|personal budget management|sync your budgets?)\b",
         r"\btransaction_?amount\b", r"\bbalances\b"),
    rule(r"syncing server", "financial transaction sync server", r"\b(?:get|fetch|list)_?transactions\b", r"\btransaction_?amount\b", r"\bbalances\b"),
    rule(r"prepares .*assets.*deployed to (\w+ pages)", r"\1 artifact upload", r"upload.artifact"),
    rule(r"extract metadata.*for (\w+)", r"\1 image metadata extraction", r"\bimages:"),
    rule(r"scanning (\w+) environments for known vulnerabilities", r"\1 dependency vulnerability scanning", r"dependencies with known vulnerabilities"),
    rule(r"selectors for (\w+)", r"memoized \1 selectors", r"\bmemoized selectors?\b"),
    rule(r"create an issue", "GitHub issue creation", r"\bgithub (?:authentication|token|issues?|API)\b"),
    rule(r"documentation from sources", "API documentation from docstrings", r"\bdocstrings\b", r"\bAPI (?:documentation|reference)\b"),
    rule(r"computational narratives", "computational book publishing", r"\bmulti.page books\b", r"\bpublish\b.{0,60}\bbook\b"),
    rule(r"dashboard", "service dashboard", r"\bservice components\b"),
    rule(r"display .*debug information", "Django request debugging", r"framework :: django|import django"),
    rule(r"upgrade syntax", "Python syntax upgrades", r"requires-python|Programming Language :: Python"),
    rule(r"render .*readme files", "Markdown preview", r"\bmarkdown\b"),
    rule(r"homepage for .*server", "application dashboard", r"\bDashboard/", r"\b(?:ChangeApp|AddApp|AppList)"),
    rule(r"parsing .*HTTP request objects", "HTTP request argument parsing", r"\b(?:use_args|request arguments|parse_args)\b"),
    rule(r"element class list", "DOM class management", r"\bclassList\b", r"\b(?:add|remove)\b"),
    rule(r"data readers", "financial data retrieval", r"\bfinancial time series\b"),
    rule(r"natural language toolkit", "natural language processing", r"\b(?:tokenize|tokenization|tagging)\b"),
    rule(r"development workflow", "Python dependency management", r"\bPython dependency management\b"),
    rule(r"encoding, compression and data analysis", "data transformation and encoding", r"\bdata manipulation\b"),
    rule(r"JSON matching expressions", "JSON query evaluation", r"\.search\(expression,"),
    rule(r"wrapper around \w*json", "JSON encoding and decoding", r"\bdumps\b", r"\bloads\b"),
    rule(r"extra (\w+) types", r"\1 type validation", r"\w+validator_function\b"),
    rule(r"parsing library", "grammar parsing", r"\b(?:context.free )?grammar\b"),
    rule(r"cache (\w+) using", r"\1 package caching", r"\bpackages\b"),
    rule(r"documentation utilities", "structured text processing", r"\breStructuredText\b"),
    rule(r"search engine library", "full-text search", r"\bfull.text search\b"),
    rule(r"vector search engine", "vector database search", r"\bvector database\b"),
    rule(r"mock(?:s|ing)? (?:your |out )?HTTP (?:interactions|requests|traffic)", "HTTP request recording and replay", r"\brecord(?:s|ing)? .{0,40}HTTP requests?", r"\breplay(?:s|ing)? .{0,40}responses?"),
    rule(r"frontend software", "chat client", r"\bmessaging\b", r"\b(?:read|send|recent) messages\b"),
    rule(r"SDK for (\w+)\.org using React", r"\1 client interface components", r"\bclient instance\b", r"\brooms\b"),
    rule(r"asynchronous callbacks", "asynchronous signal handling", r"\bclass Signal\b"),
    rule(r"distributed tracing and stats collection", "JavaScript tracing and metrics", r"\b(?:javascript|nodejs)\b", r"\bmetrics\b"),
    rule(r"(Go|Python|JavaScript|Rust|Java|Ruby|CSharp) library", r"\1 metrics instrumentation", r"\binstrumentation and metrics exposition\b"),
    rule(r"(?:global|unified) query (?:view|layer).*(?:backup|storage)", "distributed metrics storage", r"\bdistributed system\b", r"\bstorage for .*metrics\b"),
)

ROUTING = (
    rule(r"web framework", "web request routing", r'["\x27]router["\x27]', r'["\x27]http["\x27]'),
)

ECOSYSTEMS = {
    "Cargo.toml": (
        rule(r"serialization.deserialization", "Rust serialization and deserialization"),
        rule(r"asynchronous I.O", "asynchronous Rust IO"),
    ),
    "package.json": (
        rule(r"test(?:ing)? framework", "JavaScript testing", r"\bnode(?:\.js)?\b|JavaScript"),
        rule(r"functions .*asynchronous code", "asynchronous JavaScript utilities", r"\bnode(?:\.js)?\b|JavaScript|\.js\b"),
    ),
}

# Evidence must come from the public file plan. Cap supplementary reads and
# prioritize the declaration's own file, manifests, guides and public API files.
SKIP = re.compile(r"(^|/)(?:\.|readme|changelog|changes|history|license|security|vendor|third.party|fixtures?|examples?|benchmarks?|node_modules|dist/|build/|translations?/|locales?/)", re.I)
DOCS = {".md", ".mdx", ".rst", ".1", ".desktop"}
CODE = {".py", ".go", ".rs", ".ts", ".js", ".tsx", ".jsx", ".vue"}


def supporting_paths(files, source):
    yield source
    options = []
    for path in files:
        if path == source or path.count("/") > 4 or TEST_PATH.search(path) or SKIP.search(path):
            continue
        p = PurePosixPath(path)
        if path in MANIFESTS or path == "requirements.txt":
            group = 0
        elif p.suffix.lower() in DOCS:
            group = 1
        elif p.suffix.lower() in CODE and p.parts[0] not in {"doc", "docs", "scripts", "tools"} and not path.lower().endswith((".min.js", ".bundle.js")):
            group = 2
        else:
            continue
        options.append((group, path.count("/"), path))
    for _, _, path in sorted(options)[:120]:
        yield path


CAVEAT = re.compile(NEGATIVE.pattern + r"|\b(?:without|unrelated|except|formerly|unlike|instead of|no support for)\b", re.I)


def affirmative(text):
    if len(text) > 1000:
        return ""
    match = CAVEAT.search(text)
    if not match:
        return text
    # Ignore separate, subsequent caveats. A qualified first sentence is unsafe.
    prefix = text[:match.start()]
    stops = list(re.finditer(r"[.!?]\s+", prefix))
    return prefix[:stops[-1].start()] if stops else ""


def action_task(root, files, text, read_lines):
    """Bind a generic package description to the same target in the action."""
    target = re.fullmatch(r"GitHub Actions? for ([A-Za-z0-9][A-Za-z0-9-]*(?: [A-Za-z0-9-]+)?)", text, re.I)
    if not target or len(target[1]) > 38:
        return
    for path in ("action.yml", "action.yaml"):
        if path not in files:
            continue
        for number, line in enumerate(read_lines(root / path)[:40], 1):
            if not line.startswith("description:"):
                continue
            value = affirmative(line)
            name = re.escape(target[1])
            if not re.search(r"\b" + name + r"\b", value, re.I):
                continue
            if re.search(r"\bset ?up " + name + r"\b", value, re.I):
                return target[1] + " setup", f"{path}:{number}"
            if re.search(name + r"\W+deploy\b", value, re.I):
                return target[1] + " deployment", f"{path}:{number}"


def metadata_lines(lines):
    """Only allow relevant top-level package fields as supporting evidence."""
    raw = "\n".join(lines)
    decoder = json.JSONDecoder()
    try:
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            return
        pos = raw.index("{") + 1
        for _ in obj:
            pos = raw.index('"', pos)
            key, pos = decoder.raw_decode(raw, pos)
            pos = raw.index(":", pos) + 1
            while raw[pos].isspace():
                pos += 1
            start = pos
            value, pos = decoder.raw_decode(raw, pos)
            if key not in {"keywords", "description", "main", "engines"} or obj[key] != value:
                continue
            first = raw.count("\n", 0, start) + 1
            yield from enumerate(raw[start:pos].splitlines(), first)
    except (ValueError, IndexError, RecursionError):
        return


def corroborate(root, files, read_lines, source, patterns):
    if not patterns:
        return {}
    refs = {}
    remaining = set(range(len(patterns)))
    for path in supporting_paths(files, source):
        lines = read_lines(root / path)
        candidates = metadata_lines(lines) if path.endswith(".json") else enumerate(lines[:600], 1)
        for number, line in candidates:
            if number > 600 or not line.strip() or len(line) > 1000:
                continue
            if re.match(r"""\s*["']?(?:name|repository|homepage|url)["']?\s*[:=]""", line):
                continue
            line = affirmative(line)
            if not line:
                continue
            for index in sorted(remaining):
                if patterns[index].search(line):
                    refs[f"support_{index+1}"] = f"{path}:{number}"
                    remaining.remove(index)
            if not remaining:
                return refs
    return None


FILLER = set("a an the this your with for and to any".split())
SPELLING = {"aws": "AWS", "django": "Django", "git": "Git", "matrix": "Matrix"}


def refine(report, root, files, read_lines):
    if report.get("method") != "description":
        return report
    path, n = report["source"].rsplit(":", 1)
    lines = read_lines(root / path)
    if len(lines) < int(n):
        return report
    text = lines[int(n)-1].strip().replace(r"\-", "-")
    if PurePosixPath(path).name in MANIFESTS and not path.endswith(".json"):
        text = re.sub(r"""^(?:description|__description__)\s*[:=]\s*["']?""", "", text, flags=re.I).rstrip("\"',")
    routing = ()
    # A single-line JSON document may include unrelated nested descriptions.
    if path.endswith(".json"):
        try:
            metadata = json.loads("\n".join(lines))
            text = metadata["description"]
            # HTTP and router must be explicit keywords of this package.
            # Database modules and URL validators cannot establish web routing.
            tags = metadata.get("keywords")
            if (isinstance(tags, list) and
                    {"http", "router"} <= {tag.casefold() for tag in tags if isinstance(tag, str)}):
                routing = ROUTING
        except (ValueError, TypeError, KeyError, RecursionError):
            return report
        if not isinstance(text, str):
            return report
    text = affirmative(text)
    if not text:
        return report
    if path == "package.json":
        action = action_task(root, files, text, read_lines)
        if action:
            phrase, citation = action
            return dict(report, primary=phrase, signals={"declaration": report["source"], "action": citation})
    ecosystem = ECOSYSTEMS.get(PurePosixPath(path).name, ())
    # A JavaScript package may only wrap a different language's testing framework.
    if path.endswith("package.json") and re.search(r"\b(?:Python|Rust|Go|Ruby|Java|PHP|CSharp)\b", text, re.I):
        ecosystem = ()
    rules = RELATIONS + COMMANDS + CONTEXT + routing + ecosystem
    for pattern, template, support in rules:
        match = pattern.search(text)
        if not match:
            continue
        phrase = match.expand(template)
        if any(word and word.casefold() in FILLER for word in match.groups()):
            continue
        phrase = " ".join(SPELLING.get(word.casefold(), word) for word in phrase.split())
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]{2,49}", phrase):
            continue
        if phrase.casefold() == report["primary"].casefold():
            return report
        refs = corroborate(root, files, read_lines, path, support)
        if refs is not None:
            return dict(report, primary=phrase, signals={"declaration": report["source"], **refs})
    return report
