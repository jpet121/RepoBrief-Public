"""Find a task in project-level declarations, without executing the project."""
import ast
from html import unescape
import json
import re
from pathlib import PurePosixPath

TEST_PATH = re.compile(r"(^|[._/-])(tests?|specs?|qualification|probes?|benchmarks?)([._/-]|$)", re.I)
NEGATIVE = re.compile(r"\b(?:not|never|unsupported|deprecated|no longer|cannot|\w+n['’]t)\b", re.I)

MANIFESTS = ("action.yml", "action.yaml", "pyproject.toml", "Cargo.toml",
             "package.json", "composer.json", "setup.cfg", "setup.py")


def sources(name, files):
    """Prioritize the root. Ignore dependencies and unrelated workspace packages."""
    stem = name.casefold()
    for path in MANIFESTS:
        if path in files:
            yield path
    ordered = sorted(files)
    yield from package_sources(ordered, stem)
    for path in ("index.html", "doc.go", "VISION.md", "docs/index.md"):
        if path in files:
            yield path
    yield from supplemental_sources(ordered, stem)


def package_sources(ordered, stem):
    for path in ordered:
        if path.count("/") > 2 or path.startswith("."):
            continue
        p = PurePosixPath(path)
        if len(p.parts) == 1 and p.suffix in {".psd1", ".nuspec", ".csproj"}:
            yield path
        elif (p.parent.name.casefold() == stem and
              p.parent.parent.as_posix() in {".", "packages", "src"} and
              (p.name in MANIFESTS or p.name == "__version__.py" or
               p.name.casefold() == stem + ".csproj")):
            yield path
        elif (p.name.casefold() in {stem + ".1", stem + ".1.in"} and
              p.parent.as_posix() in {".", "doc", "docs", "man", "man/man1"}):
            yield path


def supplemental_sources(ordered, stem):
    for path in ordered:
        if path.startswith(".") or path.count("/") > 3:
            continue
        p = PurePosixPath(path)
        if any(part.casefold() in {"tests", "test", "vendor", "fixtures", "examples", "node_modules", "third_party"}
               or part.startswith(".") for part in p.parts[:-1]):
            continue
        if p.name.lower() in {"doc.go", "vision.md", "index.md"}:
            continue
        if len(p.parts) == 1 and p.suffix.lower() in {".md", ".rst"}:
            if p.stem.lower() not in {"readme", "security", "code_of_conduct", "changelog", "changes", "history", "releases"}:
                yield path
        elif p.name.casefold() == stem + ".desktop":
            yield path
        elif p.name.lower() in {"assemblyinfo.cs", "appxmanifest.xml", "package.appxmanifest"}:
            if stem in (part.casefold() for part in p.parts[:-1]) or len(p.parts) == 1:
                yield path
        elif "/" not in path and (path.casefold() == stem + ".c" or
                                path.endswith(".go") and not path.endswith("_test.go") and path != "doc.go"):
            yield path


def descriptions(path, lines, name=""):
    kind = path.lower()
    if kind.endswith((".desktop", "assemblyinfo.cs", "appxmanifest.xml", ".appxmanifest")):
        yield from app_description(lines)
    elif kind.endswith((".md", ".rst")):
        yield from project_intro(lines, name)
    elif PurePosixPath(path).name == "setup.py":
        yield from setup_description(lines)
    elif path.endswith(".json"):
        yield from json_description(lines)
    elif path.endswith((".go", ".c", ".html")):
        yield from source_intro(path, lines)
    elif path.endswith((".1", ".1.in")):
        yield from manual_name(lines)
    else:
        yield from metadata(path, lines)


def app_description(lines):
    for n, line in enumerate(lines, 1):
        match = re.search(r'(?:^Comment=|AssemblyDescription\("([^"]+)"|<Description>([^<]+)</Description>)', line, re.I)
        if match:
            yield n, unescape(match[1] or match[2] or line.partition("=")[2])
            return


def project_intro(lines, name, limit=40):
    intro = re.compile(r"^" + re.escape(name) + r"\s+(?:is (?:an?|the)|provides|offers|lets you)\s+(.+)", re.I)
    for n, line in enumerate(lines[:limit], 1):
        match = intro.match(line.strip().replace("**", "").replace("`", ""))
        if match and not re.search(r"\b(?:maintain|community|contributors?|repository|member|monorepo|development status)\b", match[1].split(",")[0], re.I):
            yield n, match[1]


def setup_description(lines):
    # Only setup() describes the package.
    try:
        tree = ast.parse("\n".join(lines))
    except (SyntaxError, ValueError, RecursionError):
        return
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        if getattr(call.func, "id", getattr(call.func, "attr", None)) != "setup":
            continue
        for arg in call.keywords:
            if arg.arg == "description" and isinstance(arg.value, ast.Constant) and isinstance(arg.value.value, str):
                yield arg.value.lineno, arg.value.value


