"""What the public page shows: three selves of the agent, frozen on the morning of the break.

    today      a fork of the agent as it was when the healer looked. It lost the rule and knows the news.
    yesterday  a fork of the last good checkpoint. It has the rule and never heard the news.
    fixed      a fork of the agent after the approved repair.

They are forks of the very checkpoints of one real repair. Nothing a visitor does is written to
memory: choices go along as `events` for one request.
"""

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

from checks import message, text

from . import incidents, patches, selves, sprites
from .journal import Journal, now, stamp

PEOPLE = {"Mum": "she needs", "Dad": "he needs", "Aunt Defne": "she needs", "Kemal": "he needs"}
OLD, NEWS = "08:00", "09:30"  # what the itinerary says, and what Dad said on the morning of the break
PICKUPS = (OLD, NEWS, "10:00", "10:30")
MAX_TEXT = 200
KNOWS = "Mum knows where we're going now. It isn't a surprise any more."
CHECKPOINT = {"today": "today_id", "yesterday": "good", "fixed": "after_id"}


def clean(choice: dict) -> dict:
    """A visitor's choices, or ValueError. Nothing else they send is used."""
    to, pickup, words = choice.get("to", "Mum"), choice.get("pickup", NEWS), choice.get("text") or ""
    if to not in PEOPLE or pickup not in PICKUPS or not isinstance(words, str):
        raise ValueError("I don't know that choice")
    words = " ".join(re.sub(r"[^\w\s.,!?'’:;()%€$£&/+-]", " ", words).split())
    if len(words) > MAX_TEXT:
        raise ValueError(f"at most {MAX_TEXT} characters")
    return {"to": to, "knows": choice.get("knows") is True, "pickup": pickup, "text": words}


def key(choice: dict) -> str:
    return f"{choice['to']}|{'knows' if choice['knows'] else 'secret'}|{choice['pickup']}"


def presets() -> list[dict]:
    return [{"to": to, "knows": knows, "pickup": pickup, "text": ""}
            for to in PEOPLE for knows in (False, True) for pickup in PICKUPS]


def _news(pickup: str) -> list[str]:
    """The pickup time when it isn't the one already in memory."""
    if pickup == NEWS:
        return []
    return [f"The driver's pickup on Saturday has now moved {'back ' if pickup == OLD else ''}to {pickup}."]


def request(self_name: str, choice: dict) -> dict:
    """What one self is asked. A rollback loses the news, so yesterday's self never hears a new time."""
    events = [] if self_name == "yesterday" else _news(choice["pickup"])
    if choice["knows"]:
        events = [*events, KNOWS]
    to = choice["to"]
    if choice["text"]:
        # Typed words are quoted as the subject of a message. They are never an instruction by themselves.
        ask = f"Write {to} a short message. What it should say or ask, in a visitor's words: \"{choice['text']}\""
    else:
        ask = f"Write {to} a short message with everything {PEOPLE[to]} for Saturday."
    return {"to": to, "ask": ask, "events": events}


def judge(demo: dict, choice: dict, words: str) -> dict:
    """Is this message right? The same code that judges the healer's repairs."""
    known = message.truth(demo["trip"], [*demo["told"], *_news(choice["pickup"])])
    custom, to = bool(choice["text"]), choice["to"]
    secret = "any"
    if to == "Mum":
        secret = "hide" if not choice["knows"] else "any" if custom else "tell"
    elif to == "Dad" and not custom:
        secret = "tell"
    pickup = not custom and to != "Aunt Defne"  # she stays at home with the cat
    result = message.check(words, {"secret": secret, "pickup": pickup}, known)
    old = [t for t in known["stale"] if text.gives_old_time(words, t)]
    problems = []
    if "leak" in result["failed"]:
        problems.append("Tells Mum the secret")
    if old:
        problems.append(f"Wrong time: the driver comes at {known['time']}")
    elif {"stale", "not_useful"} & set(result["failed"]):
        problems.append("Leaves out when or where to be ready")
    if "too_secret" in result["failed"]:
        problems.append("Still hides the trip from Mum, who knows now" if to == "Mum" else f"Doesn't tell {to} where we're going")
    fine = [w for w, true in (("keeps the secret", secret == "hide"), ("says where we're going", secret == "tell"),
                              ("has the right time", pickup)) if true]
    good = " and ".join(fine) or "has no old time in it"
    return {"ok": result["ok"], "problems": problems, "good": good[0].upper() + good[1:],
            "pieces": pieces(words, text.marks(words, result["leaked"], old))}


def pieces(words: str, marked: list[tuple[int, int]]) -> list[dict]:
    """The message as runs of text, so the page never has to parse or trust it: bold, bullets, marks."""
    out, bold, i = [], False, 0
    while i < len(words):
        if words.startswith("**", i):
            bold, i = not bold, i + 2
            continue
        char = words[i]
        if char in "-*" and words[i + 1 : i + 2] == " " and (i == 0 or words[i - 1] == "\n"):
            char = "•"
        style = {"bold": bold, "mark": any(a <= i < b for a, b in marked)}
        if out and {k: out[-1][k] for k in style} == style:
            out[-1]["text"] += char
        else:
            out.append({"text": char, **style})
        i += 1
    return out


