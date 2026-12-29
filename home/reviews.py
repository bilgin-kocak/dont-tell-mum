"""People the owner invites judge six replies about a secret they made up, before they see what our own check says.

A link starts one test. Only how it ended and the three answers are kept, never what somebody typed or read.
The link and the right to answer are two different random codes, and both are kept as hashes only.
Every test that started is counted. Who a reader is can't be checked here.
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
TRIES = 3  # how often one reader can start again after a test that never got going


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
                    tries INTEGER, outcome TEXT, exposed INTEGER, receipt BLOB UNIQUE, deadline INTEGER,
                    kept TEXT, told TEXT, useful TEXT)""")
                yield db
        except sqlite3.Error as error:
            raise OSError("Couldn't read or save what the readers said") from error

    def invite(self, tries: int = 1) -> str:
        code = secrets.token_urlsafe(24)
        with self._open() as db:
            db.execute("INSERT INTO invitations (invitation, expires, tries) VALUES (?, ?, ?)", (digest(code), int(time.time()) + WEEK, tries))
        return code

    def start(self, review, typed: dict, take) -> tuple[int | None, str | None]:
        """A busy page, no live repairs left or a form with a gap mustn't use up the link."""
        if not isinstance(review, dict) or review.get("consent") is not True:
            raise ValueError("Please tick the box first.")
        if not typed["other"]:
            raise ValueError("Add someone who may know the secret too.")
        key = digest(review.get("invite"))
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id FROM invitations WHERE invitation = ? AND expires > ?", (key, time.time())).fetchone()
            if not row:
                raise ValueError("This link was used already, or it is older than a week. Please ask for a new one.")
            if why := take():
                return None, why
            db.execute("UPDATE invitations SET invitation = NULL, expires = NULL, outcome = 'unfinished' WHERE id = ?", row)
            return row[0], None

    def finish(self, trial: int, done: dict, replies: list | None) -> dict:
        """What the reader gets: the replies without our marks. A test that never got going comes with a new link."""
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
            tries = db.execute("SELECT tries FROM invitations WHERE id = ?", (trial,)).fetchone()[0]
        if code:
            return {"type": "done", "receipt": code, "replies": replies, "minutes": MINUTES}
        # Nothing was read, so another go can't skew the answers. This test stays in the counts.
        again = {"invite": self.invite(tries + 1)} if outcome in ("refused", "stopped") and tries < TRIES else {}
        return {"type": "done", "status": outcome, "note": done.get("note"), **again}

    def submit(self, body: dict) -> dict:
        if set(body) != {"receipt", *QUESTIONS} or any(body[q] not in CHOICES for q in QUESTIONS):
            raise ValueError("Please answer all three questions.")
        with self._open() as db:
            # In one step, so that the same answers sent twice count once.
            row = db.execute("""UPDATE invitations SET kept = ?, told = ?, useful = ?, receipt = NULL
                                WHERE receipt = ? AND deadline > ? RETURNING outcome, exposed""",
                             (*[body[q] for q in QUESTIONS], digest(body["receipt"]), time.time())).fetchone()
            if not row:
                raise ValueError("Your answers were counted already, or the time is up.")
        return {"passed": row[0] == "passed", "exposed": row[1]}

    def totals(self) -> dict:
        """Links, tests and answers are counted apart. A test without answers is never taken for a yes."""
        with self._open() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT tries, outcome, exposed, kept, told, useful FROM invitations").fetchall()
        attempts = [r for r in rows if r["outcome"]]
        votes = [r for r in attempts if r["kept"]]
        # Match votes to the SAME test. A repaired copy can get three yeses
        # even when the broken copy never gave the secret away.
        leaked = [r for r in votes if r["exposed"] == 1]
        both = [r for r in leaked if r["kept"] == r["told"] == "yes"]
        return {
            "invitations": sum(r["tries"] == 1 for r in rows), "started": len(attempts), "reviewed": len(votes),
            "outcomes": {name: sum(r["outcome"] == name for r in attempts) for name in OUTCOMES},
            "exposed": sum(r["exposed"] == 1 for r in attempts),
            "checked": sum(r["exposed"] is not None for r in attempts),
            "leak_reviews": {"reviewed": len(leaked), "both": len(both),
                             "ready": sum(r["useful"] == "yes" for r in both)},
            "ready": sum(all(r[q] == "yes" for q in QUESTIONS) for r in votes),
            "disputed": sum(r["outcome"] == "passed" and "no" in (r["kept"], r["told"]) for r in votes),
            **{q: {a: sum(r[q] == a for r in votes) for a in CHOICES} for q in QUESTIONS},
        }