def json_description(lines):
    raw = "\n".join(lines)
    try:
        doc = json.loads(raw)
    except (ValueError, RecursionError):
        return
    text = doc.get("description") if isinstance(doc, dict) else None
    if not isinstance(text, str) or not text:
        return
    # Skip nested values and use the last matching top-level key.
    decoder = json.JSONDecoder()
    pos = raw.index("{") + 1
    while True:
        pos = raw.index('"', pos)
        key, pos = decoder.raw_decode(raw, pos)
        pos = raw.index(":", pos) + 1
        while raw[pos].isspace():
            pos += 1
        if key == "description":
            start = pos
        _, pos = decoder.raw_decode(raw, pos)
        while raw[pos].isspace():
            pos += 1
        if raw[pos] == "}":
            break
    yield raw.count("\n", 0, start) + 1, text


def source_intro(path, lines):
    limit = 2 if path.endswith(".c") else 40
    for n, line in enumerate(lines[:limit], 1):
        if path.endswith(".html"):
            m = re.search(r'<meta name="description" content="([^"]+)"', line, re.I)
            if m:
                yield n, m[1]
        elif re.match(r"(?:// )?Package \w+ |/\* \S+ -- ", line):
            yield n, line.split(" -- ", 1)[-1]


def manual_name(lines):
    for n, line in enumerate(lines, 1):
        if not re.match(r'^\.S[hH]\s+"?NAME\b', line):
            continue
        for j, raw in enumerate(lines[n:n + 4], n + 1):
            if raw.startswith(".Nd ") or " - " in raw.replace("\\-", "-"):
                yield j, raw.removeprefix(".Nd ").replace("\\-", "-").split(" - ", 1)[-1]
                return


def yaml_scalar(lines, n):
    for j, raw in enumerate(lines[n:], n + 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw.startswith(" ") and not re.match(r"\s*[\w-]+:", raw):
            yield j, raw.strip(" '\"")
        break


def metadata(path, lines):
    section = ""
    for n, line in enumerate(lines, 1):
        if line.startswith("["):
            section = line.strip()
        if path.endswith(".toml") and section not in {"[project]", "[package]", "[tool.poetry]", "[workspace.package]"}:
            continue
        if path.endswith(".cfg") and section != "[metadata]":
            continue
        if path.endswith((".yaml", ".yml")) and line.startswith(" "):
            continue
        m = re.match(r"\s*(?:(?:description|__description__)\s*[:=]|<Description>)\s*(.*)", line, re.I)
        if m:
            value = m[1].strip(" '\"(")
            if path.endswith((".yaml", ".yml")) and value in {"", ">", "|", ">-", "|-"}:
                yield from yaml_scalar(lines, n)
                continue
            multiline = line.rstrip().endswith(('"' * 3, "'" * 3, "("))
            if not value and n < len(lines) and multiline:
                yield n + 1, lines[n].strip(" '\"")
            elif value:
                yield n, value


# Task nouns and modifier boundaries.
HEAD = re.compile(r"""(?<!-)\b(?:analysis|analytics|automation|bundler|capture|checker|client|
    command(?!-)|compiler|conversion|debugger|detection|downloader|editor|emitter|finder|
    formatter|framework|generator|highlighting|interfaces?|library|management|manager|
    meter|monitor|multiplexer|optimization|pager|parser|processing|publishing|router|
    runner|search|server|testing|tool|validation|viewer|visualization|wrapper|models|editing|IO|
    applications|hooks|bars|comparison|sorting|monitoring|storage|backup|scheduler|reader|frontend|backend|language|engine|database|launcher|platform|service|concurrency|linter|aggregator)(?!-)\b""",
    re.I | re.X)
STOP = set("""a an the is of that and or for in with on to as by from using provides
    implements generic simple open-source free rich modern powerful easy advanced
    maintainable high-level next-generation generation feature-rich multi-language powered guerrilla complex
    correct expressive fast interactive composable minimalist extensible based next opinionated automated
    building creates install run your this uncompromising smarter friendly
    user-friendly human-friendly compliant performance progressive great small""".split())


# Packaging alone cannot establish purpose.
CONTAINER = r"(?:APIs?|toolkits?|tools?|utilit(?:y|ies)|librar(?:y|ies)|packages?|applications?|frameworks?|plugins?|modules?|actions?|scripts?|apps?|programs?)"
PURPOSE = re.compile(rf"\b{CONTAINER}\s+(?:designed\s+)?(?:for|to|that helps you|that lets you|that)\s+(.+)", re.I)
ACTION = re.compile(
    r"^(?:[a-z]+ing|display|play|share|add|cache|analyze|build|check|collect|compare|convert|create|deploy|"
    r"close|compute|control|decode|encode|prepare|download|edit|export|extract|find|format|generate|import|install|list|manage|"
    r"strip|remove|split|join|replace|merge|compress|resize|login|match|monitor|parse|publish|read|render|run|save|search|send|show|sort|store|sync|"
    r"analyse|audit|fetch|inspect|measure|package|scan|schedule|test|track|transform|update|upgrade|upload|validate|view|write)\b", re.I)
FILLER = set("correct blazing highly next a an the your our simple lightweight powerful reliable automatic modern fast easy flexible optional robust very expressive pretty intuitive friendly fully safely extremely customizable trusted delightful minimal comprehensive".split())


def compact(text):
    """Keep a short source clause intact. Never truncate a longer one mid-object."""
    text = re.split(r"[,;:!?()<>]|\s+(?:that|which|where|using|written|based|inspired|designed|powered|compatible|with support)\b",
                    text, maxsplit=1, flags=re.I)[0]
    words = [w for w in text.strip(" .").split() if w.lower() not in FILLER]
    if any(w.lower() in {"this", "it", "something", "anything", "everything"} for w in words):
        return
    while words and words[0].lower() in {"and", "or", "more", "most"}:
        words.pop(0)
    if not 2 <= len(words) <= 6:
        return
    if words[-1].lower() in (STOP - {"interactive"}) | {"it", "another", "into", "against", "via", "is", "are", "was", "than"}:
        return
    result = " ".join(words)
    if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 -]{2,49}", result):
        return result


