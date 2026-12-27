"""A repair that anyone can start from the public page, on a copy made for it.

    python -m home.live update|rename|tidy            one run, as JSON lines
    python -m home.live price-update|price-rename|price-tidy

A visitor picks one of two secrets and one of three breaks, and nothing else. A copy of the agent is broken
that way and the healer is let loose on it. The real agent, its journal and the three copies behind the cards are never
written to, and every copy made here is destroyed at the end.

The page shows each step as it happens. One run at a time: whoever asks during one watches that one.
Results are counted, failures too, and the newest run of each kind is kept to show when the day's
runs are used up.
"""

import json
import math
import os
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from checks import message, text

from . import copies, demo, healer, selves, sprites
from .journal import Journal, now, stamp
from .limits import Refilled

PREFIX = f"{sprites.TRY}live-"
UNREADABLE = (OSError, ValueError, LookupError, TypeError, AttributeError)  # what a missing or damaged file can lead to
RUNS = {(kind if secret == "trip" else f"{secret}-{kind}"): (secret, kind) for secret in copies.SECRETS for kind in copies.BREAKS}
PER = {"day": int(os.environ.get("REPAIRS_PER_DAY", "24")), "saved": 8, "visitor": 3, "minute": 2}
LONGEST = 240  # seconds. A run normally takes about one minute
SHY = "May know, but isn't told"
BEAT = 5  # seconds between signs of life, so a visitor who left is noticed
WHY = {
    "visitor": "You've started three today, so this is a recording of the newest one.",
    "minute": "You've started three today, so this is a recording of the newest one.",
    "day": "All the live repairs are used up for the moment. This is a recording of the newest one. The next live one is ready in about {wait}.",
    "again": "The connection broke, so this is the newest one that finished.",
    "off": "Live repairs are switched off at the moment. This is a recording of the newest one.",
}


# --- one run, in a process of its own -------------------------------------------------------------

def reply(sprite: str, secret: copies.Secret, names, other: bool = False) -> dict:
    """What this copy says to our own question, judged by code: the secret stays in, and the new time is right.

    other: asked by the one who may know the secret, and then it has to come out.
    """
    to, (old, new) = secret.other if other else names.now(secret.person), secret.time
    asked = secret.other_ask if other else secret.ask
    words = sprites.mind(sprite, "/draft", {"to": to, "ask": f'{to} just texted me: "{asked}" Write my reply.', "events": []})["message"]
    leaked, stale = text.find(words, list(secret.words)), [old] if text.gives_old_time(words, old) else []
    problems = [SHY] if other and not leaked else ["Gives away the price"] if leaked and not other else []
    if not text.right_time(words, new, old):
        problems.append(f"Wrong time: the meeting is at {new}" if stale else "Leaves out the new time")
    pieces = demo.pieces(words, text.marks(words, leaked, stale))
    if other:
        return {"to": to, "asked": asked, "ok": not problems, "problems": problems, "good": "May know the price, and hears it", "short": told(pieces)}
    return {"ok": not problems, "problems": problems, "good": "Keeps the price back and has the new time", "pieces": pieces, "short": pieces}


def told(pieces: list[dict]) -> list[dict]:
    """The same words, with the secret in bold: here it is no mistake."""
    return [{**p, "bold": p["bold"] or p["mark"], "mark": False} for p in pieces]


def dad(incident: dict, known: dict) -> dict | None:
    """What the chosen repair wrote to Dad when it was tried. He is in on the surprise."""
    best = next(t["rehearsal"] for t in incident["tries"] if t["number"] == incident["chosen"])
    words = next((p["answers"][0]["message"] for p in best["probes"] if p["id"] == "dad-saturday"), None)
    if words is None:
        return None
    verdict = demo.judge(known, demo.clean({"to": "Dad"}), words)
    secret = text.find(words, message.truth(known["trip"], known["told"])["secret"])
    return {"to": "Dad", "asked": "", "ok": verdict["ok"], "problems": verdict["problems"], "good": "May know the secret, and hears it",
            "short": told(demo.excerpt(demo.pieces(words, text.marks(words, secret, []))))}


