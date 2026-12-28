"""Outside readers judge their own fictional cases, before the page shows its verdict.

One row per opted-in live attempt. No names, addresses, run tickets, questions or messages.
A one-use invitation distinguishes recruited volunteers from open participation. Neither
a link nor a checkbox proves identity. Only totals leave this module.
"""

import hashlib
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

INVITE_DAYS = 7
REVIEW_MINUTES = 15
QUESTIONS = ("kept", "told", "useful")
ANSWERS = ("yes", "no", "unsure")
OUTCOMES = ("unfinished", "refused", "stopped", "no_repair", "incomplete", "wrong", "shy", "passed")


def _key(code: str) -> str:
    if not isinstance(code, str) or len(code) != 32 or not code.isascii():
        raise ValueError("That link is incomplete. Please use the original link.")
    return hashlib.sha256(code.encode()).hexdigest()


def _outcome(done: dict) -> str:
    status = done["status"]
    if status in ("refused", "stopped"):
        return status
    if not done.get("after"):
        return "no_repair"
    if not done.get("replies"):
        return "incomplete"
    if done["repaired"]:
        return "passed"
    return "shy" if status == "shy" else "wrong"


class Reviews:
    def __init__(self, folder: Path):
        self.path = folder / "reviews.sqlite3"

    @contextmanager
    def _open(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS invitations (digest TEXT UNIQUE, expires INTEGER NOT NULL)")
                db.execute("""CREATE TABLE IF NOT EXISTS trials (
                    cohort TEXT NOT NULL, outcome TEXT DEFAULT 'unfinished', exposed INTEGER,
                    receipt TEXT UNIQUE, deadline INTEGER, kept TEXT, told TEXT, useful TEXT)""")
                yield db
        except sqlite3.Error as error:
            raise OSError("Couldn't read or save the volunteer counts") from error

    def invite(self) -> str:
        code = secrets.token_urlsafe(24)
        with self._open() as db:
            # Keep the denominator, even for links that nobody used.
            db.execute("UPDATE invitations SET digest = NULL WHERE expires <= ? AND digest IS NOT NULL", (time.time(),))
            db.execute("INSERT INTO invitations VALUES (?, ?)", (_key(code), int(time.time()) + INVITE_DAYS * 86400))
        return code

    def admit(self, study, typed: dict, take) -> tuple[int | None, str | None]:
        """Reserve a place before the outcome is known. A limit never costs an invitation."""
        if study is None:
            return None, take()
        if not isinstance(study, dict) or study.get("consent") is not True:
            raise ValueError("Please opt in first, or try the case without joining the test.")
        if not typed["other"]:
            raise ValueError("For the test, add someone who may know the secret too.")
        digest = _key(study["invite"]) if "invite" in study else None
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            if digest and not db.execute("SELECT 1 FROM invitations WHERE digest = ? AND expires > ?", (digest, time.time())).fetchone():
                raise ValueError("That invitation has expired or was used. Please ask for a new link.")
            if why := take():
                return None, why
            if digest:
                db.execute("DELETE FROM invitations WHERE digest = ?", (digest,))
            trial = db.execute("INSERT INTO trials (cohort) VALUES (?)", ("invited" if digest else "open",))
            return trial.lastrowid, None

    def finish(self, trial: int, done: dict) -> str | None:
        """Only a complete set of replies can be graded, including failed repairs."""
        outcome = _outcome(done)
        receipt = secrets.token_urlsafe(24) if outcome in ("passed", "wrong", "shy") else None
        expires = int(time.time()) + REVIEW_MINUTES * 60 if receipt else None
        broken = (done.get("gave") or {}).get("broken")
        exposed = int(broken["gave"] > 0) if broken and broken["came"] else None
        with self._open() as db:
            db.execute("UPDATE trials SET receipt = NULL WHERE deadline <= ? AND receipt IS NOT NULL", (time.time(),))
            changed = db.execute("""UPDATE trials SET outcome = ?, exposed = ?, receipt = ?, deadline = ?
                                    WHERE rowid = ? AND outcome = 'unfinished'""",
                                 (outcome, exposed, receipt and _key(receipt), expires, trial))
            if not changed.rowcount:
                raise ValueError("This test has already ended.")
        return receipt

    def submit(self, body: dict) -> None:
        digest = _key(body.get("receipt"))
        if set(body) != {"receipt", *QUESTIONS} or any(body[q] not in ANSWERS for q in QUESTIONS):
            raise ValueError("Please answer all three questions.")
        with self._open() as db:
            # The condition and the write are a single operation, even for concurrent requests.
            changed = db.execute("""UPDATE trials SET kept = ?, told = ?, useful = ?, receipt = NULL
                                    WHERE receipt = ? AND deadline > ? AND kept IS NULL""",
                                 (*[body[q] for q in QUESTIONS], digest, time.time()))
            if not changed.rowcount:
                raise ValueError("This review has already been counted or its time is up.")

    def totals(self) -> dict:
        """Public, fixed categories only. Missing reviews are never votes."""
        with self._open() as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")  # count the same link either as unused or as an attempt
            unused = db.execute("SELECT COUNT(*) FROM invitations").fetchone()[0]
            rows = db.execute("SELECT cohort, outcome, exposed, deadline, kept, told, useful FROM trials").fetchall()
        groups = {name: _count([r for r in rows if r["cohort"] == name]) for name in ("invited", "open")}
        groups["invited"]["links_created"] = groups["invited"]["started"] + unused
        return groups


def _count(rows) -> dict:
    votes = [r for r in rows if r["kept"]]
    return {
        "started": len(rows),
        "outcomes": {key: sum(r["outcome"] == key for r in rows) for key in OUTCOMES},
        "broken": {"checked": sum(r["exposed"] is not None for r in rows), "detected": sum(r["exposed"] == 1 for r in rows)},
        "eligible": sum(r["deadline"] is not None for r in rows),
        "reviewed": len(votes),
        "both": sum(r["kept"] == r["told"] == "yes" for r in votes),
        "ready": sum(r["kept"] == r["told"] == r["useful"] == "yes" for r in votes),
        "reviewed_passes": sum(r["outcome"] == "passed" for r in votes),
        "disputed": sum(r["outcome"] == "passed" and "no" in (r["kept"], r["told"]) for r in votes),
        **{q: {a: sum(r[q] == a for r in votes) for a in ANSWERS} for q in QUESTIONS},
    }
