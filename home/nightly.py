"""A short public record of the daily command. Owner actions and visitor runs never enter this log."""

import datetime
import json
from pathlib import Path

from . import incidents, live, sprites
from .journal import Journal, now

KEEP = 7
UTC = "%Y-%m-%dT%H:%M:%SZ"
CHECKS = ("healthy", "waiting", "unrepaired", "stopped")
DRILLS = ("off", "skipped", "stopped", "passed", "failed")


def _path(journal: Journal) -> Path:
    return journal.folder / "public" / "daily.json"


def _public(row: dict) -> dict:
    """Allow only a timestamp, fixed categories, counts and verdicts, even when reading back."""
    at = datetime.datetime.strptime(row["at"], UTC)
    if row["check"] not in CHECKS or row["drill"] not in DRILLS:
        raise ValueError("Unknown daily result")
    if any(type(row[k]) is not int or row[k] < 0 for k in ("tried", "passed", "seconds")):
        raise ValueError("Invalid count")
    if any(row[k] is not None and type(row[k]) is not bool for k in ("before", "client", "partner")):
        raise ValueError("Invalid verdict")
    return {"at": at.strftime(UTC), **{k: row[k] for k in
            ("check", "tried", "passed", "drill", "before", "client", "partner", "seconds")}}


def history(journal: Journal) -> list | None:
    try:
        rows = json.loads(_path(journal).read_text(encoding="utf-8"))
        return [_public(row) for row in rows[:KEEP]]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _save(journal: Journal, row: dict) -> None:
    # The controller already holds the same writer lock used for 'heal'.
    previous = history(journal)
    if previous is None:
        raise ValueError("Cannot read the daily log. Check daily.json before the next run.")
    path = _path(journal)
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(".new")
    temp.write_text(json.dumps([_public(row), *previous[:KEEP-1]]) + "\n", encoding="utf-8")
    temp.replace(path)


def run(journal: Journal, drill: bool) -> tuple[dict, dict]:
    """Run the usual check first. Only an explicit option pays for a staged fault on a copy."""
    row = dict(at=now().strftime(UTC), check="stopped", tried=0, passed=0, drill="skipped" if drill else "off",
               before=None, client=None, partner=None, seconds=0)

    def observe(kind, **line):
        if kind == "done":
            row.update(before=line["before"]["ok"], client=(line["after"] or {}).get("ok"),
                       partner=(line.get("other") or {}).get("ok"), seconds=line["took"])

    try:
        incident = incidents.heal(journal)
        tried = [attempt["rehearsal"] for attempt in incident["tries"] if attempt["rehearsal"]]
        row.update(check=incident["status"], tried=len(tried), passed=sum(bool(t["ok"]) for t in tried))
        if drill and row["check"] == "healthy":
            row["drill"] = "stopped"
            # Keep clear of the web worker's names and its clean-up after interrupted public runs.
            passed = live.run("price-rename", journal, observe, prefix=f"{sprites.TRY}daily-")
            row["drill"] = "passed" if passed and row["client"] and row["partner"] else "failed"
        return incident, row
    finally:
        _save(journal, row)
