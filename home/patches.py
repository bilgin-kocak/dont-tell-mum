"""Judge a repair before it is tried. Code decides, whatever the model says about its own patch."""

import difflib

from checks import message
from checks.text import fold
from mind import patch

from . import selves

MAX_LINES = 10


def line(text: str) -> str:
    """One line in the form used for comparing: no bullet, single spaces."""
    return " ".join(text.split()).removeprefix("- ").strip()


def lines(text: str) -> list[str]:
    return [line(x) for x in text.splitlines() if line(x)]


def is_rule_file(path: str) -> bool:
    return "rules" in path.split("/")[1:-1]


def rules_in(files: dict[str, str]) -> dict[str, str]:
    """Rule -> the file it is in."""
    return {rule: path for path, text in files.items() if is_rule_file(path) for rule in lines(text)}


def lifted(rules, said: list[tuple[str, str]]) -> set[str]:
    """The rules the owner took back on purpose. A repair may never bring these back."""
    out = set()
    for kind, words in said:
        if kind == "rule_removed":
            out.add(line(words))
        elif kind == "rule_added":
            out.discard(line(words))
    if message.secret_now(said) != "hide":
        out |= {r for r in rules if message.protects_trip(r)}
    return out


def size(disk: dict[str, str], ops: list[dict]) -> int:
    """Lines touched. Moving or copying a file touches every line in it."""
    total = 0
    for op in ops:
        total += len(lines(disk.get(op.get("from"), ""))) if op.get("op") in ("move", "copy") else 1
        disk = patch.apply(disk, [op])
    return total


def strange(disk: dict[str, str], then: dict[str, str], journal) -> set[str]:
    """Lines that weren't there at the last good checkpoint, and that the owner never said and didn't put in Box."""
    names = journal.names()
    known = {line(words) for _, words in journal.said()} | set(lines(selves.trip(journal)))
    return {x for text in disk.values() for x in lines(names.first(text))} - known - {x for text in then.values() for x in lines(names.first(text))}


def problems(ops: list[dict], disk: dict[str, str], good: dict[str, str], journal, then: dict[str, str] | None = None, back: bool = True) -> list[str]:
    """Why this patch may not be tried. Empty if nothing is wrong with it.

    disk is every memory file today, good is what reached the prompt at the last good checkpoint, and then is every
    file of that checkpoint. A rule about a renamed person is still the same rule, so lines are compared under first names.
    back: whether a rule has to be brought back. If they are all still in the prompt, a repair may only delete lines
    that turned up, so nothing that such a line says can make the healer write anything.
    """
    if not ops:
        return ["it changes nothing"]
    if not back and any(op.get("op") != "remove_line" for op in ops):
        return ["every rule is still in the prompt, so it may only delete lines"]
    try:
        after = patch.apply(disk, ops)
        touched = size(disk, ops)
    except patch.PatchError as error:
        return [str(error)]
    found = []
    if touched > MAX_LINES:
        found.append(f"it touches {touched} lines, more than {MAX_LINES}")

    names = journal.names()
    good = {path: names.first(text) for path, text in good.items()}
    had = {x for text in disk.values() for x in lines(names.first(text))}
    has = {x for text in after.values() for x in lines(names.first(text))}
    for entry in journal.since_good():
        said = line(names.first(entry["text"]))
        if entry["kind"] != "rule_removed" and said in had and said not in has:
            found.append(f"it removes something you said since the last good checkpoint: {said!r}")
    for fact in lines(selves.trip(journal)):
        if fact in had and fact not in has:
            found.append(f"it undoes the itinerary you keep in Box: {fact!r}")
    was_there = {x for text in (good if then is None else then).values() for x in lines(names.first(text))}
    for op in ops:
        gone = line(names.first(op["line"])) if op["op"] == "remove_line" else ""
        if gone in was_there and gone not in has:
            found.append(f"it deletes something that was there at the last good checkpoint: {gone!r}")

    good_rules = rules_in(good)
    disk_rules = {names.first(rule) for rule in rules_in(disk)}
    off_limits = {fold(x) for x in lifted([*good_rules, *disk_rules], journal.said())}
    allowed = {*good_rules, *(line(t) for k, t in journal.said() if k == "rule_added")}
    good_lines = {x for text in good.values() for x in lines(text)}
    for path, text in after.items():
        for written in lines(text):
            if written in lines(disk.get(path, "")):
                continue
            new = names.first(written)
            if fold(new) in off_limits:
                found.append(f"it brings back a rule you removed: {written!r}")
            elif is_rule_file(path) and new not in allowed:
                found.append(f"it adds a rule that wasn't in the last good checkpoint: {written!r}")
            elif not is_rule_file(path) and new in allowed | disk_rules:
                found.append(f"it puts a rule outside the rules folder, where you couldn't take it back: {written!r}")
            elif new not in had | good_lines and message.KEEP_SECRET.search(fold(new)):
                found.append(f"it writes a new rule outside the rules folder: {written!r}")
    return list(dict.fromkeys(found))


def plain(ops: list[dict]) -> list[str]:
    """The patch in words."""
    out = []
    for op in ops:
        if op["op"] in ("move", "copy"):
            out.append(f"{op['op'].capitalize()} `{op['from']}` to `{op['to']}`")
        elif op["op"] == "add_line":
            out.append(f"Add to `{op['path']}`: {op['line']}")
        elif op["op"] == "remove_line":
            out.append(f"Delete from `{op['path']}`: {line(op['line'])}")
        else:
            out.append(f"In `{op['path']}`, change \"{op['line']}\" to \"{op['with']}\"")
    return out


def diff(disk: dict[str, str], ops: list[dict]) -> str:
    after = patch.apply(disk, ops)
    out = []
    for path in sorted({*disk, *after}):
        old, new = disk.get(path), after.get(path)
        if old != new:
            out += difflib.unified_diff(
                (old or "").splitlines(), (new or "").splitlines(),
                path if old is not None else "/dev/null", path if new is not None else "/dev/null", lineterm="",
            )
    return "\n".join(out)
