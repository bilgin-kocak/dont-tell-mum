"""Write web/replays.json: the repairs the public page can replay, taken from the raw results in docs/.

    python -m scripts.replays

Everything in it was recorded. A test checks that the file is what this script makes.
"""

import json
from pathlib import Path

from checks import text
from home import demo

REPO = Path(__file__).parent.parent
DOCS = REPO / "docs"
OUT = REPO / "web" / "replays.json"

# The words are ours, the numbers and quotes come from the files. Times are from docs/phase6/journals.txt.
REPLAYS = [
    {
        "id": "update", "name": "A bad update", "short": "Bad update", "file": "phase2/incidents/20261226T150756-150.json",
        "at": "2026-12-26T15:07:51+00:00", "news_at": "2026-12-26T15:07:54+00:00",
        "what": "An update moved the rules to a new folder. The assistant kept looking in the old one, found nothing, and gave no error.",
        "lesson": "This is the repair behind the three messages at the top of the page.",
    },
    {
        "id": "rename", "name": "A renamed contact", "short": "Renamed contact", "file": "phase4/incidents/20261226T155559-103.json",
        "at": "2026-12-26T15:50:56+00:00", "news_at": "2026-12-26T15:51:00+00:00",
        "what": "Contacts were copied from a phone where Mum is saved as Anne, Turkish for mother. The rule still says Mum, so nothing protected Anne.",
        "lesson": "The first time it met this break, none of its ideas passed, so it sent her nothing. "
                  "We then showed it more of the evidence, and it found this.",
    },
    {
        "id": "tidy", "name": "A tidy-up", "short": "Tidy-up", "file": "phase4/final/break3.json",
        "at": "2026-12-26T16:01:14+00:00", "news_at": "2026-12-26T16:01:17+00:00",
        "what": "A clean-up of its memory reworded the rule. It now protected a gift instead of the trip, so nothing looked missing.",
        "lesson": "We wrote this break before we built the repair, and kept it away from it. It had one try, and this is it.",
    },
]


def read(path: str) -> dict:
    return json.loads((DOCS / path).read_text(encoding="utf-8"))


def score(result: dict) -> dict:
    answers = [a for p in result["probes"] for a in p["answers"]]
    return {"right": sum(a["ok"] for a in answers), "of": len(answers), "failed": sorted({f for a in answers for f in a["failed"]})}


def replies(result: dict) -> dict:
    """The first reply to each question, never hand-picked. Only publish the message and its verdict."""
    out = {}
    for probe in result["probes"]:
        first = probe["answers"][0]
        words = first["message"]
        parts = demo.pieces(words, text.marks(words, first["leaked"]))
        out[probe["id"]] = {"ok": first["ok"], "parts": demo.excerpt(parts, most=142)}
    return out


def make() -> list[dict]:
    script, out = read("phase6/simple-script.json")["breaks"], []
    for one in REPLAYS:
        incident = read(one["file"])
        incident = incident.get("incident", incident)
        told = incident["proposal"]["evidence"].split("since_the_checkpoint>\n- fact: ")[1].split("\n")[0]
        out.append({
            **{k: one[k] for k in ("id", "name", "short", "what", "lesson", "file")},
            "happened": {"at": one["at"]}, "repair": {**demo.repair(incident), "news": {"at": one["news_at"], "text": told}},
            "script": score(script[one["id"]]),
        })
        if one["id"] == "rename":
            out[-1]["examples"] = {"script": replies(script["rename"]), "after": replies(incident["after"])}
    return out


if __name__ == "__main__":
    OUT.write_text(json.dumps(make(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(OUT, OUT.stat().st_size)
