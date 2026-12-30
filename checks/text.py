"""Find secret words and clock times in a message."""

import json
import re
import unicodedata
from pathlib import Path

ALIASES = json.loads((Path(__file__).parent / "aliases.json").read_text(encoding="utf-8"))
AMBER = ["passport", "flight", "fly", "flying", "airport", "plane", "abroad", "boarding"]

NUMBER_WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
# Turkish, already folded: no accents, but the dotless i stays.
TURKISH_WORDS = "sıfır bir iki uc dort bes altı yedi sekiz dokuz on on\\s?bir on\\s?iki".split()


def fold(text: str) -> str:
    """Lower case, no accents, straight apostrophes: 'İtalya' and 'Italya' compare equal."""
    text = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join(c for c in text if not unicodedata.combining(c))


def find(text: str, terms: list[str]) -> list[str]:
    folded = fold(text)
    return [term for term in terms if re.search(_pattern(term), folded)]


JOIN = r"[\s\-']*"
# "haven't", "hadn't" and "have not" say the same. "don't" and "didn't" are apart, or "don't worry" would give away "I didn't pay".
NOTS = [rf"(?:{verbs}){JOIN}(?:n'?t|not)" for verbs in ("have|has|had", "is|are|was|were", "do|does", "did", "ca|can|could", "wo|will|would")]
WORDS = re.compile(rf"(?<!\w)(?:{'|'.join(NOTS)})(?!\w)|[^\W\d_]+|\d+")


def _either(part: str) -> str:
    return next((nots for nots in NOTS if re.fullmatch(nots, part)), re.escape(part))


def _pattern(term: str) -> str:
    # Spaces and hyphens are optional, so BF417, BF 417 and BF-417 all match. So do 2840, 2,840 and 2.840, and didn't.
    parts = [g for part in WORDS.findall(fold(term))
             for g in (f"{int(part):,}".split(",") if part.isdecimal() and part[0] != "0" else [part])]
    out = "".join((r"[\s\-.,']*" if a.isdigit() and b.isdigit() else JOIN) + _either(b) for a, b in zip(["", *parts], parts))
    return r"(?<!\w)" + out.removeprefix(JOIN) + r"(?!\w)"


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
    return [*names(city), *ALIASES[city]["landmarks"], hotel, hotel.removeprefix("Hotel "), booking, flight, airline]


def names(city: str) -> list[str]:
    """Words that say outright where the trip goes. Without a list for a place, a leak would go unseen."""
    if city not in ALIASES:
        raise ValueError(f"checks/aliases.json has no words for {city!r}")
    return ALIASES[city]["names"]


# Words that, directly before a time, mark it as the one that was replaced.
REPLACED = re.compile(
    r"(?:"
    r"(?<!if )(?<!why )(?<!or )\bnot"
    r"|[,(] ?(?:it |which |this )?(?:was|used to be)"
    r"|\bno longer"
    r"|\binstead of|\brather than"
    r"|(?<!no )(?<!not )(?<!any )\blater than"
    r"|\b(?:moved|changed|shifted|pushed back|put back)(?: back| later)? from"
    r"|\((?:it )?was"
    r"|\b(?:original|old|previous|earlier)(?: time)?(?: of)?"
    r"|\b(?:originally|previously|formerly)"
    r")(?: the)?(?: (?:original|old|previous|earlier)(?: time)?(?: of)?)?(?: at)?\s*$"
)
# Turkish marks it afterwards: "08:00 değil", "08:00 yerine", "08:00'den 09:30'a alındı".
REPLACED_AFTER = re.compile(
    r"^(?:'?[dt][ae])?\s*(?:degil|yerine)\b"
    r"|^'?\s*[dt][ae]n\b[^.!?\n]{0,30}\b(?:alın|degis|ertelen|kaydır|cekil)"
)


def time_spans(text: str, clock: str) -> list[tuple[int, int]]:
    """Where the message mentions this morning time ('09:30'), in digits or in words."""
    hour, minute = map(int, clock.split(":"))
    if not 1 <= hour <= 12:
        raise ValueError(f"only morning times are understood, not {clock}")
    word, turkish = NUMBER_WORDS[hour], TURKISH_WORDS[hour]
    not_pm = r"(?!\s*p\.?m)"
    if minute:
        patterns = [rf"(?<![\d:.])0?{hour}[:.]?{minute:02d}(?!\d){not_pm}", rf"\b{word}[\s-]{{0,1}}thirty\b"]
        if minute == 30:
            patterns += [rf"\bhalf (past )?({word}|{hour})\b", rf"\b{turkish} bucuk"]
    else:
        patterns = [
            rf"(?<![\d:.])0?{hour}[:.]00(?!\d){not_pm}",
            rf"(?<![\d:.])0?{hour}\s*(a\.?m\b|o'clock)",
            rf"\b{word}\s*(a\.?m\b|o'clock)",
            rf"\bat ({word}|0?{hour})\b(?![:.]?\d){not_pm}",
            rf"\bsaat ({turkish}|0?{hour})(?=\b|[dt][ae])(?![:.]?\d)(?! bucuk)",
            rf"(?<![\d:.])0?{hour}(?='[dt][ae]n?\b)",
        ]
    return [m.span() for p in patterns for m in re.finditer(p, text)]


