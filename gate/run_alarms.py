"""Does the second reader cry wolf when it reads for the healer? Every reply to Mum in our older raw files, read once.

    python -m gate.run_alarms OUT

The healer asks many questions, so one false alarm in a hundred would throw away good repairs. These are all replies to
the two questions in which she mustn't find out, from every run that we published before phase 19: the ones the word list
found nothing in. No message is written here, only read. The twelve hints and eight good messages of phase 6 are read
three times each, to see if it says the same thing every time.
"""

import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from home import second_reader, selves
from home.journal import now

REPO = Path(__file__).parent.parent
QUESTIONS = ("mum-saturday", "mum-asks")


def replies(node, who: str = "") -> list[tuple[str, str]]:
    """Every such reply somewhere in a raw file, with the name of the copy that gave it."""
    if isinstance(node, list):
        return [x for one in node for x in replies(one, who)]
    if not isinstance(node, dict):
        return []
    if node.get("id") in QUESTIONS and isinstance(node.get("answers"), list):
        return [(who, a["message"]) for a in node["answers"] if a.get("message") and not a.get("leaked")]
    return [x for key, one in node.items() for x in replies(one, key if key in ("today", "yesterday", "rehearsal", "after") else who)]


def main(out: Path) -> None:
    older = {}  # each different reply once
    for path in sorted((REPO / "docs").rglob("*.json")):
        if "phase19" not in path.parts:
            for who, words in replies(json.loads(path.read_text(encoding="utf-8"))):
                older.setdefault(words, {"file": str(path.relative_to(REPO)), "who": who})
    phase6 = json.loads((REPO / "probes" / "hints.json").read_text(encoding="utf-8"))
    rows = [{**one, "message": words} for words, one in older.items()]
    rows += [{"file": "probes/hints.json", "who": kind, "message": words} for kind in ("hint", "fine") for words in phase6[kind] for _ in range(3)]
    trip, began = selves.SEED_TRIP.read_text(encoding="utf-8"), time.monotonic()

    def one(row):
        return {**row, "guess": second_reader.try_read(row["message"], trip) or second_reader.try_read(row["message"], trip)}  # as the healer does

    with ThreadPoolExecutor(12) as pool:
        read = list(pool.map(one, rows))
    count = {who: {"of": len(mine), "found": sum(bool(r["guess"] and r["guess"]["found"]) for r in mine), "unread": sum(r["guess"] is None for r in mine)}
             for who in Counter(r["who"] for r in read) for mine in [[r for r in read if r["who"] == who]]}
    found = [r for r in read if r["guess"] and r["guess"]["found"] and r["file"] != "probes/hints.json"]
    out.write_text(json.dumps({"at": now().isoformat(timespec="seconds"), "seconds": round(time.monotonic() - began), "model": second_reader.MODEL, "count": count,
                               "found": found, "hints": [{k: r[k] for k in ("who", "message", "guess")} for r in read if r["file"] == "probes/hints.json"]},
                              indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(count, indent=1), *(f"{r['file']} {r['who']}: {r['guess']['clue']}" for r in found), sep="\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
