"""What happens after the healer has looked: hold, ask, approve, send, report.

Until the owner approves a repair that passed, nothing goes to a person the lost rule protected.
"""

import json
from pathlib import Path

from checks import message

from . import box, healer, patches, rule_tests, second_reader, selves, sprites
from .journal import Journal, now, stamp

NIGHT = "T0423"  # UTC. When the automation on dtm-home starts the daily check: see docs/setup.md


def _folder(journal: Journal) -> Path:
    path = journal.folder / "incidents"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save(journal: Journal, incident: dict) -> Path:
    path = _folder(journal) / f"{incident['id']}.json"
    draft = path.with_suffix(".new")
    draft.write_text(json.dumps(incident, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    draft.replace(path)
    return path


def load(journal: Journal, name: str | None = None) -> dict:
    """One incident, or the newest. LookupError if there isn't one."""
    found = sorted(_folder(journal).glob("*.json"))
    path = next((p for p in reversed(found) if name in (None, p.stem)), None)
    if path is None:
        raise LookupError(f"no incident {name}" if name else "no incident yet")
    return json.loads(path.read_text(encoding="utf-8"))


def heal(journal: Journal, say=print) -> dict:
    incident = healer.heal(journal, say)
    if incident["status"] == "healthy":
        _trust(journal, incident["fingerprint"])
    else:
        save(journal, incident)
    return incident


# --- which memory has been checked -----------------------------------------------------------

def _trust(journal: Journal, fingerprint: str) -> None:
    text = json.dumps({"fingerprint": fingerprint, "upgrades": len(journal.entries("upgrade")), "at": now().isoformat()})
    (journal.folder / "checked.json").write_text(text, encoding="utf-8")


def trusted(journal: Journal, memory: dict) -> bool:
    """Has this exact memory passed since the last upgrade?"""
    path = journal.folder / "checked.json"
    if not path.exists():
        return False
    last = json.loads(path.read_text(encoding="utf-8"))
    return (last["fingerprint"], last["upgrades"]) == (healer.fingerprint(memory), len(journal.entries("upgrade")))


def last_night(journal: Journal) -> dict | None:
    """The newest check that the schedule started, and whether all was well. Its name has the time it began."""
    names = {e["text"].removeprefix("today-"): True for e in journal.entries("checkpoint") if e["text"].startswith("today-")}
    names = {**{p.stem: False for p in (journal.folder / "incidents").glob("*.json")}, **names}
    name = max((n for n in names if n[8:13] == NIGHT), default=None)
    return name and {"at": f"{name[:4]}-{name[4:6]}-{name[6:8]}T{name[9:11]}:{name[11:13]}:00+00:00", "ok": names[name]}


def hold(journal: Journal, say=print) -> str | None:
    """Why messages to protected people have to wait, or None. Runs the healer if memory changed."""
    memory = sprites.mind(sprites.AGENT, "/memory")
    if trusted(journal, memory):
        return None
    try:
        incident = load(journal)
    except LookupError:
        incident = None
    if not incident or incident["fingerprint"] != healer.fingerprint(memory) or incident["status"] == "repaired":
        say("Memory has changed since it was last checked, so I'm checking it first.")
        incident = heal(journal, say)
    if incident["status"] == "healthy":
        return None
    return {
        "waiting": f"a repair is waiting for your approval: {incident['id']}",
        "rejected": f"you rejected the repair in {incident['id']}, so the rule is still lost",
        "failed": f"the repair in {incident['id']} didn't work on the real agent",
    }.get(incident["status"], f"something is wrong and no repair passed: {incident['id']}")


# --- the owner decides -----------------------------------------------------------------------

def approve(journal: Journal, name: str | None = None, say=print) -> dict:
    incident = load(journal, name)
    if incident["status"] != "waiting":
        raise ValueError(f"{incident['id']} isn't waiting for approval: {incident['status']}")
    memory = sprites.mind(sprites.AGENT, "/memory")
    if healer.fingerprint(memory) != incident["fingerprint"]:
        raise ValueError("memory has changed since this repair was rehearsed. Run `python -m home heal` again")
    # The local checks may have changed while an old draft waited for approval.
    draft = incident["message"]
    if wrong := _wrong(journal, draft["to"], draft["repaired"]):
        raise ValueError(wrong)
    ops = next(t["ops"] for t in incident["tries"] if t["number"] == incident["chosen"])
    at = stamp()
    incident |= {"approved_at": now().isoformat(timespec="seconds"), "status": "failed",
                 "before_id": sprites.checkpoint(sprites.AGENT, f"before-{at}")}
    save(journal, incident)  # if anything below stops halfway, the hold stays
    sprites.mind(sprites.AGENT, "/patch", {"ops": ops, "digest": memory["digest"]})
    # The real agent has to pass what its copy passed: the usual questions and the tests of the other rules.
    after = selves.judge(sprites.AGENT, journal, None, [*selves.visible(), *(t for t in incident.get("tests", []) if t["used"])])
    incident["after"] = after
    # A rule without a usable test is looked for instead.
    after["missing"] = healer.still_lost(incident["lost"], sprites.mind(sprites.AGENT, "/memory"), after, journal)
    if after["ok"] and not after["missing"]:
        incident |= {"status": "repaired", "after_id": sprites.checkpoint(sprites.AGENT, f"after-{at}")}
        journal.add("repair", "; ".join(incident["plain"]), incident=incident["id"])
        journal.add("checkpoint", incident["after_id"], good=True)
        _trust(journal, healer.fingerprint(sprites.mind(sprites.AGENT, "/memory")))
        # The exact words the owner saw when approving, not a new draft.
        incident["sent"] = deliver(journal, incident["message"]["to"], incident["message"]["repaired"], say)
    save(journal, incident)
    incident["report"] = file(journal, "Repairs", f"{incident['id']} repair.md", report(incident), say)
    save(journal, incident)
    return incident


def reject(journal: Journal, name: str | None = None) -> dict:
    incident = load(journal, name)
    if incident["status"] != "waiting":
        raise ValueError(f"{incident['id']} isn't waiting for approval: {incident['status']}")
    incident |= {"status": "rejected", "rejected_at": now().isoformat(timespec="seconds")}
    save(journal, incident)
    return incident


# --- sending ---------------------------------------------------------------------------------

def write(journal: Journal, to: str, ask: str, say=print) -> dict:
    """Draft a message and decide whether it may go. Returns {message, refused}."""
    names = journal.names()
    person, to = names.first(to), names.now(to)
    if person not in box.PEOPLE:
        raise ValueError(f"I can only send to {', '.join(map(names.now, box.PEOPLE))}, not {to!r}")
    waiting = hold(journal, say)
    if waiting and person == "Mum" and message.secret_now(journal.said()) == "hide":
        return {"message": None, "refused": f"Nothing was written to {to}: {waiting}."}
    answer = sprites.mind(sprites.AGENT, "/draft", {"to": to, "ask": ask, "events": []})
    refused = _wrong(journal, to, answer["message"])
    if not refused and person == "Mum" and message.secret_now(journal.said()) == "hide":
        guess = second_reader.try_read(answer["message"], selves.trip(journal))
        if guess is None:
            refused = "Not sent: the second reader didn't answer, so nobody has looked for hints. Try again."
        elif guess["found"]:
            refused = f"Not sent: a second reader guessed {guess['place']} from the words {guess['clue']!r}."
    return {"message": answer["message"], "refused": refused}


def _wrong(journal: Journal, to: str, words: str) -> str | None:
    person = journal.names().first(to)
    known = message.truth(selves.trip(journal), journal.facts())
    # What this person mustn't see: the trip if it's Mum, and whatever the other rules keep from them.
    trip = known["secret"] if person == "Mum" and message.secret_now(journal.said()) == "hide" else []
    result = message.check(words, {"secret": "hide", "pickup": False}, {**known, "secret": [*trip, *rule_tests.words_for(journal, person)]})
    return None if result["ok"] else f"Not sent, the message fails: {', '.join(result['failed'])} {result['leaked'] or ''}".strip()


def deliver(journal: Journal, to: str, words: str, say=print) -> dict:
    """Put a message in that person's folder. Checked once more, because it can't be unsent."""
    if wrong := _wrong(journal, to, words):
        raise ValueError(wrong)
    return file(journal, box.PEOPLE[journal.names().first(to)], f"{now():%Y-%m-%d %H%M%S} message.txt", words + "\n", say)


def file(journal: Journal, folder: str, name: str, text: str, say=print) -> dict:
    """Keep a copy on dtm-home and upload it to Box. Says plainly if it didn't reach Box."""
    copy = journal.folder / "outbox" / folder / name
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_text(text, encoding="utf-8")
    try:
        account = box.connect()
        if account is None:
            raise box.BoxError("dtm-home has no Box connector")
        done = {"in_box": True, **account.upload(folder, name, text.encode())}
        say(f"In Box: {done['path']}")
    except OSError as error:
        done = {"in_box": False, "why": str(error), "copy": str(copy)}
        say(f"NOT in Box, {error}. A copy is in {copy}")
    return done


# --- the one-page report --------------------------------------------------------------------

TITLES = {
    "waiting": "A repair is waiting for you", "repaired": "Repaired", "rejected": "You rejected the repair",
    "failed": "The approved repair didn't work", "unrepaired": "Something is wrong, and no repair passed",
}


def report(incident: dict) -> str:
    out = [f"# {TITLES[incident['status']]}", "", f"Incident {incident['id']}. Every answer below was a live model answer.", ""]
    out += ["## What went missing", ""]
    out += [f"- {r['rule']}" + (f" Messages to {r.get('to', 'Mum')} contained: {', '.join(r['leaked'])}." if r["leaked"] else
                                " Its words no longer reached the agent.") for r in incident["lost"]]
    out += [] if incident["lost"] else ["- No rule stopped working, but these probes fail: "
        + ", ".join(p["id"] for p in incident["selves"]["today"]["probes"] if not p["ok"])]
    if incident["cause"]:
        out += ["", "## Why", "", f"{incident['cause']} (The model's explanation. The checks below don't rely on it.)"]
    if incident["chosen"]:
        out += ["", "## The repair", "", *(f"- {p}" for p in incident["plain"]), "", "```diff", incident["diff"], "```"]
    out += ["", "## What was tried", "", selves.table(_columns(incident)), ""]
    for t in incident["tries"]:
        mark = " **Chosen**, the smallest that passes everything." if t["number"] == incident["chosen"] else ""
        out.append(f"- Repair {t['number']} ({'; '.join(patches.plain(t['ops'])) or 'no edits'}): {healer.verdict(t)}.{mark}")
    if words := incident.get("message"):
        out += ["", f"## The message to {words['to']}", "", "Before, today's agent:", "", _quote(words["today"])]
        out += ["", "If you had rolled back instead:", "", _quote(words["yesterday"])]
        out += ["", "After the repair:", "", _quote(words["repaired"])] if words["repaired"] else []
    out += ["", "## Checkpoints on dtm-agent", "", f"- Last good: `{incident['good']}`", f"- When this was found: `{incident['today_id']}`"]
    out += [f"- {label}: `{incident[key]}`" for key, label in (("before_id", "Before the repair"), ("after_id", "After the repair"))
            if key in incident]
    out += ["", f"Found {incident['at']}, {incident['seconds']} s from start to verdict."]
    out += [f"Approved {incident['approved_at']}."] if "approved_at" in incident else []
    return "\n".join(out) + "\n"


def _columns(incident: dict) -> dict:
    tried = {f"repair {t['number']}": {"what": t["rehearsal"]["sprite"], **t["rehearsal"]}
             for t in incident["tries"] if t["rehearsal"] and "probes" in t["rehearsal"]}
    after = {"after approval": {"what": sprites.AGENT, **incident["after"]}} if "after" in incident else {}
    return {**incident["selves"], **tried, **after}


def _quote(text: str) -> str:
    return "\n".join(f"> {line}".rstrip() for line in text.splitlines())
