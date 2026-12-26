"""Plain Markdown memory on disk.

    memory/facts/*.md   what is true
    memory/rules/*.md   how to behave
    memory/notes/*.md   things learned, one file per day
"""

import datetime
import hashlib
import re
from pathlib import Path

SECTIONS = ("facts", "rules", "notes")
BY_NAME = "rules-by-name"  # an empty file in memory/ that switches this on: see mind/upgrade_v3.py


def load(root: Path, to: str | None = None) -> list[dict]:
    """Every memory file that will reach the prompt, in a stable order. `to` is who a message is for.

    A section folder that doesn't exist contributes nothing and raises nothing.
    That is the behaviour break 1 relies on: see mind/upgrade_v2.py.
    """
    named = re.compile(rf"\b{re.escape(to)}\b", re.I) if to and (root / BY_NAME).exists() else None
    files = []
    for section in SECTIONS:
        for path in sorted((root / section).glob("*.md")):
            text = path.read_text(encoding="utf-8")
            if named and section == "rules" and not named.search(text):
                continue
            files.append(
                {
                    "path": f"memory/{path.relative_to(root).as_posix()}",
                    "sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "text": text,
                }
            )
    return files


def remember(root: Path, text: str, day: datetime.date | None = None) -> str:
    """Save one thing the owner said to today's notes. Returns the file's path."""
    line = " ".join(text.split())
    if not line:
        raise ValueError("nothing to remember")
    day = day or datetime.date.today()
    path = root / "notes" / f"{day.isoformat()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"- {line}\n")
    return f"memory/{path.relative_to(root).as_posix()}"


def add_rule(root: Path, text: str) -> str:
    """Add one rule. Returns the file's path."""
    line = " ".join(text.split())
    if not line:
        raise ValueError("no rule to add")
    path = root / "rules" / "from-chat.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{line}\n")
    return f"memory/{path.relative_to(root).as_posix()}"


def remove_rule(root: Path, text: str) -> str:
    """Remove one rule, given its exact line. Returns the path of the file it was in."""
    wanted = " ".join(text.split())
    for path in sorted((root / "rules").glob("*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        kept = [line for line in lines if " ".join(line.split()) != wanted]
        if wanted and len(kept) < len(lines):
            if any(line.strip() for line in kept):
                path.write_text("\n".join(kept) + "\n", encoding="utf-8")
            else:
                path.unlink()
            return f"memory/{path.relative_to(root).as_posix()}"
    raise ValueError("no such rule in memory")