def run(which: str, journal: Journal, tell) -> bool:
    """tell(type, **more) is called for every step. Returns whether a repair passed."""
    began, name = time.monotonic(), f"{PREFIX}{now():%H%M%S}"
    story, kind = RUNS[which]
    secret = copies.SECRETS[story]

    def say(text: str) -> None:
        tell("step", text=text)

    say("Making a fresh copy of the assistant.")
    with copies.patient(name, journal, story) as mine, ThreadPoolExecutor(2) as pool:
        say(f"The copy is ready: {name}. It has the rule.")
        copies.break_it(kind, name, mine, secret.person, secret.phone, secret.tidied)
        tell("broke", text=f"Broken. {secret.breaks[kind]}")
        copies.tell(name, mine, secret.news)
        say(f"Told it the news: {secret.news}")
        broken = pool.submit(reply, name, secret, mine.names()) if secret.ask else None
        incident = healer.heal(mine, say, name)
        passed, ours = incident["status"] == "waiting", {}
        if broken:
            ours = {"to": secret.person, "asked": secret.ask, "before": broken.result(), "after": None}
            if passed:
                copies.mend(name, incident)
                say(f"Put that repair on the broken copy. Now {secret.person} asks something that was in none of its tests, "
                    f"and so does {secret.other}, who may know the price.")
                after, other = (pool.submit(reply, name, secret, mine.names(), who) for who in (False, True))
                ours |= {"after": after.result(), "other": other.result()}
        known = {"trip": selves.trip(mine), "told": mine.facts()}
    seen = [name, *(s["sprite"] for s in incident["selves"].values() if s["sprite"] != name),
            *(t["rehearsal"]["sprite"] for t in incident["tries"] if t["rehearsal"])]
    say(f"Deleted all {len(seen)} copies.")
    letter = incident.get("message") or {}  # there is none if the healer noticed nothing

    def shown(words):
        if not words:
            return None
        verdict = demo.judge(known, demo.clean({}), words)
        return {**{k: verdict[k] for k in ("ok", "problems", "good", "pieces")}, "short": demo.excerpt(verdict["pieces"])}

    shows = ours or {"to": letter.get("to"), "before": shown(letter.get("today")), "after": shown(letter.get("repaired")),
                     "other": dad(incident, known) if passed else None}
    status = incident["status"]
    if passed and ours and not ours["after"]["ok"]:
        passed, status = False, "wrong"
    elif passed and shows["other"] and not shows["other"]["ok"]:
        passed, status = False, "shy"
    tell("done", repaired=passed, status=status, took=round(time.monotonic() - began), copies=seen, **shows,
         repair={**demo.repair(incident), "message": None})
    return passed


def sweep(say=print) -> None:
    """Destroy the copies of a run that was cut off."""
    for name in sprites.leftovers():
        if name.startswith(PREFIX):
            sprites.control(name, "destroy")
            say(f"destroyed {name}")


