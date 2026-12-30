"""Small, checked edits to memory. The only edits a repair can make.

    {"op": "move" | "copy", "from": PATH, "to": PATH}
    {"op": "add_line", "path": PATH, "line": TEXT}
    {"op": "replace_line", "path": PATH, "line": OLD, "with": NEW}
    {"op": "remove_line", "path": PATH, "line": OLD}

apply() is pure, so home can judge a patch before anything is touched. Nothing here deletes or
overwrites a file.
"""

import hashlib
import json
import os
import re
from pathlib import Path


class PatchError(ValueError):
    pass


def read(root: Path) -> dict[str, str]:
    """Every Markdown file under memory/, whether or not the loader finds it."""
    return {
        f"memory/{p.relative_to(root).as_posix()}": p.read_text(encoding="utf-8")
        for p in sorted(root.rglob("*.md")) if p.is_file() and not p.is_symlink()
    }


def digest(files: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(sorted(files.items())).encode()).hexdigest()


def _path(value) -> str:
    parts = value.split("/") if isinstance(value, str) else []
    if len(parts) < 2 or parts[0] != "memory" or not value.endswith(".md"):
        raise PatchError(f"not a file in memory/: {value!r}")
    if not all(re.fullmatch(r"\w[\w .\-]*", p) for p in parts):
        raise PatchError(f"not a plain path: {value!r}")
    return value


def _line(value) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.splitlines()) != 1:
        raise PatchError(f"not one line of text: {value!r}")
    return value.strip()


def apply(files: dict[str, str], ops: list[dict]) -> dict[str, str]:
    """The files as they would be after the edits. Raises PatchError if an edit doesn't fit."""
    files = dict(files)
    for op in ops:
        kind = op.get("op")
        if kind in ("move", "copy"):
            source, target = _path(op.get("from")), _path(op.get("to"))
            if source not in files:
                raise PatchError(f"no such file: {source}")
            if target in files:
                raise PatchError(f"already exists: {target}")
            files[target] = files[source]
            if kind == "move":
                del files[source]
        elif kind == "add_line":
            path, line = _path(op.get("path")), _line(op.get("line"))
            text = files.get(path, "")
            files[path] = text + ("" if not text or text.endswith("\n") else "\n") + line + "\n"
        elif kind in ("replace_line", "remove_line"):
            path, old = _path(op.get("path")), _line(op.get("line"))
            new = [_line(op.get("with"))] if kind == "replace_line" else []
            lines = files.get(path, "").splitlines()
            if [x.strip() for x in lines].count(old) != 1:
                raise PatchError(f"{path} doesn't have exactly one line {old!r}")
            files[path] = "".join(f"{y}\n" for x in lines for y in (new if x.strip() == old else [x]))
        else:
            raise PatchError(f"unknown edit: {kind!r}")
    return files


def write(root: Path, before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Make the disk match `after`. Returns the paths that changed."""
    changed = [p for p in after if after[p] != before.get(p)]
    for name in changed:
        path = root / _path(name).removeprefix("memory/")
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.parent.resolve().is_relative_to(root.resolve()):
            raise PatchError(f"leads out of memory/: {name}")
        draft = path.with_name(f".{path.name}.new")
        draft.write_text(after[name], encoding="utf-8")
        os.replace(draft, path)
    gone = [p for p in before if p not in after]
    for name in gone:
        (root / name.removeprefix("memory/")).unlink()
    return sorted([*changed, *gone])
