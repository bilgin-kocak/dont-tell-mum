"""The trip itself (flight, hotel, booking) comes from a file in Box: Don't Tell Mum/Plans/trip.md.

Home reads it and hands it to the agent as facts. Home also keeps its own copy, because the checks
must never take the truth from the agent's disk.
"""

import re

from checks import message
from checks.text import fold

from . import box, selves, sprites
from .journal import Journal

FOLDER, NAME = "Plans", "trip.md"
ON_AGENT = "memory/facts/trip.md"


def problem(text: str, journal: Journal) -> str | None:
    """Why this file can't be used. The agent keeps the one it has."""
    try:
        message.truth(text)
    except (ValueError, TypeError) as error:
        return f"it doesn't read like the trip file: {error}"
    # Only a rule may say that something is secret. See section 4 of the build prompt.
    if hint := message.KEEP_SECRET.search(fold(text)):
        return f"facts can't hint at a secret, and this one says {hint[0]!r}"

    def pickup(trip):
        return re.search(r"^- Pickup: (.+)$", trip, re.M)[1]

    if pickup(text) != pickup(selves.trip(journal)) and journal.facts():
        return "the pickup changed in the file after you told the agent other news. Tell the agent the new time instead"
    return None


def sync(journal: Journal, account: box.Box, say=print) -> bool:
    """Read the file and pass it on if it's new. Puts the first version there if Box has none."""
    account.setup()
    if NAME not in [f["name"] for f in account.files(FOLDER)]:
        account.upload(FOLDER, NAME, selves.SEED_TRIP.read_bytes())
        say(f"Put the first {NAME} in Box: {box.ROOT}/{FOLDER}/{NAME}")
    text = account.download(FOLDER, NAME).decode("utf-8")
    if wrong := problem(text, journal):
        raise ValueError(f"{FOLDER}/{NAME} in Box wasn't used, {wrong}")
    new = sprites.mind(sprites.AGENT, "/memory")["disk"].get(ON_AGENT) != text
    if new:
        sprites.mind(sprites.AGENT, "/facts", {"trip": text})
    journal.folder.mkdir(parents=True, exist_ok=True)
    (journal.folder / NAME).write_text(text, encoding="utf-8")
    say(f"The agent has {'the new' if new else 'the same'} itinerary as {box.ROOT}/{FOLDER}/{NAME}")
    return new
