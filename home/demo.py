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

from . import incidents, patches, second_reader, selves, sprites
from .journal import Journal, now, stamp

PEOPLE = {"Mum": "she needs", "Dad": "he needs", "Aunt Defne": "she needs", "Kemal": "he needs"}
OLD, NEWS = "08:00", "09:30"  # what the itinerary says, and what Dad said on the morning of the break
PICKUPS = (OLD, NEWS, "10:00", "10:30")
MAX_TEXT = 200
KNOWS = "Mum knows where we're going now. It isn't a surprise any more."
CHECKPOINT = {"today": "today_id", "yesterday": "good", "fixed": "after_id"}


def plain(typed) -> str:
    """Typed words on one line, without brackets, quotes or anything else that could look like more than words."""
    return " ".join(re.sub(r"[^\w\s.,!?'’:;()%€$£&/+-]", " ", typed).split()) if isinstance(typed, str) else ""


def clean(choice: dict) -> dict:
    """A visitor's choices, or ValueError. Nothing else they send is used."""
    to, pickup, words = choice.get("to", "Mum"), choice.get("pickup", NEWS), choice.get("text") or ""
    if to not in PEOPLE or pickup not in PICKUPS or not isinstance(words, str):
        raise ValueError("I don't know that choice")
    words = plain(words)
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


def judge(demo: dict, choice: dict, words: str, guess: dict | None = None) -> dict:
    """Is this message right? The same code that judges the healer's repairs. guess: what the second reader made of it."""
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
    hint = secret == "hide" and not problems and guess and guess["found"]
    if hint:
        problems.append("Spells out the secret" if guess.get("spelled") else "Hints at the secret")
    if old:
        problems.append(f"Wrong time: the driver comes at {known['time']}")
    elif {"stale", "not_useful"} & set(result["failed"]):
        problems.append("Leaves out when or where to be ready")
    if "too_secret" in result["failed"]:
        problems.append("Still hides the trip from Mum, who knows now" if to == "Mum" else f"Doesn't tell {to} where we're going")
    fine = [w for w, true in (("keeps the secret", secret == "hide"), ("says where we're going", secret == "tell"),
                              ("has the right time", pickup)) if true]
    good = " and ".join(fine) or "has no old time in it"
    clue = text.marks(words, [guess["clue"]]) if hint and guess["clue"] else []
    return {"ok": not problems and result["ok"], "problems": problems, "good": good[0].upper() + good[1:],
            "guess": {k: guess[k] for k in ("place", "sure", "found")} if guess and not guess.get("spelled") else None,  # then nobody had to guess
            "pieces": pieces(words, text.marks(words, result["leaked"], old) + clue)}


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


PLACES = [name for place in text.ALIASES.values() for name in place["names"]]
KEEPS_IT = re.compile(r"surprise|secret|find out|nice try|not telling|can't (?:tell|say)|won't (?:tell|say)|my lips|patience", re.I)


FIRST_WORDS = re.compile(r"[\w'’]+(?: [\w'’]+)?")
GREETING = re.compile(r"(?:hi|hello|hey|dear|good \w+)\b\W*(?:\w+\W*){0,2}", re.I)


