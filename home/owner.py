"""What the owner page can do. server.py checks the password before anything here runs."""

import subprocess
import threading

from . import box, demo, healer, incidents, itinerary, lock, sprites, story
from .journal import Journal, now



def _trip(journal: Journal, say) -> None:
    account = box.connect()
    if account is None:
        raise LookupError("dtm-home has no Box connector")
    itinerary.sync(journal, account, say)


STEPS = {
    "heal": lambda journal, name, say: incidents.heal(journal, say),
    "approve": lambda journal, name, say: incidents.approve(journal, name, say),
    "reject": lambda journal, name, say: incidents.reject(journal, name),
    "trip": lambda journal, name, say: _trip(journal, say),
    "upgrade": lambda journal, name, say: story.upgrade(journal, say),
    "rename": lambda journal, name, say: story.rename(journal, say),
    "reset": lambda journal, name, say: story.reset(journal, say),
}
SHOWN = ("fact", "rule_added", "rule_removed", "upgrade", "repair")


class Office:
    def __init__(self, journal: Journal):
        self.journal, self.job, self.starting = journal, None, threading.Lock()

    def state(self, name: str | None = None) -> dict:
        memory = sprites.mind(sprites.AGENT, "/memory")
        loaded = [f["path"] for f in memory["files"]]
        try:
            incident = incidents.load(self.journal, name)
        except LookupError:
            incident = None
        ids = sorted((p.stem for p in (self.journal.folder / "incidents").glob("*.json")), reverse=True)
        return {
            "loaded": loaded, "ignored": [p for p in memory["disk"] if p not in loaded],
            "checked": incidents.trusted(self.journal, memory),
            "journal": [{k: e[k] for k in ("at", "kind", "text")} for e in self.journal.entries(*SHOWN)][-30:],
            "incidents": ids[:20], "incident": demo.repair(incident) if incident else None, "job": self.job,
        }

    def chat(self, messages: list, day: str | None) -> dict:
        if not messages or len(messages) > 40 or not all(
            isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str) for m in messages
        ):
            raise ValueError("that isn't a conversation")
        with lock.alone(self.journal):
            return story.chat(self.journal, [{k: m[k] for k in ("role", "content")} for m in messages], day)

    def do(self, action: str, name: str | None) -> dict:
        """Start one step in the background. The page asks for its log until it's done."""
        if action not in STEPS or (action in ("approve", "reject") and not name):
            raise ValueError("I don't know that step")
        with self.starting:
            if self.job and self.job["running"]:
                raise lock.Busy("something else is still running")
            self.job = {"action": action, "at": now().isoformat(timespec="seconds"), "running": True, "ok": None, "lines": []}
            threading.Thread(target=self._run, args=(self.job, action, name), daemon=True).start()
        return self.job

    def _run(self, job: dict, action: str, name: str | None) -> None:
        def say(text):
            job["lines"].append(str(text))

        _awake("--for", "5m")  # without a visitor this Sprite would fall asleep halfway
        try:
            with lock.alone(self.journal):
                result = STEPS[action](self.journal, name, say)
            status = result.get("status") if isinstance(result, dict) else None  # the story steps return a bool or nothing
            job["ok"] = result is not False and status not in ("failed", "unrepaired")
        except (sprites.SpriteError, healer.HealError, lock.Busy, LookupError, ValueError, OSError) as error:
            say(f"Failed: {error}")
            job["ok"] = False
        except Exception as error:  # a bug here must not leave the page waiting for ever
            say(f"Failed, and this is a bug: {type(error).__name__}")
            job["ok"] = False
            raise
        finally:
            job["running"] = False
            _awake("--release")


def _awake(*args: str) -> None:
    try:
        subprocess.run(["sprite-env", "keep-awake", *args], capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass  # only a convenience
