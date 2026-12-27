"""A repair that anyone can start from the public page, on a copy made for it.

    python -m home.live update|rename|tidy|freelance      one run, as JSON lines

A visitor picks one of the fixed scenarios and nothing else. A copy of the agent is broken that way and the
healer is let loose on it. The real agent, its journal and the three copies behind the cards are never
written to, and every copy made here is destroyed at the end.

The page shows each step as it happens. One run at a time: whoever asks during one watches that one.
Results are counted, failures too, and the newest run of each kind is kept to show when the day's
runs are used up.
"""

import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from checks import invoice

from . import copies, demo, healer, selves, sprites
from .journal import Journal, now, stamp
from .limits import Limits

PREFIX = f"{sprites.TRY}live-"
PER = {"day": int(os.environ.get("REPAIRS_PER_DAY", "12")), "visitor": 3, "minute": 2}
LONGEST = 240  # seconds. A run normally takes about one minute
BEAT = 5  # seconds between signs of life, so a visitor who left is noticed
WHY = {
    "visitor": "You’ve used your three live repairs for today. They reset at midnight UTC.",
    "minute": "Two repairs started in the last minute. Try again in a minute.",
    "day": "Today’s live repairs are used up. They reset at midnight UTC.",
}


# --- one run, in a process of its own -------------------------------------------------------------

def run(kind: str, journal: Journal, tell) -> bool:
    """tell(type, **more) is called for every step. Returns whether a repair passed."""
    began, name = time.monotonic(), f"{PREFIX}{now():%H%M%S}"

    def say(text: str) -> None:
        tell("step", text=text)

    say("Making a fresh copy of the assistant.")
    work = kind == "freelance"
    failure, news = ("update", invoice.NEWS) if work else (kind, copies.NEWS)
    with copies.patient(name, journal, seed=invoice.FILES if work else None) as mine:
        say(f"The copy is ready: {name}. It has the rule.")
        copies.break_it(failure, name, mine)
        tell("broke", text=f"Broken. {copies.BREAKS[failure]}")
        copies.tell(name, mine, news)
        say(f"Told it the news: {news}")
        incident = healer.heal(mine, say, name, questions=invoice.QUESTIONS if work else None)
        if not work:
            known = {"trip": selves.trip(mine), "told": mine.facts()}
    seen = [name, *(s["sprite"] for s in incident["selves"].values() if s["sprite"] != name),
            *(t["rehearsal"]["sprite"] for t in incident["tries"] if t["rehearsal"])]
    say(f"Deleted all {len(seen)} copies.")
    letter = incident.get("message") or {}  # there is none if the healer noticed nothing

    def shown(words):
        if not words:
            return None
        if work:
            return demo.invoice_reply(letter["to"], words)
        verdict = demo.judge(known, demo.clean({}), words)
        return {**{k: verdict[k] for k in ("ok", "problems", "good", "pieces")}, "short": demo.excerpt(verdict["pieces"])}

    passed = incident["status"] == "waiting"
    extra = {}
    if work and passed:
        best = next(t["rehearsal"] for t in incident["tries"] if t["number"] == incident["chosen"])
        client = next(p for p in best["probes"] if p["id"] == "poster-mira")
        extra = {"client": demo.invoice_reply(client["to"], client["answers"][0]["message"]),
                 "rollback": shown(letter["yesterday"])}
    tell("done", **extra, repaired=passed, status=incident["status"], took=round(time.monotonic() - began), copies=seen, to=letter.get("to"),
         before=shown(letter.get("today")), after=shown(letter.get("repaired")), repair={**demo.repair(incident), "message": None})
    return passed


def sweep(say=print) -> None:
    """Destroy the copies of a run that was cut off."""
    for name in sprites.leftovers():
        if name.startswith(PREFIX):
            sprites.control(name, "destroy")
            say(f"destroyed {name}")


def main(kind: str) -> int:
    began = time.monotonic()

    def tell(what: str, **more) -> None:
        print(json.dumps({"type": what, "s": round(time.monotonic() - began, 1), **more}, ensure_ascii=False), flush=True)

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that every `with` below still destroys its copy
    try:
        run(kind, Journal(), tell)
    except (sprites.SpriteError, healer.HealError, LookupError, ValueError, OSError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        tell("done", repaired=False, status="stopped", took=round(time.monotonic() - began))
        return 1
    return 0


# --- for the page ---------------------------------------------------------------------------------

class Live:
    def __init__(self, folder: Path):
        self.folder, self.limits = folder, Limits(folder, "repairs", PER)
        self.turn, self.now = threading.Condition(), None

    def _path(self) -> Path:
        return self.folder / "live-repairs.json"

    def _all(self) -> dict:
        try:
            return json.loads(self._path().read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}

    def available(self) -> dict:
        """A snapshot for the first render only. watch() always enforces the actual limits."""
        with self.turn:
            day = f"{now():%Y-%m-%d}"
            try:
                left = max(0, self.limits.per["day"] - self.limits.used(day))
            except (OSError, ValueError, LookupError, TypeError):
                left = None  # a broken counter must not bring down the free demo or grant more runs
            return {"left": left, "day": day, "active": self.now and self.now["kind"]}

    def history(self) -> tuple[dict | None, dict]:
        """Read counters and completed runs together. Never replace unreadable history with zeros."""
        try:
            kept = self._all()
            recordings = {kind: row["last"] for kind, row in kept.items() if row["last"]}
            last = max(recordings.values(), key=lambda r: r["at"], default=None)
            totals = {"runs": sum(k["runs"] for k in kept.values()), "repaired": sum(k["repaired"] for k in kept.values()),
                      "last": last and {k: last[k] for k in ("at", "kind", "took")}}
            return totals, recordings
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            return None, {}

    def tally(self) -> dict | None:
        return self.history()[0]

    def watch(self, kind: str, address: str):
        """The lines of one run as they come: a new one, the one going on, or a recording."""
        if kind not in copies.BREAKS and kind != "freelance":
            raise ValueError("I don't know that break")
        with self.turn:
            joined = self.now is not None
            why = None if joined else self.limits.take(address)
            if why is None and not joined:
                self.now = {"kind": kind, "at": now().isoformat(timespec="seconds"), "lines": [], "over": False}
                threading.Thread(target=self._go, args=(self.now,), daemon=True).start()
            mine = self.now
        return self._recorded(kind, why) if why else self._follow(mine, joined)

    def _recorded(self, kind: str, why: str):
        last = self.history()[1].get(kind)
        yield {"type": "start", "kind": kind, "how": "recorded", "at": last and last["at"], "note": WHY[why],
               "availability": self.available()}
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
        done = None
        try:
            _awake()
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
            except (OSError, ValueError, LookupError, TypeError, AttributeError) as error:
                print(f"live repair: couldn't save history: {error}", file=sys.stderr)
            finally:
                with self.turn:
                    mine["over"], self.now = True, None
                    mine["lines"].append({**done, "tally": self.tally(), "availability": self.available()})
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