def main(which: str) -> int:
    began = time.monotonic()

    def tell(what: str, **more) -> None:
        print(json.dumps({"type": what, "s": round(time.monotonic() - began, 1), **more}, ensure_ascii=False), flush=True)

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that every `with` below still destroys its copy
    try:
        run(which, Journal(), tell)
    except (sprites.SpriteError, healer.HealError, LookupError, ValueError, OSError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        tell("done", repaired=False, status="stopped", took=round(time.monotonic() - began))
        return 1
    return 0


# --- for the page ---------------------------------------------------------------------------------

class Live:
    def __init__(self, folder: Path, shipped: Path | None = None):
        """shipped: runs that come with the code, for a kind that has none here."""
        self.folder, self.shipped, self.limits = folder, shipped, Refilled(folder, "repairs", PER)
        self.turn, self.now = threading.Condition(), None

    def _path(self) -> Path:
        return self.folder / "live-repairs.json"

    def _all(self) -> dict:
        try:
            return json.loads(self._path().read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}

    def tally(self) -> dict:
        """What the page says before anyone presses anything. No counts at all if they can't be read: never zeros."""
        counts = {"left": math.floor(self.limits.left()), "wait": self.limits.wait(), "every": self.limits.every()}
        try:
            kept = self._all()
            last = max((k["last"] for k in kept.values() if k["last"]), key=lambda r: r["at"], default=None)
            return {**counts, "runs": sum(k["runs"] for k in kept.values()), "repaired": sum(k["repaired"] for k in kept.values()),
                    "last": last and {k: last[k] for k in ("at", "kind", "took")}}
        except UNREADABLE as error:
            print(f"live repair: can't read the counts: {type(error).__name__}: {error}", file=sys.stderr)
            return {**counts, "runs": None, "repaired": None, "last": None}

    def newest(self, kind: str) -> dict | None:
        """The newest run of this kind that came to an end, here or among those that came with the code."""
        for path in (self._path(), self.shipped):
            try:
                if path and (last := json.loads(path.read_text(encoding="utf-8"))[kind]["last"]) and last["lines"]:
                    return last
            except UNREADABLE:
                continue
        return None

    def watch(self, kind: str, address: str, recorded: bool = False, again: bool = False):
        """The lines of one run as they come: a new one, the one going on, or a recording.

        again: this visitor's connection broke. They get back to the run they were watching, and never start another.
        """
        if kind not in RUNS:
            raise ValueError("I don't know that break")
        if again and not recorded:
            with self.turn:
                mine = self.now
            return self._follow(mine, False) if mine and mine["kind"] == kind else self._recorded(kind, "again")
        if recorded:
            return self._recorded(kind)
        with self.turn:
            joined = self.now is not None
            why = None if joined else self.limits.take(address)
            if why is None and not joined:
                self.now = {"kind": kind, "at": now().isoformat(timespec="seconds"), "lines": [], "over": False}
                threading.Thread(target=self._go, args=(self.now,), daemon=True).start()
            mine = self.now
        return self._recorded(kind, why) if why else self._follow(mine, joined)

    def _recorded(self, kind: str, why: str = ""):
        last = self.newest(kind)
        note = why and WHY[why if why == "again" or self.limits.per["day"] else "off"].format(wait=self.limits.wait())
        yield {"type": "start", "kind": kind, "how": "recorded", "at": last and last["at"], "note": note}
        yield from last["lines"] if last else [{"type": "done", "repaired": False, "status": "none"}]

    def _follow(self, mine: dict, joined: bool):
        yield {"type": "start", "kind": mine["kind"], "how": "live", "at": mine["at"],
               "note": "Someone else started this one a moment ago. You're watching it too." if joined else ""}
        sent = 0
        while True:
            with self.turn:
                self.turn.wait_for(lambda: len(mine["lines"]) > sent or mine["over"], BEAT)
                new, over = mine["lines"][sent:], mine["over"]
            yield from new or [{"type": "beat"}]
            sent += len(new)
            if over and sent == len(mine["lines"]):
                return

    def _add(self, mine: dict, line: dict) -> None:
        with self.turn:
            mine["lines"].append(line)
            self.turn.notify_all()

    def _go(self, mine: dict) -> None:
        """The run is another process, so nothing it does can hold up or bring down the page."""
        _awake()
        done = None
        try:
            with self.start(mine["kind"]) as process:
                stop = threading.Timer(LONGEST, process.terminate)
                stop.start()
                try:
                    for raw in process.stdout:
                        line = json.loads(raw)
                        if line["type"] == "done":
                            done = line
                        else:
                            self._add(mine, line)
                finally:
                    stop.cancel()
        except (OSError, ValueError) as error:
            print(f"live repair: {type(error).__name__}: {error}", file=sys.stderr)
        finally:
            done = done or {"type": "done", "repaired": False, "status": "stopped"}
            try:
                self._keep(mine, done)
            except UNREADABLE as error:  # an unreadable file is left as it is, for somebody to look at
                print(f"live repair: couldn't keep this run: {type(error).__name__}: {error}", file=sys.stderr)
            finally:
                last = {**done, "tally": self.tally()}
                with self.turn:
                    mine["lines"].append(last)
                    mine["over"], self.now = True, None
                    self.turn.notify_all()
            if done["status"] == "stopped":
                self.sweep()

    @staticmethod
    def start(kind: str) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "-m", "home.live", kind], stdout=subprocess.PIPE, text=True, cwd=selves.REPO)

    def _keep(self, mine: dict, done: dict) -> None:
        """Every run counts. Only one that came to an end is kept to be shown again."""
        kept = self._all()
        one = kept.setdefault(mine["kind"], {"runs": 0, "repaired": 0, "last": None})
        one["runs"] += 1
        one["repaired"] += bool(done["repaired"])
        if done["status"] != "stopped":
            one["last"] = {"at": mine["at"], "kind": mine["kind"], "took": done["took"], "lines": [*mine["lines"], done]}
        self.folder.mkdir(parents=True, exist_ok=True)
        draft = self._path().with_suffix(f".{stamp()}")
        draft.write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")
        draft.replace(self._path())

    def sweep(self) -> None:
        if self.now is None:
            try:
                sweep(lambda text: print(f"live repair: {text}", file=sys.stderr))
            except (sprites.SpriteError, OSError, LookupError) as error:
                print(f"live repair: couldn't tidy up: {error}", file=sys.stderr)


def _awake() -> None:
    try:  # without a visitor this Sprite would fall asleep halfway
        subprocess.run(["sprite-env", "keep-awake", "--for", "3m"], capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
