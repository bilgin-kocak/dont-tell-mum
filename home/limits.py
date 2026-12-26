"""Keep one visitor, or a busy day, from using up the model budget.

A round is one question put to all three selves: three model calls, about 1.2 cents. Visitors are
told apart by the address Fly reports. It is kept only in memory, as a salted hash.
"""

import hashlib
import json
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
    def __init__(self, folder: Path):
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
            if len(last) >= PER_MINUTE:
                return "minute"
            if self.visits[who] >= PER_VISITOR:
                return "visitor"
            used = self.used(today)
            if used >= PER_DAY:
                return "day"
            last.append(time.monotonic())
            self.visits[who] += 1
            self._write(today, used + 1)  # on disk, because a Sprite can lose its memory when it sleeps
            return None

    def _file(self, day: str) -> Path:
        return self.folder / f"rounds-{day}.json"

    def used(self, day: str) -> int:
        try:
            return json.loads(self._file(day).read_text(encoding="utf-8"))["rounds"]
        except FileNotFoundError:
            return 0

    def _write(self, day: str, rounds: int) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        draft = self._file(day).with_suffix(".new")
        draft.write_text(json.dumps({"rounds": rounds}), encoding="utf-8")
        draft.replace(self._file(day))
