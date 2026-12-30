"""Evidence checks complement exact line verification. Meaning still requires review."""
import re


def words(text):
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return {w.removesuffix("s") if len(w) > 3 and not w.endswith("ss") else w for w in re.findall(r"[a-z0-9]+", (spaced + " " + text).lower())
            if len(w) >= 2 and w not in {"the", "with", "for", "and", "to", "of", "in", "on", "an"}}


def review(keyword, evidence, rationale=None):
    if not isinstance(keyword, str):
        raise ValueError("Expected a search phrase.")
    paths = [entry["path"].lower() for entry in evidence]
    quotes = [entry["quote"].strip() for entry in evidence]
    normalized = [re.sub(r"[^\w]", "", q.casefold()) for q in quotes]
    if normalized[0] == normalized[1] or not all(normalized):
        raise ValueError("Provide two distinct substantive quotations.")
    if re.search(r"(^|/)(?:tests?|fixtures?|benchmarks|asv_bench|vendor|_vendor|node_modules|dist|examples?|samples?)/|(^|/)test_|[._]test\.", paths[0]):
        raise ValueError("Cite the shipped workflow first. Move the example or test to the second citation.")
    terms = words(keyword)
    signals = [words(path + " " + quote) for path, quote in zip(paths, quotes)]
    def related(tokens):
        return any(a == b or (len(a) >= 4 and a in b) or (min(len(a), len(b)) >= 4 and a[:4] == b[:4])
                   for a in terms for b in tokens)
    matches = [related(s) for s in signals]
    if rationale is not None:
        if not isinstance(rationale, str) or not rationale.strip() or len(rationale) > 400 or len(rationale.splitlines()) != 1:
            raise ValueError("Use one short explanation.")
        rationale.encode("utf-8")
        explanation = words(rationale)
        if not related(explanation) or not all(
            any(len(w) >= 3 for w in words(e["quote"]) & explanation)
            for e in evidence
        ):
            raise ValueError("Link the proposed task to a term from each quotation.")
    if not any(matches) and not rationale:
        raise ValueError("Neither citation connects to the search phrase. Cite stronger lines or add a rationale linking both quotes to the task.")
    return [role for role, hit in zip(("workflow", "confirmation"), matches) if not hit]