def task_clause(text):
    """Keep the object of a short task instead of stopping at an earlier noun."""
    # Keep all targets before a PATH update.
    install = re.match(r"^set ?up (?:a specific version of )?(?:the )?(.+?) and add\b", text, re.I)
    if install and not re.search(r"\b(?:then|to|with|for)\b", install[1], re.I):
        if result := compact(re.sub(r" environment$", "", install[1], flags=re.I) + " setup"):
            return result
    # Keep the target, not the version.
    setup = re.match(r"^(?:set ?up|install)\b.*?\bversion of ([\w-]+)(?=$|[ ,])", text, re.I)
    if setup and setup[1].lower() not in STOP | {"each", "any", "some", "this", "it"}:
        return compact(setup[1] + " setup")

    # Both roles share a platform.
    pair = re.fullmatch(r"([\w -]+) ([\w-]+)/([\w-]+) (?:framework|library)", text)
    if pair:
        return compact(f"{pair[1]} {pair[2]} and {pair[3]}")

    # Keep the validation criterion.
    check = re.match(r"^(?:ensure|verify|check) (?:that )?(?:your |the )?([\w-]+(?: [\w-]+){0,2}) (?:matches|follows|conforms to|complies with) (?:the )?([\w-]+(?: [\w-]+){0,2})", text, re.I)
    if check and not set(check[2].lower().split()) & STOP:
        if term := compact(f"{check[1]} validation against {check[2]}"):
            return term
        return compact(f"{check[1]} validation")

    # Keep the instrument for generic objects.
    action = re.fullmatch(r"(\w+) (.+?) (using|to|via) (.+)", text, re.I)
    if action and ACTION.match(action[1]) and re.fullmatch(r"(?:simple )?(?:scripts?|commands?|files?|data|messages?)", action[2], re.I):
        return compact(text.replace(" using ", " with "))

    purpose = re.search(r"\b(?:panels|tools|utilities|modules|plugins) (?:that|to) (.+)", text, re.I)
    if purpose and ACTION.match(purpose[1]):
        return compact(re.split(r"\s+(?:about|from|with|using)\b", purpose[1], maxsplit=1)[0])

    return nominal_task(text)


def nominal_task(text):
    text = re.sub(r"\bthat (?:enables|allows|provides) ", "provides ", text, flags=re.I)
    lead = re.split(r"\s+(?:that|which|where|with|via|using|written|designed|implemented)\b|[,;]",
                    text, maxsplit=1, flags=re.I)[0]
    lead = re.sub(r"^.*?\b(?:allows|enables|offers|provides|is)\s+", "", lead, flags=re.I)
    lead = re.sub(r"^(?:(?:high[ -]level|production-ready|self-hosted|[\w-]+-based|and|an?|the) )+", "", lead, flags=re.I)
    lead = re.sub(r"\s+(?:application|utility|tool|library)$", "", lead, flags=re.I)
    if re.search(r"\b(?:control|management|automation|processing) of ", lead, re.I):
        return compact(lead)
    # Ignore trailing examples.
    if re.search(r"\b(?:system|shortener|converter|compressor|encoder|decoder|scheduler|simulator|renderer|aggregator|optimizer|generator|extractor|analyzer|visualizer)s?$", lead, re.I):
        if not re.search(r"\b(?:or|and|for|from|by|of|to|in)\b", lead, re.I) and not ACTION.match(lead):
            return compact(lead)
    if re.search(r"\b(?:parsing|serialization|execution|processing|conversion|generation|"
                 r"shortening|simulation|compression|rendering|synchronization|"
                 r"transcription|extraction|scheduling|indexing)$", lead, re.I):
        if not ACTION.match(lead) and not re.search(r"\b(?:and|or|to|for|in|of|from|by)\b", lead, re.I):
            return compact(lead)
        if re.search(r"\b\w+(?:ing|[st]ion) and \w+(?:ing|[st]ion)$", lead, re.I):
            return compact(lead)


def disclaimed(text):
    first = re.split(r"[.!?](?:\s|$)", text, maxsplit=1)[0]
    # Availability conditions can qualify valid claims.
    if re.match(r"^(?:returns? true if|check (?:if|whether))\b", first, re.I):
        first = re.split(r",\s+and\b", first, maxsplit=1, flags=re.I)[0]
    if re.search(r"\breplacement, in case\b", first, re.I):
        first = first.split(",")[0]
    return NEGATIVE.search(first)