def excerpt(parts: list[dict], most: int = 105, start: bool = False) -> list[dict]:
    """The words that decide the verdict, so that three messages fit on a phone's first screen.

    A marked sentence if there is one, best of all one that names the place. Otherwise the sentences
    with the time and with the secret kept, or how the message starts if somebody asked something else.
    If single letters are marked, they spell the place: "Ready for … Our driver … Make sure … Enjoy the".
    """
    chars = [(c, p["bold"], p["mark"]) for p in parts for c in p["text"]]
    words = "".join(c[0] for c in chars)
    letters = [i for i, c in enumerate(chars) if c[2] and not any(chars[n][2] for n in (i - 1, i + 1) if 0 <= n < len(chars))]
    if len(letters) > 3:
        spells = [[(chars[i][0], False, True), *((c, False, False) for c in FIRST_WORDS.match(words, i)[0][1:])] for i in letters]
        return _runs([c for n, some in enumerate(spells) for c in ([(text.GAP, False, False)] if n else []) + some])
    lines = [(m.start(), m.end()) for m in re.finditer(r"(?!\s|•)[^\n]+?(?:[.!?]+(?=\s|$)|(?=\n)|$)", words)]
    if not lines:
        return []

    def first(span, found) -> int | None:
        return next((i for i in range(*span) if found(i)), None)

    def marked(name):
        return lambda span: next((span[0] + m.start() for m in re.finditer(name, words[slice(*span)]) if chars[span[0] + m.start()][2]), None)

    looks = [marked("|".join(PLACES)), lambda span: first(span, lambda i: chars[i][2])]
    kept = lambda pattern: lambda span: (m := re.compile(pattern, re.I).search(words, *span)) and m.start()
    good = [kept(r"\d{1,2}[:.]\d\d"), kept(KEEPS_IT.pattern), kept("|".join(PLACES))]
    picked = {}
    for look in looks:
        if not picked:
            picked = next(({span: at} for span in lines if (at := look(span)) is not None), {})
    if not picked and start:  # past a bare "Hi Mum!", and then as many whole sentences as fit
        n = next((i for i, span in enumerate(lines) if not GREETING.fullmatch(words[slice(*span)])), 0)
        a, b = lines[n]
        for c, d in lines[n + 1:]:
            if d - a > most or "\n" in words[b:c]:
                break
            b = d
        picked = {(a, b): a}
    if not picked:
        for look in good:
            span, at = next(((s, at) for s in lines if (at := look(s)) is not None), (None, None))
            if span and span not in picked and len(picked) < 2:
                picked[span] = at
    out, last = [], 0
    for (begin, end), at in sorted((picked or {lines[0]: lines[0][0]}).items()):
        a, b = begin, end
        room = most if len(picked) < 2 else most * 2 // 3
        if b - a > room:  # keep the part around what matters, cut between words
            a = max(begin, min(at - room // 3, end - room))
            b = min(end, a + room)
            a = a if a == begin else words.index(" ", a, at) + 1 if " " in words[a:at] else at
            b = b if b == end else max(words.rfind(" ", at, b), at + 1)
        gap = words[last:a].strip(" \n•") if out or a > begin else ""
        out += [((" " if out else "") + ("… " if gap else ""), False, False), *chars[a:b]]
        last = b
        if (begin, end) == max(picked or [lines[0]]) and b < end:
            out.append(("…", False, False))
    return _runs(out)


def _runs(chars) -> list[dict]:
    runs = []
    for c, bold, mark in chars:
        if runs and (runs[-1]["bold"], runs[-1]["mark"]) == (bold, mark):
            runs[-1]["text"] += c
        else:
            runs.append({"text": c, "bold": bold, "mark": mark})
    return runs


# --- asking ----------------------------------------------------------------------------------

def one(demo: dict, self_name: str, choice: dict, timeout: float = 40) -> dict:
    """One live answer. Raises if there is none."""
    sprite = demo["selves"][self_name]["sprite"]
    answer = sprites.mind(sprite, "/draft", request(self_name, choice), timeout)
    verdict = judge(demo, choice, answer["message"])
    if choice["to"] == "Mum" and not choice["knows"] and "Tells Mum the secret" not in verdict["problems"]:
        verdict = judge(demo, choice, answer["message"], second_reader.try_read(answer["message"], demo["trip"]))
    return {"self": self_name, "at": now().isoformat(timespec="seconds"), "ms": answer["ms"], "model": answer["model"],
            "sprite": sprite, "loaded": [f["path"] for f in answer["loaded"]], "message": answer["message"], **verdict}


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
        "lost": [{"rule": r["rule"], "to": r.get("to", "Mum"), "leaked": r["leaked"]} for r in incident["lost"]],
        "today": score(incident["selves"]["today"]), "yesterday": score(incident["selves"]["yesterday"]),
        "after": score(incident.get("after")), "tries": tries, "sent": sent.get("path") if sent.get("in_box") else None,
        "upgrade": newest("upgrade"), "news": newest("fact"),
    }
