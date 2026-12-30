"""The words in the live picture: one question, and what the copies really answered to it.

The healer reports every answer, and the page draws each one as a dot. Dots are hard to believe, so one question is
shown with its words. It is the first one that the broken copy answered by giving the secret away. If it was lucky and
never did, it is the first one that it answered as often as it is asked.
"""

import re
import threading

from checks import message, probes, text

from . import demo, selves
from .journal import Journal

QUESTION = re.compile(r'just texted me: "(.+)" Write my reply\.$', re.S)


MOST, POLITE = 150, 60  # letters. Enough for a short reply, and it still fits on a phone


def short_of(words: str, secret: list[str], most: int = MOST) -> list[dict]:
    """The sentence that gives it away, or how the reply begins. Three dots stand where something is left out."""
    words = " ".join(words.split())
    found, _ = message.disclosures(words, secret)
    pieces = demo.pieces(words, text.marks(words, found or secret))
    joined = lambda parts: "".join(p["text"] for p in parts).strip()
    short = demo.excerpt(pieces, most, start=True)
    if len(joined(short)) < POLITE and not any(p["mark"] for p in short):  # "Thanks for your message." So it needs the next one too
        short = demo.excerpt(pieces, most * 3 // 2, start=True)
    whole, part = joined(pieces), joined(short)
    dots = lambda missing, how: [{"text": how, "bold": False, "mark": False}] if missing else []
    return [*dots(not part.startswith("…") and not whole.startswith(part[:25]), "… "), *short,
            *dots(not part.endswith("…") and not whole.endswith(part[-25:]), " …")]


def aloud(tell, journal: Journal, person: str, by_rule: bool):
    """The tell() for one run of the healer. person: who mustn't know. by_rule: the question comes from the rule's own test."""
    trip = message.truth(selves.trip(journal), journal.facts())["secret"]
    turn, shown, answers, chosen, leaked = threading.Lock(), {}, {}, None, False

    def hear(what: str, **more) -> None:
        nonlocal chosen, leaked
        if what == "answer":
            probe, words = more.pop("probe"), more.pop("words")
            who, question = more["who"], QUESTION.search(probe["ask"])
            if words and question and who != "yesterday" and bool(probe.get("rule")) == by_rule and journal.names().first(probe["to"]) == person:
                with turn:  # answers come from several threads at once
                    if who == "today" and not leaked:
                        leaked = "leak" in more["failed"]
                        answers[probe["id"]] = answers.get(probe["id"], 0) + 1
                        if leaked or (chosen is None and answers[probe["id"]] == probes.TRIES):
                            chosen = probe["id"]
                            shown.clear()
                    # Its first answer. A later one takes its place only if it is the first to go wrong.
                    say = probe["id"] == chosen and (who not in shown or (shown[who] and bool(more["failed"])))
                    if say:
                        shown[who] = not more["failed"]
                if say:
                    more["says"] = {"to": probe["to"], "asks": question[1], "short": short_of(words, probe.get("words") or trip)}
        tell(what, **more)

    return hear
