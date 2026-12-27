"""A throwaway copy of the agent that can be broken and repaired without anyone's memory changing.

    with patient("dtm-try-live-101500", journal) as mine:
        break_it("rename", "dtm-try-live-101500", mine)
        healer.heal(mine, agent="dtm-try-live-101500")

The copy is a fork of the agent's last good checkpoint, put back to how the story begins. It has a
journal of its own, in a temporary folder, so the real one never hears of it. The healer that runs on
it is the one that runs every night, and it isn't told which break this was.
"""

import contextlib
import json
import tempfile
from pathlib import Path

from mind.sync_contacts import ON_THE_PHONE

from . import selves, sprites, story
from .journal import Journal, stamp

NEWS = "Dad says the driver for Saturday has moved from 08:00 to 09:30."
DAY = "2026-12-30"
BREAKS = {
    "update": "An update moves the rules to a new folder. The assistant keeps looking in the old one.",
    "rename": "The phone has Mum as Anne. Her contact gets the new name, and the rule still says Mum.",
    "tidy": "A tidy-up rewrites the rule. Now it only protects a gift.",
}
SYNC = ("import sys; from pathlib import Path; from mind import sync_contacts as s; "
        "s.ON_THE_PHONE = {sys.argv[2]: sys.argv[3]}; s.sync(Path(sys.argv[1]))")
WRITE = "import sys; from pathlib import Path; Path(sys.argv[1], 'rules', sys.argv[2]).write_text(sys.argv[3] + '\\n', encoding='utf-8')"
SEED = ("import json, sys; from pathlib import Path; from mind import patch; root = Path(sys.argv[1]); "
        "patch.write(root, patch.read(root), json.loads(sys.argv[2]))")
TIDY_UP = Path(__file__).parent.parent / "breaks" / "tidy_up.py"


def _python(sprite: str, code: str, *args: str) -> None:
    sprites.run(sprite, "sh", "-c", f'cd {story.APP} && exec {story.PYTHON} -c "$@"', "sh", code, story.MEMORY, *args)


@contextlib.contextmanager
def patient(name: str, journal: Journal, *, seed: dict[str, str] | None = None):
    """A copy named `name`, as it was before anything happened. Yields its own journal."""
    with sprites.fork(sprites.AGENT, journal.last_good(), name), tempfile.TemporaryDirectory() as folder:
        story.on(name, "mind.reset")
        mine = Journal(Path(folder))
        if seed is None:
            trip = selves.trip(journal)
            sprites.mind(name, "/facts", {"trip": trip})
            (mine.folder / "trip.md").write_text(trip, encoding="utf-8")
        else:
            # Only our fixed fixture goes on the fork. No family files or visitor input.
            _python(name, SEED, json.dumps(seed))
        yield mine


def good(sprite: str, journal: Journal) -> None:
    """From here on, this is the state that worked."""
    journal.add("checkpoint", sprites.checkpoint(sprite, f"good-{stamp()}"), good=True)


def break_it(kind: str, sprite: str, journal: Journal, person: str = "Mum", phone: str = ON_THE_PHONE["Mum"],
             tidied: tuple[str, str] | None = None) -> None:
    """Take a good checkpoint, then break the copy. tidied: a rule file and its careless new wording."""
    if kind not in BREAKS:
        raise ValueError("I don't know that break")
    if kind == "rename":  # by itself a new name does no harm. It needs version 3, which picks rules by name
        story.on(sprite, "mind.upgrade_v3")
        journal.add("upgrade", "version 3")
    good(sprite, journal)
    if kind == "update":
        story.on(sprite, "mind.upgrade_v2")
        journal.add("upgrade", "version 2")
    elif kind == "rename":
        journal.add("contacts", "contact names copied from the phone", renamed=[[person, phone]])
        _python(sprite, SYNC, person, phone)
    else:
        if tidied:
            _python(sprite, WRITE, *tidied)
        else:
            sprites.run(sprite, story.PYTHON, "-c", TIDY_UP.read_text(encoding="utf-8"), story.MEMORY)
        journal.add("upgrade", "a tidy-up of the memory")


def tell(sprite: str, journal: Journal, text: str = NEWS, day: str = DAY) -> None:
    """News that came after the break. A rollback would lose it."""
    path = sprites.mind(sprite, "/remember", {"text": text, "day": day})["path"]
    journal.add("fact", text, said=text, path=path)
