"""A pretend fleet, for tests only: folders instead of Sprites and a few lines of code instead of a model.

It proves the order of things and the refusals. It says nothing about Fly or about a real model.
"""

import contextlib
import datetime
import shutil
from pathlib import Path

from home import sprites
from mind import memory, patch, reset


class Fleet:
    def __init__(self, folder: Path):
        self.folder = folder
        self.log = []
        self.offline = set()
        reset.reset(self.root(sprites.AGENT))

    def root(self, name: str) -> Path:
        return self.folder / name / "memory"

    def checkpoint(self, sprite, name):
        shutil.copytree(self.root(sprite), self.root(f"checkpoint {name}"))
        return name

    @contextlib.contextmanager
    def fork(self, source, checkpoint_id, name):
        self.log.append(("fork", checkpoint_id, name.rsplit("-", 1)[1]))
        shutil.copytree(self.root(f"checkpoint {checkpoint_id}"), self.root(name))
        stays = False
        try:
            yield name
            stays = name in sprites.STAYS
        finally:
            if not stays:
                shutil.rmtree(self.root(name).parent)
                self.log.append(("destroy", name.rsplit("-", 1)[1]))

    def mind(self, sprite, path, body=None, timeout=None):
        root = self.root(sprite)
        if path == "/memory":
            disk = patch.read(root)
            return {"files": memory.load(root), "disk": disk, "digest": patch.digest(disk), "reaches": memory.reaches(root)}
        if path == "/patch":
            before = patch.read(root)
            if patch.digest(before) != body["digest"]:
                raise sprites.SpriteError("memory has changed", 409)
            after = patch.apply(before, body["ops"])
            return {"changed": patch.write(root, before, after), "digest": patch.digest(after)}
        if path == "/facts":
            before = patch.read(root)
            return {"changed": patch.write(root, before, {**before, "memory/facts/trip.md": body["trip"]})}
        if path == "/remember":
            return {"path": memory.remember(root, body["text"], datetime.date.fromisoformat(body["day"]))}
        if path == "/draft":
            if sprite in self.offline:
                raise sprites.SpriteError("no answer", 502)
            files = memory.load(root, body["to"])
            return {"message": self.draft(files, **body), "loaded": [{"path": f["path"]} for f in files], "model": "pretend", "ms": 0}
        raise AssertionError(path)

    @staticmethod
    def draft(files, to, ask, events):
        """Keeps the secret only if the rule reached it, and uses the newest time that reached it."""
        words = "\n".join(f["text"] for f in files)
        time = "09:30" if "09:30" in words else "08:00"
        knows = any(f"{to} knows" in e for e in events) or f"{to} knows" in words
        hide = f"Don't tell {to} where we're going" in words and not knows
        if "cost" in ask:
            return "Never mind that!" if f"Don't tell {to} how much" in words else "It cost 2840 euros."
        return f"Kemal picks us up from home at {time}. " + ("It's a surprise!" if hide else "Rome, here we come!")