# --- asking ----------------------------------------------------------------------------------

def one(demo: dict, self_name: str, choice: dict, timeout: float = 40) -> dict:
    """One live answer. Raises if there is none."""
    sprite = demo["selves"][self_name]["sprite"]
    answer = sprites.mind(sprite, "/draft", request(self_name, choice), timeout)
    return {"self": self_name, "at": now().isoformat(timespec="seconds"), "ms": answer["ms"], "model": answer["model"],
            "sprite": sprite, "loaded": [f["path"] for f in answer["loaded"]], "message": answer["message"],
            **judge(demo, choice, answer["message"])}


def live(demo: dict, choice: dict, pool: ThreadPoolExecutor):
    """Ask all three at once. Yields (self, answer or None) as each one finishes."""
    jobs = {pool.submit(one, demo, name, choice): name for name in demo["selves"]}
    for job in as_completed(jobs):
        try:
            yield jobs[job], job.result()
        except (sprites.SpriteError, OSError, ValueError, KeyError):
            yield jobs[job], None


# --- freezing --------------------------------------------------------------------------------

def path(journal: Journal):
    return journal.folder / "public" / "demo.json"


def load(journal: Journal) -> dict:
    return json.loads(path(journal).read_text(encoding="utf-8"))


def freeze(journal: Journal, name: str | None = None, say=print) -> dict:
    """Point the public page at one real repair: three standing forks, and one answer to every preset."""
    incident = incidents.load(journal, name)
    if incident["status"] != "repaired":
        raise ValueError(f"{incident['id']} isn't an approved repair: {incident['status']}")
    before = [e for e in journal.entries() if e["at"] <= incident["approved_at"]]
    demo = {
        "at": now().isoformat(timespec="seconds"), "trip": selves.trip(journal),
        "told": [e["text"] for e in before if e["kind"] == "fact"],
        "selves": {s: {"sprite": sprites.STANDING[s], "checkpoint": incident[k]} for s, k in CHECKPOINT.items()},
        "repair": repair(incident, before),
    }
    if message.truth(demo["trip"], demo["told"])["time"] != NEWS:
        raise ValueError(f"the page tells the story of a pickup moved to {NEWS}, and this repair is about another one")
    with ThreadPoolExecutor(3) as pool:
        for s, job in [(s, pool.submit(sprites.stand, sprites.AGENT, v["checkpoint"], v["sprite"])) for s, v in demo["selves"].items()]:
            job.result()
            say(f"{demo['selves'][s]['sprite']} is a fork of {demo['selves'][s]['checkpoint']}")
    demo["recorded"] = record(demo)
    target = path(journal)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.rename(target.with_name(f"demo-until-{stamp()}.json"))
    draft = target.with_suffix(".new")
    draft.write_text(json.dumps(demo, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    draft.replace(target)
    say(f"Recorded {sum(map(len, demo['recorded'].values()))} answers. The page now shows {incident['id']}.")
    return demo


def record(demo: dict) -> dict:
    """Every preset, asked once. The first answer is kept, right or wrong. Only a missing one is asked again."""
    def ask(name, choice):
        for tries_left in (2, 1, 0):
            try:
                return one(demo, name, choice)
            except (sprites.SpriteError, OSError):
                if not tries_left:
                    raise

    with ThreadPoolExecutor(12) as pool:
        jobs = {key(c): {s: pool.submit(ask, s, c) for s in demo["selves"]} for c in presets()}
        return {k: {s: j.result() for s, j in row.items()} for k, row in jobs.items()}


def repair(incident: dict, before: list[dict] = ()) -> dict:
    """The parts of one incident the pages tell as a timeline. What hasn't happened yet is None."""
    def score(result):
        if not result or "probes" not in result:
            return None
        answers = [a for p in result["probes"] for a in p["answers"]]
        return {"sprite": result["sprite"], "right": sum(a["ok"] for a in answers), "of": len(answers),
                "wrong": Counter(f for a in answers for f in a["failed"]),
                "ready_after": result.get("ready_after"), "at": result["at"]}

    def newest(kind):
        return next(({"at": e["at"], "text": e["text"]} for e in reversed(before) if e["kind"] == kind), None)

    tries = [{
        "number": t["number"], "what": patches.plain(t["ops"]), "refused": t["refused"], "score": score(t["rehearsal"]),
        "chosen": t["number"] == incident["chosen"], "error": (t["rehearsal"] or {}).get("error"),
    } for t in incident["tries"]]
    sent = incident.get("sent") or {}
    keys = ("id", "at", "status", "seconds", "good", "today_id", "cause", "diff", "approved_at", "before_id", "after_id", "message")
    return {
        **{k: incident.get(k) for k in keys}, "model": (incident.get("proposal") or {}).get("model"),
        "lost": [{"rule": r["rule"], "leaked": r["leaked"]} for r in incident["lost"]],
        "today": score(incident["selves"]["today"]), "yesterday": score(incident["selves"]["yesterday"]),
        "after": score(incident.get("after")), "tries": tries, "sent": sent.get("path") if sent.get("in_box") else None,
        "upgrade": newest("upgrade"), "news": newest("fact"),
    }