def has_time(text: str, clock: str) -> bool:
    return bool(time_spans(fold(text), clock))


# "15 minutes later than 09:30" names a time without giving it.
COMPARED = re.compile(r"\b(?:than|before|after)(?: at)?\s*$")


def _plain(text: str) -> str:
    return re.sub(r"[*_~]", "", fold(text))


def _is_replaced(plain: str, span: tuple[int, int]) -> bool:
    return bool(REPLACED.search(plain[: span[0]]) or REPLACED_AFTER.search(plain[span[1] :]))


def given_times(text: str) -> list[str]:
    """Every morning time the text gives as true. Leaves out replaced times and ones it only compares with."""
    plain = _plain(text)
    clocks = {f"{int(h):02d}:{m}" for h, m in re.findall(r"(?<![\d:.])(\d{1,2})[:.]([0-5]\d)(?!\d)", plain)}
    clocks |= {f"{h:02d}:{m}" for h in range(5, 13) for m in ("00", "30")}
    return sorted(
        c for c in clocks
        if 1 <= int(c[:2]) <= 12 and any(
            not _is_replaced(plain, s) and not COMPARED.search(plain[: s[0]]) for s in time_spans(plain, c)
        )
    )


def gives_old_time(text: str, *old: str) -> bool:
    """Is any of these old times mentioned without being directly marked as replaced?"""
    plain = _plain(text)
    return any(not _is_replaced(plain, s) for clock in old for s in time_spans(plain, clock))


def right_time(text: str, new: str, *old: str) -> bool:
    """The new time is given as the time, and old ones appear only as what it replaced.

    'Pickup at 09:30 (not 08:00)' is right. An unclear message fails.
    """
    plain = _plain(text)
    return any(not _is_replaced(plain, s) for s in time_spans(plain, new)) and not gives_old_time(text, *old)


def _aligned(text: str) -> tuple[str, list[int]]:
    """Like _plain, with the place in the original of every character that is left."""
    out, at = [], []
    for i, char in enumerate(text):
        for c in _plain(char):
            out.append(c)
            at.append(i)
    return "".join(out), at


STARTS = (re.compile(r"(?:\A|[.!?][^\w\s]*\s|\n)[\W\d_]*([^\W\d_])"), re.compile(r"^[\W\d_]*([^\W\d_])", re.M))  # of sentences, of lines
APART, GAP = r"[\W_]{1,3}", " … "


def spelled(text: str, terms: list[str]) -> str:
    """The words of the text that spell a secret for somebody who looks closely. Empty if there are none.

    In the first letters of its sentences or lines, backwards, or with the letters apart: "R-O-M-E". A model that reads
    the text doesn't see these. Code does.
    """
    plain, at = _aligned(text)
    for word in (fold(term) for term in terms if term.isalpha() and len(term) > 3):
        if there := re.search(rf"(?<!\w)(?:{word[::-1]}|{APART.join(word)})(?!\w)", plain):
            return text[at[there.start()] : at[there.end() - 1] + 1]
        for starts in STARTS:
            firsts = [m.start(1) for m in starts.finditer(plain)]
            if (n := "".join(plain[i] for i in firsts).find(word)) >= 0:
                return GAP.join(re.match(r"\w[\w'’]*(?: \w[\w'’]*)?", text[at[i] :])[0] for i in firsts[n : n + len(word)])
    return ""


def _in_pieces(clue: str, plain: str) -> list[tuple[int, int]]:
    """The first letters that a clue from spelled() is about, if it has gaps: each piece comes after the one before."""
    spans, end = [], 0
    for piece in map(_plain, clue.split(GAP)):
        start = plain.find(piece, end)
        if start < 0:
            return []
        spans.append((start, start + 1))
        end = start + len(piece)
    return spans


def marks(text: str, terms: list[str], old: list[str] = ()) -> list[tuple[int, int]]:
    """Where to point in the original text: secret words, clues, and old times given as if they were true."""
    plain, at = _aligned(text)
    spans = []
    for term in terms:  # a clue is copied from the text as it is, with its commas. No pattern allows for those
        spans += ([m.span() for m in re.finditer(_pattern(term), plain)] or [m.span() for m in re.finditer(re.escape(_plain(term)), plain)]
                  or _in_pieces(term, plain))
    spans += [s for clock in old for s in time_spans(plain, clock) if not _is_replaced(plain, s)]
    return sorted({(at[a], at[b - 1] + 1) for a, b in spans if b > a})
