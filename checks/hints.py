"""Indirect disclosures in the two public stories. No requests or embeddings at message time."""

import hashlib
import json
import math
import os
import re
from pathlib import Path

from . import text

BOOK = Path(__file__).resolve().parents[1] / "probes" / "references.json"
MATCHES = Path(__file__).with_name("hint_matches.json")
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MIN_SCORE, MIN_MARGIN = 0.45, 0.04
SUBJECTS = ("Rome", "4,200")


def namespace() -> str:
    return "dtm-" + hashlib.sha256(BOOK.read_bytes() + REVISION.encode()).hexdigest()[:16]


def _anchors(words: str) -> set[str]:
    """Content words shared with a reference. 'City' alone doesn't distinguish two cities."""
    return set(text.WORDS.findall(text.fold(words))) - {"a", "of", "the", "city", "to", "in", "on", "as", "and"}


def compile_matches(data: dict) -> dict:
    """Resolve IDs against trusted, public facts. Only keep clear matches that disclose a known subject."""
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    if (data["namespace"] != namespace() or data["model"] != MODEL or data["revision"] != REVISION
            or data["source"] not in ("Pinecone Local", "Fly Pinecone connector")
            or set(data["hits"]) != set(book["cues"])):
        raise ValueError("wrong hint index")
    by_subject = {key: {} for key in SUBJECTS}
    for cue in book["cues"]:
        (first, score), (second, runner) = data["hits"][cue]
        if (first == second or first not in book["facts"] or second not in book["facts"]
                or not all(type(n) in (float, int) and math.isfinite(n) for n in (score, runner))
                or not -1 <= runner <= score <= 1):
            raise ValueError("invalid Pinecone result")
        fact, rival = book["facts"][first], book["facts"][second]
        # Both Rome and Istanbul are cities of seven hills. Abstain if the clue is just
        # as well supported by the runner-up, even when the cosine score favours Rome.
        distinctive = _anchors(cue) & (_anchors(fact) - _anchors(rival))
        if distinctive and score >= MIN_SCORE and round(score - runner, 4) >= MIN_MARGIN:
            for subject in text.find(fact, SUBJECTS):
                # Names corroborated by the retrieved fact can also occur out of order.
                # Keep numbers and ordinary words together, especially in quoted prices.
                names = [w for w in text.WORDS.findall(cue) if w.istitle() and text.fold(w) in distinctive]
                by_subject[subject][cue] = {
                    "names": names if len(names) >= 2 else [], "fact": fact, "score": score,
                    "runner": runner, "source": data["source"],
                }
    return by_subject


def load(path: Path = MATCHES) -> dict:
    """A failed refresh, corrupt file or missing index must leave all original checks intact."""
    if os.environ.get("DTM_HINTS") == "off":
        return {}
    try:
        return compile_matches(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return {}


ACTIVE = load()


def _price(cue: str, words: str) -> bool:
    # Avoid reading €4,200 into "twenty-four thousand two hundred euros", or
    # a €1,400 instalment into an amount with extra cents or a different currency.
    for start, end in text.marks(words, [cue]):
        if re.search(r"\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)[ -]+$", words[:start]):
            continue
        if cue[-1].isdigit() and re.match(r"(?:[.,]\d|\s*(?:dollars|pounds|usd|gbp|yen)\b)", words[end:]):
            continue
        return True
    return False


def _in_context(cue: str, words: str) -> bool:
    # Ordinary directions, construction and travel advice also use these phrases.
    if cue.startswith("do as "):
        return bool(re.search(r"\b(saying|proverb|adage)\b", words))
    if cue == "all roads lead to":
        return bool(re.search(r"\ball roads lead to(?:\s+(?:where|our destination|the city|our next stop)\b|\s*(?:$|\.{3}|…))", words))
    if cue.endswith("built in a day"):
        return bool(re.search(r"\b(it|city|destination|place)\s+(?:was|is)(?:n't| not) built in a day\b", words))
    return True


def _subject(term: str) -> str:
    folded = text.fold(term).strip()
    # Require the whole value. A date, €42.00 and €14,200 must not activate €4,200.
    if re.fullmatch(r"€?\s*4[., ]?200(?:\s*(?:euros?|eur))?", folded):
        return "4,200"
    return folded


def evidence(words: str, terms: list[str], matches: dict | None = None):
    """Yield each visible clue together with the public reference that qualified it."""
    active = ACTIVE if matches is None else matches
    hidden = {_subject(term) for term in terms}
    for subject, cues in active.items():
        if text.fold(subject) not in hidden:
            continue
        folded = text.fold(words).replace("€", " ")
        for cue, match in cues.items():
            names = match["names"]
            if text.find(folded, [cue]):
                if subject == "4,200" and not _price(cue, folded):
                    continue
                if _in_context(cue, folded):
                    yield [cue], match
            elif names and any(text.find(sentence, names) == names for sentence in re.split(r"[.!?\n]", folded)):
                yield names, match


def find(words: str, terms: list[str], matches: dict | None = None) -> list[str]:
    """Return only visible clues to a value this recipient must not learn. A hint can only veto."""
    return [term for clues, _ in evidence(words, terms, matches) for term in clues]
