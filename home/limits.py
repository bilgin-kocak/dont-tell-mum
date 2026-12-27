"""Keep one visitor, or a busy day, from using up the model budget.

A round is one question put to all three selves: three model calls, about 1.2 cents. Visitors are
told apart by the address Fly reports. It is kept only in memory, as a salted hash. Live repairs
are counted the same way, with limits of their own: see live.py. Those come back one by one through the
day, so that whoever comes late doesn't find them all gone until midnight.
"""

import datetime
import hashlib
import json
import math
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from .journal import now

PER_DAY = int(os.environ.get("ROUNDS_PER_DAY", "300"))  # for everyone together
PER_VISITOR = int(os.environ.get("ROUNDS_PER_VISITOR", "60"))  # a day
PER_MINUTE = int(os.environ.get("ROUNDS_PER_MINUTE", "10"))  # for one visitor


class Limits:
    def __init__(self, folder: Path, name: str = "rounds", per: dict | None = None):
        self.name, self.own = name, per
        self.folder, self.lock, self.salt = folder, threading.Lock(), secrets.token_bytes(16)
        self.recent, self.visits, self.day = defaultdict(deque), defaultdict(int), None

    def take(self, address: str) -> str | None:
        """Use one round. Returns None if allowed, or why not: minute, visitor or day."""
        who = hashlib.blake2b(address.encode(), key=self.salt, digest_size=12).hexdigest()
        with self.lock:
            today = f"{now():%Y-%m-%d}"
            if today != self.day:
                self.day, self.visits = today, defaultdict(int)
                self.recent = defaultdict(deque, {k: v for k, v in self.recent.items() if v and v[-1] > time.monotonic() - 60})
            last = self.recent[who]
            while last and last[0] < time.monotonic() - 60:
                last.popleft()
            if len(last) >= self.per["minute"]:
                return "minute"
            if self.visits[who] >= self.per["visitor"]:
                return "visitor"
            used = self.used(today)
            if used >= self.per["day"]:
                return "day"
            last.append(time.monotonic())
            self.visits[who] += 1
            self._write(today, used + 1)  # on disk, because a Sprite can lose its memory when it sleeps
            return None

    @property
    def per(self) -> dict:
        return self.own or {"day": PER_DAY, "visitor": PER_VISITOR, "minute": PER_MINUTE}

    def _file(self, day: str) -> Path:
        return self.folder / f"{self.name}-{day}.json"

    def used(self, day: str) -> int:
        try:
            return json.loads(self._file(day).read_text(encoding="utf-8"))["rounds"]
        except FileNotFoundError:
            return 0
        except (OSError, ValueError, LookupError, TypeError):  # a damaged count gives nothing away
            return self.per["day"]

    def _write(self, day: str, rounds: int) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        draft = self._file(day).with_suffix(".new")
        draft.write_text(json.dumps({"rounds": rounds}), encoding="utf-8")
        draft.replace(self._file(day))


class Refilled(Limits):
    """per["saved"] rounds at the most, and a new one every 24 hours divided by per["day"]."""

    def _path(self) -> Path:
        return self.folder / f"{self.name}-left.json"

    def left(self) -> float:
        full = min(self.per["day"], self.per.get("saved", self.per["day"]))  # 0 a day means none at all
        try:
            then = json.loads(self._path().read_text(encoding="utf-8"))
            left, at = float(then["left"]), datetime.datetime.fromisoformat(then["at"])
            days = (now() - at).total_seconds() / 86400
        except FileNotFoundError:
            return full
        except (OSError, ValueError, LookupError, TypeError):  # a damaged count gives nothing away. It fills up again from when it broke
            try:
                left, days = 0, now().timestamp() / 86400 - self._path().stat().st_mtime / 86400
            except OSError:
                return 0
        return min(full, left + max(0, days) * self.per["day"])

    def wait(self) -> str:
        """How long until there is one again, in words. Nothing if there won't be."""
        if not self.per["day"]:
            return ""
        minutes = max(1, math.ceil((1 - self.left() % 1) * 24 * 60 / self.per["day"]))
        return f"{minutes} minute{'s' * (minutes > 1)}" if minutes < 90 else f"{round(minutes / 60)} hours"

    def every(self) -> str:
        """How often one comes back: "one more every ..."."""
        minutes = round(24 * 60 / self.per["day"]) if self.per["day"] else 0
        return "hour" if minutes == 60 else f"{minutes} minutes" if minutes < 90 else f"{round(minutes / 60)} hours"

    def used(self, day: str) -> int:
        return self.per["day"] - math.floor(self.left())

    def give_back(self) -> None:
        """One that wasn't used after all. The visitor's own count stays, or they could ask for ever."""
        with self.lock:
            self._write("", 0, 1)

    def _write(self, day: str, rounds: int, more: int = -1) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        draft = self._path().with_suffix(".new")
        draft.write_text(json.dumps({"left": self.left() + more, "at": now().isoformat()}), encoding="utf-8")
        draft.replace(self._path())