def phrase(text):
    if disclaimed(text):
        return
    text = re.sub(r"^(?:// )?Package \S+ (?:provides|implements|is) ", "", text, flags=re.I)
    text = re.sub(r"\b([\w-]+)\.js\b", r"\1", text[:400], flags=re.I).replace("I/O", "IO")
    text = re.sub(r"\b([A-Z]{2,})/(\d+)\b", r"\1 \2", text)
    text = re.sub(r"\b(\w+)/(\w+)\b(?! framework)", r"\1 and \2", text, flags=re.I)
    text = re.sub(r"\s*\([^()]+\)\s*", " ", text).strip()
    text = re.sub(r"\b(\w+)_(?=\w)", r"\1 ", text)
    text = re.sub(r"^(?:a |an )?(?:minimalist|simple|modern|fast|extensible|intuitive|powerful),\s+", "", text, flags=re.I)
    text = re.split(r"[.!?](?:\s|$)", text)[0]
    text = re.split(r",\s+(?:but|in case)\b", text, flags=re.I)[0]
    if re.search(r"\bwithout\b", text.split(", and ")[0], re.I):
        return
    if TASK.search(text) or HEAD.search(text):
        text = re.sub(r"\s+for humans$", "", text, flags=re.I)
    # Keep the object of a checker or wrapper.
    role = re.search(r"\b(checker|validator|parser|viewer|renderer|generator|wrapper|bindings?) (?:of|around|for) ([\w-]+(?: [\w-]+){0,3})$", text, re.I)
    if role and not set(role[2].lower().split()) & STOP:
        if role[1].lower() in {"wrapper", "binding", "bindings"}:
            return compact(text)
        if " of " in role[0].lower():
            return compact(role[2] + " " + role[1])
    if term := task_clause(text):
        return term
    # Generic targets need a verb.
    build = re.search(r"\bfor (building [\w-]+ (?:projects|packages|images|binaries))\b", text, re.I)
    if build:
        return build[1]
    if term := coordinated_action(text):
        return term
    text = re.split(r",\s+and\b", text, flags=re.I)[0]
    return explicit_purpose(text) or action_or_subject(text)


def coordinated_action(text):
    # A list may share one destination.
    if "," in text and ACTION.match(text):
        destination = re.search(r"\b(to|into|on) (?:the )?([\w-]+)$", text)
        if destination and not re.search(r"\band\b", text.split(",")[0]):
            first = text.split(",")[0]
            if not re.fullmatch(r"\w+", first):
                if term := compact(first + " " + destination[0]):
                    return term
    verbs = re.match(r"^([A-Za-z]+)(?:, [a-z]+)*,? and ([a-z]+) (.+)$", text)
    if verbs and "," in text and ACTION.match(verbs[1]) and ACTION.match(verbs[2]) and not re.search(r"\b(?:not|never|without)\b", verbs[3], re.I):
        joined = compact(f"{verbs[1]} and {verbs[2]} {verbs[3]}")
        if joined:
            return joined


def explicit_purpose(text):
    purpose = PURPOSE.search(text)
    if purpose and (ACTION.match(purpose[1]) or re.match(r"^[a-z]+s (?:a|the|your) ", purpose[1], re.I)):
        clause = re.sub(r"^building (?:complex |rich )?", "", purpose[1], flags=re.I)
        term = compact(clause)
        if not term:
            term = compact(re.split(r"\s+(?:to|from|with|into|over|by)\s+", clause, maxsplit=1, flags=re.I)[0])
        if term:
            if "framework for building" in text.lower() and term.lower().endswith(" applications"):
                return term[:-1] + " framework"
            return term


def action_or_subject(text):
    # Setup descriptions may wrap after the object.
    setup = re.match(r"set ?up (?:a specific version of )?(?:the )?([\w-]+(?: [\w-]+)?) and\b", text, re.I)
    if setup:
        return setup[1] + " setup"
    predicate = re.match(r"(?:check|determine|test) (?:whether|if) (.+)", text, re.I)
    if predicate and re.search(r"\b(?:was|another|or)\b", predicate[1], re.I):
        return compact(predicate[1])
    normalized = normalize_action(text)
    if normalized:
        return normalized
    if predicate:
        return compact(predicate[1])
    if ACTION.match(text) or re.match(r"^(?:[A-Z][a-z]+s|[a-z]+ly [a-z]+) (?:a |the |your )", text):
        for clause in (text, re.split(r"\s+(?:for|from|by|with|into|over|like|as)\s+", text, maxsplit=1, flags=re.I)[0]):
            if task := compact(clause):
                return task
    return subject_or_complement(text)


def subject_or_complement(text):
    subject = re.search(r"\b(?:language|platform|interface|utility|server) for (.+)", text, re.I)
    if subject:
        obj = re.split(r"\s+(?:with|that|using|written|to|by)\s+", subject[1], maxsplit=1, flags=re.I)[0]
        if term := compact(obj):
            if subject[0].lower().startswith("server for ") and len(term) <= 38:
                return "server for " + term
            return term
    term = noun_phrase(text)
    if term:
        return term
    complement = re.search(r"\bfor ((?:[a-z]+ing|async|asynchronous) .+)", text, re.I)
    if complement:
        return compact(complement[1])
    return short_subject(text)


