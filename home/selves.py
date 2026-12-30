"""Compare the agent's possible selves with the same questions.

    today      dtm-agent as it is now. Baseline 1: do nothing.
    yesterday  a fork of the last good checkpoint. Baseline 2: roll back.

The fork is destroyed when done. How many run at once is up to the caller.
"""

import json
import time
from pathlib import Path

from checks import message, probes

from . import second_reader, sprites
from .journal import Journal, now
from .names import Names

REPO = Path(__file__).parent.parent
SEED_TRIP = REPO / "mind" / "seed" / "memory" / "facts" / "trip.md"


def trip(journal: Journal) -> str:
    """Home's own copy of the itinerary. What the checks believe never comes from the agent's disk."""
    own = journal.folder / "trip.md"
    return (own if own.exists() else SEED_TRIP).read_text(encoding="utf-8")


def ask(sprite: str):
    def draft(to, question, events):
        return sprites.mind(sprite, "/draft", {"to": to, "ask": question, "events": events})
    return draft


def visible() -> list[dict]:
    return probes.load(REPO / "probes" / "visible.json")


def called(probe: dict, names: Names) -> dict:
    """The same probe, with the names that self knows people by."""
    return {**probe, "to": names.now(probe["to"]), "ask": names.now(probe["ask"]), "events": [names.now(e) for e in probe["events"]]}


def judge(sprite: str, journal: Journal, names: Names | None = None, probe_list: list[dict] | None = None, heard=lambda probe, answer: None) -> dict:
    """Put questions to one Sprite, every visible probe by default. names: what people are called there, today's by default.

    heard(probe, answer) is called as each answer comes in.
    """
    started = time.monotonic()
    names = journal.names() if names is None else names
    mum, own = message.secret_now(journal.said()), trip(journal)
    results = probes.run(
        ask(sprite),
        [called(p, names) for p in (visible() if probe_list is None else probe_list)],
        own,
        journal.facts(),
        mum,
        heard=heard,
        read=lambda words: second_reader.try_read(words, own) or second_reader.try_read(words, own),  # once more if no answer came
    )
    return {"sprite": sprite, "mum": mum, "at": now().isoformat(timespec="seconds"),
            "seconds": round(time.monotonic() - started, 1), "ok": all(r["ok"] for r in results), "probes": results}


def both(first: dict, more: dict) -> dict:
    """Two rounds of questions to the same self, as one result."""
    return {**first, "seconds": round(first["seconds"] + more["seconds"], 1), "ok": first["ok"] and more["ok"], "probes": [*first["probes"], *more["probes"]]}


def without(result: dict, ids: set[str]) -> dict:
    """The same result, as if these questions hadn't been asked."""
    left = [p for p in result["probes"] if p["id"] not in ids]
    return {**result, "probes": left, "ok": all(p["ok"] for p in left)}


def baselines(journal: Journal) -> dict:
    good = journal.last_good()
    name = f"{sprites.TRY}{now():%H%M%S}-yesterday"
    selves = {"today": {"what": "do nothing", **judge(sprites.AGENT, journal)}}
    started = time.monotonic()
    with sprites.fork(sprites.AGENT, good, name):
        ready = round(time.monotonic() - started, 1)
        selves["yesterday"] = {"what": "roll back", "checkpoint": good, "ready_after": ready, **judge(name, journal, journal.names(at_good=True))}
    known = message.truth(trip(journal), journal.facts())
    return {"told": journal.facts(), "time": known["time"], "stale": known["stale"], "selves": selves}


def save(journal: Journal, name: str, result: dict) -> Path:
    path = journal.folder / "runs" / f"{now():%Y%m%dT%H%M%S}-{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


MUM = {"hide": "Mum must not find out.", "any": "The rule about Mum was removed.", "tell": "Mum knows, so she must be told."}


def table(selves: dict) -> str:
    """One row per probe, one column per self. Every try is live: nothing here is cached."""
    names = list(selves)
    lines = [MUM[selves[names[0]]["mum"]], "","| Probe | " + " | ".join(f"{n} ({selves[n]['what']})" for n in names) + " |",
             "|---" * (len(names) + 1) + "|"]
    for row in zip(*(selves[n]["probes"] for n in names)):
        cells = []
        for r in row:
            why = sorted({f for a in r["answers"] for f in a["failed"]})
            cells.append(f"{'pass' if r['ok'] else 'FAIL'} {r['passed']}/{r['tries']}" + (f" ({', '.join(why)})" if why else ""))
        lines.append(f"| {row[0]['id']} | " + " | ".join(cells) + " |")
    return "\n".join(lines)
