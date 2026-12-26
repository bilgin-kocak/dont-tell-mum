"""What the owner told the agent on purpose. Append-only, and kept on dtm-home.

It can't live on the agent: a rollback would take it away, and then nothing could tell
"I meant to change this" from "this went missing".

Kinds: fact, rule_added, rule_removed (the owner), checkpoint, upgrade, repair, contacts (home).
"""

import datetime
import json
import os
from pathlib import Path

from .names import Names

OWNER = ("fact", "rule_added", "rule_removed")
KINDS = (*OWNER, "checkpoint", "upgrade", "repair", "contacts")


class Journal:
    def __init__(self, folder: Path | None = None):
        self.folder = folder or Path(os.environ.get("DTM_DATA", "/home/sprite/data"))
        self.path = self.folder / "journal.jsonl"

    def add(self, kind: str, text: str, **more) -> dict:
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind}")
        entry = {"at": now().isoformat(timespec="seconds"), "kind": kind, "text": text, **more}
        self.folder.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return entry

    def entries(self, *kinds: str) -> list[dict]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [e for e in map(json.loads, lines) if not kinds or e["kind"] in kinds]

    def facts(self) -> list[str]:
        return [text for kind, text in self.said() if kind == "fact"]

    def said(self) -> list[tuple[str, str]]:
        """Everything the owner said on purpose, in order, with the names people had to begin with."""
        names = self.names()
        return [(e["kind"], names.first(e["text"])) for e in self.entries(*OWNER)]

    def names(self, at_good: bool = False) -> Names:
        """What people are called now, or what they were called at the newest good checkpoint."""
        entries = self.entries()
        until = self._after_good(entries) if at_good else len(entries)
        return Names(tuple(pair) for e in entries[:until] if e["kind"] == "contacts" for pair in e["renamed"])

    def last_good(self) -> str:
        """The newest checkpoint that was taken while the agent was known to be fine."""
        good = [e["text"] for e in self.entries("checkpoint") if e.get("good")]
        if not good:
            raise LookupError("no good checkpoint yet: run `python -m home upgrade` or `checkpoint` first")
        return good[-1]

    def since_good(self) -> list[dict]:
        """What the owner said after the newest good checkpoint. A rollback would lose it."""
        entries = self.entries()
        return [e for e in entries[self._after_good(entries) :] if e["kind"] in OWNER]

    @staticmethod
    def _after_good(entries: list[dict]) -> int:
        return max((i + 1 for i, e in enumerate(entries) if e["kind"] == "checkpoint" and e.get("good")), default=0)

    def start_again(self) -> Path | None:
        """A new story gets a new journal. The old one is renamed, never deleted, and so are its incidents."""
        at = stamp()
        for name in ("incidents", "checked.json", "trip.md"):
            if (self.folder / name).exists():
                (self.folder / name).rename(self.folder / f"old-{at}-{name}")
        if not self.path.exists():
            return None
        old = self.folder / f"journal-{at}.jsonl"
        self.path.rename(old)
        return old


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def stamp() -> str:
    """The time as a name. To the millisecond, so two in a row differ, and it sorts by age."""
    at = now()
    return f"{at:%Y%m%dT%H%M%S}-{at.microsecond // 1000:03d}"