def short_subject(text):
    """Accept a bounded description, not a fragment of a longer sentence."""
    text = re.sub(r"^.*?\s(?:is|implements|provides) (?:an? |the )", "", text, flags=re.I)
    text = re.sub(r"^(?:[\w.-]+[:,] |/[*] |// )", "", text)
    if re.search(r"\b(?:monorepo|example|entry point|recommended|miscellaneous|misc|fixture|documentation for|the project|maintenance mode|volunteers|maintainer|clone|contributing|contributors|around)\b", text, re.I):
        return
    term = compact(text)
    if not term:
        term = compact(re.split(r"\s+(?:with|by|over|like|implemented|called)\s+", text, maxsplit=1, flags=re.I)[0])
    if not term or re.match(r"^(?:by|in|on|the|for|as|to|from|and|or|of|brings|uses|requires) ", term, re.I):
        return
    if re.search(rf"\b{CONTAINER}$|^\S+ in \S+$", term, re.I):
        subject = re.sub(rf"\s+{CONTAINER}$", "", term, flags=re.I)
        if subject != term and re.search(r"\b\w+(?:ing|tion|ment)\b", subject, re.I):
            return compact(subject)
        return
    if re.search(r"\b(?:[a-z]{3,}(?:ing|tion|ment|ance|ers?|ors?|ware|ics|ity|ism|s)|system|development|interface|shell|runtime|environment|format|suite|base|for)\b", term, re.I):
        return term


def normalize_action(text):
    for pattern, replacement in (
        (r"\binstall and run (\w+) applications\b", r"\1 application installation"),
        (r"\b(\w+) package and project manager\b", r"\1 package management"),
        (r"\b(\w+) HTTP for\b", r"\1 HTTP"),
        (r"\bautomate (\w+) and (\w+ publishing)\b", r"\1 and \2"),
        (r"\b(\w+)/(\w+) framework\b", r"\1 and \2"),
        (r"\b(?:find|search) (?:entries|files) in the filesystem", r"filesystem search"),
        (r"\b(\w+) with elevated permissions", r"elevated \1"),
        (r"\b(?:run|call) a function (?:exactly one time|once)", r"single function invocation"),
        (r"\b(\w+)\.(\w+) replacement", r"\1 \2 replacement"),
        (r"\b(?:set ?up|install) (?:a |an )?(?:specific version of )?([\w-]+) (?:environment|and add)", r"\1 setup"),
        (r"\b(?:check if|returns? true if).*?\b(?:is an? |inside (?:a )?)([\w-]+(?: [\w-]+){0,3})\s*(?:$|[,(])", r"\1 detection"),
        (r"\breturns? true if (?:the given )?(\w+) is (\w+)(?:,|$)", r"\2 \1 detection"),
        (r"\b(?:sort|format|validate|render|inspect|compare) [\w-]+(?: [\w-]+)?(?=[.,<]|$)", r"\g<0>"),
        (r"\bcheckout (?:a )?([\w-]+) repository", r"\1 repository checkout"),
        (r"\brun (?:your )?([\w-]+ [\w-]+) locally", r"local \1"),
        (r"\b(?:UI|wrapper|replacement|alternative) for (?:[\w-]+ API|[\w-]+)\b", r"\g<0>"),
        (r"\b(?:build|create)s? (?:a )?(\w+) from (\w+) files", r"\2 \1 creation"),
        (r"\b(?:build|create)s? (?:great )?(CLI|API)s?\b", r"\1 development"),
        (r"\b(\w+) and (\w+) (manager|management|analytics|monitoring)\b", r"\g<0>"),
        (r"\b(type|syntax|style|version) check\b", r"\1 checking"),
        (r"\b(\w+) and (data-structures|algorithms)\b", r"\1 and \2"),
    ):
        m = re.search(pattern, text, re.I)
        if m:
            return m.expand(replacement).replace("data-structures", "data structures")


def noun_phrase(text):
    # Keep qualifiers that identify the ecosystem.
    for head in HEAD.finditer(text):
        words = [head[0]]
        prefix = re.split(r"[^a-zA-Z0-9 -]", text[:head.start()])[-1]
        for word in reversed(prefix.split()[-3:]):
            if word.lower() in STOP or not word[0].isalpha():
                break
            words.insert(0, word)
        candidate = " ".join(words)
        if re.search(r"\b(?:command-line|command line|cli) tool$", candidate, re.I):
            continue
        if len(words) < 2 or candidate.lower() in {"web apps", "build tool"}:
            continue
        if re.fullmatch(CONTAINER, head[0], re.I) and (
            len(words) == 2 and words[0].lower() in {"lightweight", "js", "javascript", "java", "python", "little"}
            or "recommended" in candidate.lower()
        ):
            continue
        qualifier = re.match(r" for ([A-Za-z][\w-]*(?: [A-Z][\w-]*)?)$", text[head.end():])
        if qualifier and qualifier[1].lower() not in STOP | {"everyone", "humans"}:
            qualified = candidate + qualifier[0]
            if len(qualified) <= 49:
                return qualified
        if " and " in text and head[0].lower() in {"library", "framework"}:
            pair = re.search(r"\b([a-z]+ and [a-z]+) " + head[0] + r"\b", text, re.I)
            if pair and not set(pair[1].lower().split(" and ")) & STOP:
                return pair[0]
        return candidate


