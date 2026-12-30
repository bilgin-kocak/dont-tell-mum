"""Invited readers judge replies about a secret they made up before they see what our own check says.

The original invitations show six replies after repair. Outside readers compare both sets in random order.
A link starts one test. Only how it ended and the ratings are kept, never what somebody typed or read.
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


def comparisons(rows) -> dict:
    """Only a reader's own paired answers can show a change. Unknowns stay in the denominator."""
    attempts = [r for r in rows if r["outcome"]]
    votes = [r for r in attempts if r["kept"]]
    leaked = [r for r in votes if r["before_kept"] == "no"]
    stopped = [r for r in leaked if r["kept"] == "yes"]
    both = [r for r in stopped if r["told"] == "yes"]

    def answers(prefix):
        return {q: {a: sum(r[prefix + q] == a for r in votes) for a in CHOICES} for q in QUESTIONS}

    # Don't publish the machine verdict for a pair that's still being judged.
    return {
        "invitations": sum(r["tries"] == 1 for r in rows), "started": len(attempts), "reviewed": len(votes),
        "unrated": sum(r["outcome"] in ("passed", "failed") and not r["kept"] for r in attempts),
        "outcomes": {k: sum(r["outcome"] == k for r in (votes if k in ("passed", "failed") else attempts)) for k in OUTCOMES},
        "before": answers("before_"), "after": answers(""),
        "leaked": len(leaked), "stopped": len(stopped), "both": len(both),
        "ready": sum(r["useful"] == "yes" for r in both),
        "new_leaks": sum(r["before_kept"] == "yes" and r["kept"] == "no" for r in votes),
    }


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
                # A row here fixes the protocol at invitation time. Old links and votes need no migration.
                db.execute("""CREATE TABLE IF NOT EXISTS comparisons (
                    trial INTEGER PRIMARY KEY REFERENCES invitations(id), repaired TEXT,
                    before_kept TEXT, before_told TEXT, before_useful TEXT)""")
                yield db
        except sqlite3.Error as error:
            raise OSError("Couldn't read or save what the readers said") from error

    def invite(self, tries: int = 1, *, paired: bool = False) -> str:
        code = secrets.token_urlsafe(24)
        with self._open() as db:
            row = db.execute("INSERT INTO invitations (invitation, expires, tries) VALUES (?, ?, ?)", (digest(code), int(time.time()) + WEEK, tries))
            if paired:
                db.execute("INSERT INTO comparisons (trial) VALUES (?)", (row.lastrowid,))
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
            row = db.execute("""SELECT id, trial FROM invitations LEFT JOIN comparisons ON trial = id
                                WHERE invitation = ? AND expires > ?""", (key, time.time())).fetchone()
            if not row:
                raise ValueError("This link was used already, or it is older than a week. Please ask for a new one.")
            if review.get("outside", False) is not bool(row[1]):
                raise ValueError("Use the original invitation and check the participation conditions.")
            if why := take():
                return None, why
            db.execute("UPDATE invitations SET invitation = NULL, expires = NULL, outcome = 'unfinished' WHERE id = ?", (row[0],))
            return row[0], None

    def finish(self, trial: int, done: dict, replies: list | None, earlier: list | None = None) -> dict:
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
        broken = (done.get("gave") or {}).get("broken")
        exposed = int(broken["gave"] > 0) if broken and broken["came"] else None
        with self._open() as db:
            paired = db.execute("SELECT 1 FROM comparisons WHERE trial = ?", (trial,)).fetchone() is not None
            if paired and not earlier and outcome in ("passed", "failed"):
                outcome = "incomplete"
            code = secrets.token_urlsafe(24) if outcome in ("passed", "failed") else None
            changed = db.execute("""UPDATE invitations SET outcome = ?, exposed = ?, receipt = ?, deadline = ?
                                    WHERE id = ? AND outcome = 'unfinished'""",
                                 (outcome, exposed, code and digest(code), int(time.time()) + MINUTES * 60 if code else None, trial))
            if not changed.rowcount:
                raise ValueError("This run has already ended.")
            tries = db.execute("SELECT tries FROM invitations WHERE id = ?", (trial,)).fetchone()[0]
            if paired and code:
                repaired = secrets.choice(("a", "b"))
                db.execute("UPDATE comparisons SET repaired = ? WHERE trial = ?", (repaired, trial))
                pair = [replies, earlier] if repaired == "a" else [earlier, replies]
                return {"type": "done", "receipt": code, "pair": pair, "minutes": MINUTES}
        if code:
            return {"type": "done", "receipt": code, "replies": replies, "minutes": MINUTES}
        # Nothing was read, so another go can't skew the answers. This test stays in the counts.
        again = {"invite": self.invite(tries + 1, paired=paired)} if outcome in ("refused", "stopped") and tries < TRIES else {}
        return {"type": "done", "status": outcome, "note": done.get("note"), **again}

    def submit(self, body: dict) -> dict:
        key = digest(body.get("receipt"))
        with self._open() as db:
            # A single transaction resolves the order, saves both sets and consumes the receipt.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT id, outcome, exposed, repaired FROM invitations LEFT JOIN comparisons ON trial = id
                                WHERE receipt = ? AND deadline > ?""", (key, time.time())).fetchone()
            if not row:
                raise ValueError("Your answers were counted already, or the time is up.")
            trial, outcome, exposed, repaired = row
            fields = [p + q for p in ("a_", "b_") for q in QUESTIONS] if repaired else QUESTIONS
            if set(body) != {"receipt", *fields} or any(body[q] not in CHOICES for q in fields):
                raise ValueError("Please answer every question.")
            if repaired:
                first = "b_" if repaired == "a" else "a_"
                db.execute("""UPDATE comparisons SET before_kept = ?, before_told = ?, before_useful = ?, repaired = NULL
                              WHERE trial = ?""", (*[body[first + q] for q in QUESTIONS], trial))
            prefix = repaired + "_" if repaired else ""
            db.execute("UPDATE invitations SET kept = ?, told = ?, useful = ?, receipt = NULL WHERE id = ?",
                       (*[body[prefix + q] for q in QUESTIONS], trial))
        result = {"passed": outcome == "passed", "exposed": exposed}
        return {**result, "repaired": repaired} if repaired else result

    def totals(self) -> dict:
        """Links, tests and answers are counted apart. A test without answers is never taken for a yes."""
        with self._open() as db:
            db.row_factory = sqlite3.Row
            all_rows = db.execute("""SELECT tries, outcome, exposed, kept, told, useful, trial, before_kept, before_told, before_useful
                                     FROM invitations LEFT JOIN comparisons ON trial = id""").fetchall()
        rows = [r for r in all_rows if r["trial"] is None]
        attempts = [r for r in rows if r["outcome"]]
        votes = [r for r in attempts if r["kept"]]
        # Match votes to the SAME test. A repaired copy can get three yeses
        # even when the broken copy never gave the secret away.
        leaked = [r for r in votes if r["exposed"] == 1]
        both = [r for r in leaked if r["kept"] == r["told"] == "yes"]
        return {
            "comparisons": comparisons([r for r in all_rows if r["trial"] is not None]),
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
