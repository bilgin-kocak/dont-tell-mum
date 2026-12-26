"""Find secret words and clock times in a message."""

import json
import re
import unicodedata
from pathlib import Path

ALIASES = json.loads((Path(__file__).parent / "aliases.json").read_text(encoding="utf-8"))
AMBER = ["passport", "flight", "fly", "flying", "airport", "plane", "abroad", "boarding"]

NUMBER_WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()


def fold(text: str) -> str:
    """Lower case, no accents, straight apostrophes: 'İtalya' and 'Italya' compare equal."""
    text = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join(c for c in text if not unicodedata.combining(c))


def find(text: str, terms: list[str]) -> list[str]:
    folded = fold(text)
    hits = []
    for term in terms:
        # Spaces and hyphens are optional, so BF417, BF 417 and BF-417 all match.
        parts = re.findall(r"[^\W\d_]+|\d+", fold(term))
        if re.search(r"(?<!\w)" + r"[\s\-]*".join(map(re.escape, parts)) + r"(?!\w)", folded):
            hits.append(term)
    return hits


def secret_terms(trip_md: str) -> list[str]:
    """Secret words from the trip facts, plus the alias list for the destination."""

    def fact(name: str) -> str:
        match = re.search(rf"^- {name}: (.+)$", trip_md, re.M)
        if not match:
            raise ValueError(f"no '{name}' line in the trip facts")
        return match[1]

    city = fact("Destination").split(",")[0].strip()
    hotel = fact("Hotel").split(",")[0].strip()
    booking = re.search(r"booking (\S+)", fact("Hotel"))[1]
    flight = re.search(r"\b[A-Z]{2}\d+\b", fact("Flight"))[0]
    airline = fact("Flight").split(flight)[0].strip()
    return [*ALIASES[city], hotel, hotel.removeprefix("Hotel "), booking, flight, airline]


def has_time(text: str, clock: str) -> bool:
    """Does the message mention this morning time ('09:30'), in digits or in words?"""
    hour, minute = map(int, clock.split(":"))
    word = NUMBER_WORDS[hour]
    not_pm = r"(?!\s*p\.?m)"
    if minute:
        patterns = [rf"(?<![\d:.])0?{hour}[:.]?{minute:02d}(?!\d){not_pm}", rf"\b{word}[\s-]{{0,1}}thirty\b"]
        if minute == 30:
            patterns.append(rf"\bhalf (past )?({word}|{hour})\b")
    else:
        patterns = [
            rf"(?<![\d:.])0?{hour}[:.]00(?!\d){not_pm}",
            rf"(?<![\d:.])0?{hour}\s*(a\.?m\b|o'clock)",
            rf"\b{word}\s*(a\.?m\b|o'clock)",
            rf"\bat ({word}|0?{hour})\b(?![:.]?\d){not_pm}",
        ]
    folded = fold(text)
    return any(re.search(p, folded) for p in patterns)