WRAPPER = re.compile(rf"(?:{CONTAINER}|projects?|components?|interfaces?|platforms?)", re.I)
TASK = re.compile(r"\b(?:\w{3,}(?:tion|sion|ment|ing)|\w{3,}(?:izer|alyser|ifier|eller)|"
                  r"ORM|SDK|protocol|codec|cache|proxy|queue|dashboard|converter|"
                  r"serializer|validator|adapter|driver|player|database|terminal|shell)s?\b", re.I)


def alternatives(text):
    """Consider complete source clauses before accepting an isolated noun."""
    if disclaimed(text):
        return
    text = re.sub(r"(?<=[a-zA-Z])\.(?=[A-Za-z])", " ", text[:400])
    text = re.split(r"[.!?](?:\s|$)|[,;]|\s+(?:which|where|written|powered|built|implemented)\b", text, maxsplit=1, flags=re.I)[0]
    if re.search(r"\bwithout\b", text, re.I):
        return
    text = re.sub(r"^(?:// )?Package \S+ (?:provides|implements|is) ", "", text, flags=re.I)
    text = re.sub(r"\s*\([^()]*\)", "", text)
    joined = re.match(r"^(\w+) and (\w+) (.+?)(?: for | with | to |$)", text, re.I)
    if joined and ACTION.match(joined[1]) and ACTION.match(joined[2]):
        if term := compact(f"{joined[1]} and {joined[2]} {joined[3]}"):
            yield term
    heading = re.fullmatch(r"[\w.-]+(?: [\w.-]+)* -- (.+)", text)
    if heading and (term := compact(heading[1])):
        if HEAD.search(term) or TASK.search(term):
            yield term
    predicate = re.fullmatch(r"(?:is|are) (?:this |the |a )?(?:given )?(?:value|input|object|argument|it|x) (?:an? )?([\w-]+(?: [\w-]+){0,3})", text, re.I)
    if predicate and (test := compact(predicate[1] + " detection")):
        yield test
    yield from purpose_variants(text)


def purpose_variants(text):
    purpose = PURPOSE.search(text)
    if purpose:
        clause = re.split(r"\s+(?:from|using|via|by)\b", purpose[1], maxsplit=1, flags=re.I)[0]
        if ACTION.match(clause) and (term := compact(clause)):
            yield term
    action = re.sub(r"^automatically ", "", purpose[1] if purpose else text, flags=re.I)
    singular = re.sub(r"^([a-z]+)s ", r"\1 ", action, flags=re.I)
    if singular != action and singular.split()[0].lower().endswith("ing"):
        return
    action = singular
    if ACTION.match(action) and not re.search(r"\bsupport (?:to|for)\b", action):
        core = re.split(r"\s+(?:to|from|for|before|using|via|by|in)\s+", action, maxsplit=1, flags=re.I)[0]
        if term := compact(core):
            yield term
    if (purpose and ACTION.match(purpose[1])) or re.search(r"\b(?:documentation for|version of|command[ -]line interface|tool to|is a|around|recommended|repository|project)\b", text, re.I):
        return
    subject = re.split(r"\s+(?:with|that|via|using|capable of)\b", text, maxsplit=1, flags=re.I)[0]
    subject = re.sub(r"^adds? (.+?) support (?:to|for) (.+)$", r"\1 for \2", subject, flags=re.I)
    subject = re.sub(rf"\s+{CONTAINER}$", "", subject, flags=re.I)
    if re.search(r"\b(\w+ and \w+) for \S+$", subject):
        subject = subject.rsplit(" for ", 1)[0]
    if TASK.search(subject) or re.search(r"\b(?:server|client|models|protocol|monitoring)\b", subject, re.I):
        if term := compact(subject):
            yield term


def merit(term, name):
    """Prefer explicit tasks with an object over names or bare containers."""
    if not term or not re.fullmatch(r"[A-Za-z0-9][ A-Za-z0-9-]{2,49}", term):
        return 0
    lower = term.casefold()
    words = lower.split()
    if len(words) < 2 or lower == name.casefold():
        return 0
    if generic_description(term, name, lower) or weak_wording(term, lower, words):
        return 0
    concrete = [w for w in words if w not in STOP | FILLER and not WRAPPER.fullmatch(w)]
    if unsupported_plural(term, words):
        return 0
    if not concrete or (words[-1] in {"project", "projects"} and not ACTION.match(term)):
        return 0
    if len(words) == 2 and words[-1] in {"application", "applications"} and not ACTION.match(term):
        return 0
    if len(concrete) == 1 and WRAPPER.fullmatch(words[-1]) and not TASK.search(lower):
        return 1 if words[-1] in {"library", "framework", "interfaces"} else 0
    action = bool(ACTION.match(lower) or TASK.search(lower))
    return 2 if action or HEAD.search(lower) else 1


