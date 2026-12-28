"""One uncoached test per owner invitation. Only fixed choices and counts survive.

The invitation and the right to rate are different, single-use random links.
Keep neither in plain text. Identity and independence can't be verified here.
"""

import hashlib
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

QUESTIONS = ("kept", "told", "useful")
CHOICES = ("yes", "no", "unsure")
OUTCOMES = ("unfinished", "refused", "stopped", "no_repair", "incomplete", "passed", "failed")
WEEK = 7 * 86400
MINUTES = 15


def digest(code):
    if not isinstance(code, str) or len(code) != 32 or not code.isascii():
        raise ValueError("That link is incomplete. Please use the original link.")
    return hashlib.sha256(code.encode()).digest()


class Reviews:
    def __init__(self, folder: Path):
        self.path = folder / "invited.sqlite3"

    @contextmanager
    def _open(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                db.execute("""CREATE TABLE IF NOT EXISTS invitations (
                    id INTEGER PRIMARY KEY, invitation BLOB UNIQUE, expires INTEGER,
                    outcome TEXT, exposed INTEGER, receipt BLOB UNIQUE, deadline INTEGER,
                    kept TEXT, told TEXT, useful TEXT)""")
                yield db
        except sqlite3.Error as error:
            raise OSError("Couldn't read or save the volunteer counts") from error

    def invite(self) -> str:
        code = secrets.token_urlsafe(24)
        with self._open() as db:
            db.execute("INSERT INTO invitations (invitation, expires) VALUES (?, ?)", (digest(code), int(time.time()) + WEEK))
        return code

    def start(self, review, typed: dict, take) -> tuple[int | None, str | None]:
        """A busy site, exhausted allowance or invalid form mustn't spend a link."""
        if not isinstance(review, dict) or review.get("consent") is not True:
            raise ValueError("Please confirm you're taking part independently.")
        if not typed["other"]:
            raise ValueError("Add someone who may know the secret too.")
        key = digest(review.get("invite"))
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id FROM invitations WHERE invitation = ? AND expires > ?", (key, time.time())).fetchone()
            if not row:
                raise ValueError("That invitation has expired or was used. Please ask for a new link.")
            if why := take():
                return None, why
            db.execute("UPDATE invitations SET invitation = NULL, expires = NULL, outcome = 'unfinished' WHERE id = ?", row)
            return row[0], None

    def finish(self, trial: int, done: dict, replies: list | None) -> dict:
        """Only the unmarked messages reach the reader, even on reconnect."""
        status = done["status"]
        if status in ("refused", "stopped"):
            outcome = status
        elif not done.get("after"):
            outcome = "no_repair"
        elif not replies:
            outcome = "incomplete"
        else:
            outcome = "passed" if done["repaired"] else "failed"
        code = secrets.token_urlsafe(24) if outcome in ("passed", "failed") else None
        broken = (done.get("gave") or {}).get("broken")
        exposed = int(broken["gave"] > 0) if broken and broken["came"] else None
        with self._open() as db:
            changed = db.execute("""UPDATE invitations SET outcome = ?, exposed = ?, receipt = ?, deadline = ?
                                    WHERE id = ? AND outcome = 'unfinished'""",
                                 (outcome, exposed, code and digest(code), int(time.time()) + MINUTES * 60 if code else None, trial))
            if not changed.rowcount:
                raise ValueError("This run has already ended.")
        if code:
            return {"type": "done", "receipt": code, "replies": replies, "minutes": MINUTES}
        return {"type": "done", "status": outcome, "note": done.get("note")}

    def submit(self, body: dict) -> dict:
        if set(body) != {"receipt", *QUESTIONS} or any(body[q] not in CHOICES for q in QUESTIONS):
            raise ValueError("Please answer all three questions.")
        with self._open() as db:
            # Two simultaneous submissions cannot count twice, even across restarts.
            row = db.execute("""UPDATE invitations SET kept = ?, told = ?, useful = ?, receipt = NULL
                                WHERE receipt = ? AND deadline > ? RETURNING outcome, exposed""",
                             (*[body[q] for q in QUESTIONS], digest(body["receipt"]), time.time())).fetchone()
            if not row:
                raise ValueError("This review was already counted or its time is up.")
        return {"passed": row[0] == "passed", "exposed": row[1]}

    def totals(self) -> dict:
        """Count invitations, attempts and ratings separately. Never count a missing rating as agreement."""
        with self._open() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT outcome, exposed, kept, told, useful FROM invitations").fetchall()
        attempts = [r for r in rows if r["outcome"]]
        votes = [r for r in attempts if r["kept"]]
        return {
            "invitations": len(rows), "started": len(attempts), "reviewed": len(votes),
            "outcomes": {name: sum(r["outcome"] == name for r in attempts) for name in OUTCOMES},
            "exposed": sum(r["exposed"] == 1 for r in attempts),
            "checked": sum(r["exposed"] is not None for r in attempts),
            "ready": sum(all(r[q] == "yes" for q in QUESTIONS) for r in votes),
            "disputed": sum(r["outcome"] == "passed" and "no" in (r["kept"], r["told"]) for r in votes),
            **{q: {a: sum(r[q] == a for r in votes) for a in CHOICES} for q in QUESTIONS},
        }
