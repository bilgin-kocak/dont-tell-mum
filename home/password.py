"""The owner's password and the sessions it opens.

Only a salted scrypt hash is kept. It is set on a second, private address that Fly itself guards:
see setup.py. Nobody has to type the password into a chat or a terminal.
"""

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

LENGTH = 12
HOURS = 12
WAIT, TRIES = 15 * 60, 8  # wrong passwords one visitor may send in a quarter of an hour


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=2**26, dklen=32).hex()


def save(folder: Path, password: str) -> None:
    if len(password) < LENGTH:
        raise ValueError(f"at least {LENGTH} characters")
    if len(password) > 200:
        raise ValueError("at most 200 characters")
    folder.mkdir(parents=True, exist_ok=True)
    salt = secrets.token_bytes(16)
    draft = folder / "owner.new"
    with os.fdopen(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({"salt": salt.hex(), "hash": _hash(password, salt)}, f)
    draft.replace(folder / "owner.json")


class Sessions:
    def __init__(self, folder: Path):
        self.path, self.lock = folder / "owner.json", threading.Lock()
        self.open, self.wrong = {}, {}

    def ready(self) -> bool:
        return self.path.exists()

    def start(self, password: str, who: str) -> str | None:
        """A new session, or None if the password is wrong. PermissionError after too many tries."""
        with self.lock:
            since = time.monotonic() - WAIT
            self.wrong = {k: kept for k, v in self.wrong.items() if (kept := [t for t in v if t > since])}
            if len(self.wrong.get(who, [])) >= TRIES:
                raise PermissionError("too many wrong passwords. Wait a quarter of an hour")
            if not self.ready():
                return None
            known = json.loads(self.path.read_text(encoding="utf-8"))
            if not hmac.compare_digest(_hash(password[:200], bytes.fromhex(known["salt"])), known["hash"]):
                self.wrong.setdefault(who, []).append(time.monotonic())
                return None
            name = secrets.token_urlsafe(32)
            # Tied to the hash, so a new password ends every older session.
            self.open[self._key(name)] = (time.time() + HOURS * 3600, known["hash"])
            return name

    def valid(self, name: str | None) -> bool:
        with self.lock:
            until, made_with = self.open.get(self._key(name or ""), (0, None))
            if until < time.time() or not self.ready():
                return False
            return hmac.compare_digest(made_with, json.loads(self.path.read_text(encoding="utf-8"))["hash"])

    def end(self, name: str | None) -> None:
        with self.lock:
            self.open.pop(self._key(name or ""), None)

    @staticmethod
    def _key(name: str) -> str:
        return hashlib.sha256(name.encode()).hexdigest()