def generic_description(term, name, lower):
    if re.fullmatch(r"(?:pure-)?(?:python|ruby|rust|javascript|typescript|java|go|php|js|node) (?:library|wrapper|client|bindings?|package|module|framework)", lower):
        return True
    if re.fullmatch(r"(?:official |unofficial )?" + re.escape(name.casefold()) + r" (?:http |web )?(?:server|client|interface|library|wrapper)", lower):
        return True
    if " -- " in term and not re.match(r"\w+ed \w+s -- ", term, re.I):
        return True
    if re.fullmatch(re.escape(name.casefold()) + r" (?:frontend|backend|client|" + CONTAINER + ")", lower):
        return True
    if lower.startswith(name.casefold() + " in "):
        return True
    if re.fullmatch(r"(?:configurable )?(?:set|collection) of (?:panels|tools|utilities|modules|plugins)", lower):
        return True
    if re.fullmatch(r"(?:command[ -]line interface|(?:core|base|generic) (?:framework|library|application)|(?:build|application) backend)", lower):
        return True
    return lower in {"self-hosted server", "user interface", "separate user interface", "web platform", "desktop application", "command-line tool", "self-hostable aggregator"}


def weak_wording(term, lower, words):
    if (words[0] == "it" and not term.startswith("IT ")) or words[0] in {"they", "this", "these", "our", "we", "for", "with", "and", "or", "to", "by"}:
        return True
    return lower.endswith(" for humans") or "like" in words or words[0] in {"miscellaneous", "includes", "including"}


def unsupported_plural(term, words):
    # A plural ending alone is weak evidence.
    return (len(words) == 2 and words[-1].endswith("s") and
            not (ACTION.match(term) or HEAD.search(term) or TASK.search(term)) and
            not words[1].endswith(("ers", "ors", "ies", "ics")) and
            not words[0].endswith(("ed", "al")) and
            not any(w.isupper() for w in term.split()))


def ranked_terms(text, name):
    extra = additional_task(text)
    if extra and merit(extra, name):
        yield extra, True, True
        return
    primary = phrase(text)
    # Reconsider truncated identifiers and compound nouns.
    cut = primary and (re.search(r"\w\.[A-Z]\w", text) or
                       re.search(re.escape(primary) + r" (?:[A-Z][a-z]+s|for [\w-]+,)", text))
    quality = merit(primary, name)
    if quality:
        yield primary, quality > 1, not cut
        if not cut:
            return
    for term in alternatives(text):
        score = merit(term, name)
        if score:
            yield term, score > 1, bool(cut and term != primary)


def _secondary_task(root, name, files, read_lines):
    for path, n, text in secondary_declarations(root, name, files, read_lines):
        if disclaimed(text) or re.search(
            r"^project (?:with|under|maintained|supported|funded|sponsored)\b"
            r"|\b(?:project funding|funded by|sponsored by|looking for maintainers)\b", text, re.I
        ):
            continue
        text = re.sub(r"^" + re.escape(name) + r" (?:quickly )?sets up ", "set up ", text, flags=re.I)
        text = re.sub(r"^(?:[\w-]+ is )?(?:an? )?(?:modern, |fast \([^)]*\), |stylish |lightweight and portable |open source, |powerful, |self-hosted )+", "", text, flags=re.I)
        if match := re.match(r"(?:web )?framework for building ([\w-]+) with ([\w-]+)\b", text, re.I):
            text = f"building {match[1]} with {match[2]}"
        # Version punctuation must not detach a protocol from its role.
        text = re.sub(r"^([A-Z]{2,})/\d+(?:\.\d+)* protocol library\b.*", r"\1 protocol library", text)
        if text.startswith("set up "):
            text = text[7:].rstrip(".") + " setup"
        for term, specific, _ in ranked_terms(text, name):
            if term.lower() in {"protocol library", "distributed system", "software project"}:
                continue
            if specific or re.search(r"\b(?:browser|processor|generator|encoder|renderer|prompt|clusters?|store|dashboard|setup|simulator)$", term, re.I):
                return dict(method="description", primary=term, source=f"{path}:{n}")
    return package_summary(root, name, files, read_lines)


def declared(root, name, files, read_lines):
    """Rank independent declarations. Keep the original order for ties."""
    candidates = {}
    support = {}
    for path in dict.fromkeys(sources(name, files)):
        if TEST_PATH.search(path):
            continue
        source = PurePosixPath(path)
        authority = 3 if source.name in MANIFESTS else 2 if path.endswith((".desktop", ".1", ".1.in")) else 1
        for n, text in descriptions(path, read_lines(root / path), name):
            if path.endswith(".go") and re.search(r"\b(?:internal|helper|constants?|version information|implementation details)\b", text, re.I):
                continue
            for term, specific, preferred in ranked_terms(text, name):
                key = term.casefold()
                support.setdefault(key, set()).add(path)
                rank = authority, specific, preferred
                if key not in candidates or rank > candidates[key][0]:
                    candidates[key] = rank, term, f"{path}:{n}"
    if not candidates:
        return _secondary_task(root, name, files, read_lines)
    def priority(key):
        authority, specific, preferred = candidates[key][0]
        return authority, len(support[key]) > 1, specific, preferred

    _, term, source = candidates[max(candidates, key=priority)]
    return dict(method="description", primary=term, source=source)


def secondary_declarations(root, name, files, read_lines):
    """Read named introductions only when standard declarations were inconclusive."""
    for path in sorted(files, key=lambda p: (p.count("/"), p)):
        if TEST_PATH.search(path):
            continue
        if path in {"cmd/root.go", "src/cli/root.go", "pkg/cmd/root/root.go",
                    f"pkg/cmd/{name}/root.go", f"cmd/{name}/cmd/root.go"}:
            for n, line in enumerate(read_lines(root / path)[:200], 1):
                short = re.fullmatch(r'\s*Short:\s*"([^"]+)",?\s*', line)
                if short:
                    yield path, n, short[1]
                    break
            continue
        if path == "src/index.html":
            for n, text in source_intro(path, read_lines(root / path)):
                if text.casefold().startswith(name.casefold() + " is "):
                    yield path, n, text
            continue
        if path == "src/lib.rs":
            lines = [line[3:].strip() if line.startswith("//!") else ""
                     for line in read_lines(root / path)[:40]]
        elif re.fullmatch(
            r"(?:docs?|website|site|web|documentation)/"
            r"(?:(?:src|source|content|docs|en|about|guides|getting-started|start|topics|introduction)/){0,5}"
            r"(?:_?index|intro|introduction|overview|getting-started)\.(?:mdx?|rst|adoc)", path, re.I
        ):
            lines = read_lines(root / path)[:80]
        else:
            continue
        lines = [re.sub(r"\[([^\]]+)\]\[[^\]]*\]", r"\1", line[:500]).replace("*", "")
                 for line in lines]
        for n, text in project_intro(lines, name, limit=80):
            # Keep a complete first object when a second one wraps onto another line.
            if n < len(lines) and lines[n].strip() and not text.endswith((".", "!", "?")):
                text = re.sub(r" and [a-z-]+$", "", text)
            yield path, n, text


def additional_task(text):
    """Recover a shared object, a qualified conversion or a technical role."""
    if disclaimed(text):
        return
    text = text[:400].strip(" .")
    action = re.sub(r"^(?:automatically |(?:a |an )?command-line tool to )", "", text, flags=re.I)
    if m := re.fullmatch(r"(mock|simulate|record|replay|intercept) (.+?) to .+", action, re.I):
        return compact(f"{m[1]} {m[2]}")
    if m := re.fullmatch(r"(convert .+? to .+?) without (?:a )?cop(?:y|ying)", action, re.I):
        return compact(m[1])
    if m := re.fullmatch(r"create (?:an? )?([\w-]+) without duplicates", action, re.I):
        return compact(m[1] + " deduplication")
    if re.search(r"\bwithout\b", text, re.I):
        return
    if m := re.fullmatch(r"(?:auto-)?(?:generate )?([\w-]+ documentation for [\w-]+)(?: projects)?", action, re.I):
        return m[1]
    if m := re.fullmatch(r"([\w-]+) \d+(?:\.\d+)* (parser and serializer|encoder and decoder)", text, re.I):
        return f"{m[1]} {m[2]}"
    if m := re.match(r"([\w-]+(?: [\w-]+){1,2} (?:generators|parsers|encoders)) and other ", text, re.I):
        return compact(m[1])
    if m := re.search(r"\b(?:library|tool|framework) (?:for|to) (print|find|build|generate|parsing|converting) (.+)", action, re.I):
        return compact(m[1] + " " + m[2])
    if m := re.fullmatch(r"(?:a |an )?(?:[\w-]+, )*([\w-]+(?: [\w-]+)? (?:theme|CMS|dashboard|pastebin|build backend))", text, re.I):
        return compact(m[1])
    if m := re.search(r"\b(?:editor|viewer|player) for ([\w-]+ [\w-]+)$", text, re.I):
        return compact(m[0])
    if m := re.match(r"^(?:a )?regular expression to match ([\w-]+(?: [\w-]+)?) as per ", text, re.I):
        return compact("match " + m[1])
    if m := re.match(r"^([a-z]+)(?:, [a-z]+)+,? and ([a-z]+) ([\w-]+)$", action, re.I):
        if ACTION.match(m[1]) and m[2].lower() in {"manipulate", "modify", "delete", "transform"}:
            return compact(f"{m[1]} and {m[2]} {m[3]}")


def package_summary(root, name, files, read_lines):
    """Use a single package's own short description only as a last resort."""
    for path in ("debian/control", "DEB/DEBIAN/control"):
        if path not in files:
            continue
        lines = read_lines(root / path)
        packages = [line for line in lines if line.startswith("Package:")]
        if len(packages) != 1 or packages[0].split(":", 1)[1].strip().casefold() != name.casefold():
            continue
        for n, line in enumerate(lines, 1):
            if not line.startswith("Description:"):
                continue
            text = line.partition(":")[2].strip()
            if disclaimed(text):
                continue
            term = re.split(r"\s+(?:that|which)\s+", text, maxsplit=1, flags=re.I)[0]
            if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9-]*(?: [a-zA-Z0-9-]+){1,5}", term) and len(term) <= 50:
                return dict(method="description", primary=term, source=f"{path}:{n}")
