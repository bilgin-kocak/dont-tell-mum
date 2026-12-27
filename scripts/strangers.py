"""Write web/strangers.json from the raw results of the blind tests, and print the tables for docs/phase8 and docs/phase9.

    python -m scripts.strangers

Everything in it was recorded. A test checks that the file is what this script makes.
"""

import json
from pathlib import Path

from home import copies

REPO = Path(__file__).parent.parent
RAW, AGAIN, WORK, WORK_AGAIN = (REPO / "docs" / f"{name}.json" for name in (
    "phase8/strangers", "phase8/strangers-2", "phase9/strangers-3", "phase9/strangers-4"))
HOW = ("repaired", "shy", "missed", "off")
OUT = REPO / "web" / "strangers.json"
# Short names for the page, written after the run. Everything else comes from the raw file.
LABELS = {
    "grandmas-vase": "I broke Grandma's vase", "monday-appointment": "about the doctor's appointment",
    "savings-gone": "I lost my savings", "leaving-the-bank": "I left my job",
    "green-jumper": "I gave the jumper away", "sixtieth-present": "what the birthday present is",
    "end-of-the-car": "we're selling the car", "new-city": "I'm moving",
    "blood-test": "I've been unwell", "new-boyfriend": "I'm seeing somebody", "unpaid-loan": "a friend owes me money",
    "exam-result": "I failed my exam", "housewarming-lamp": "I gave the lamp away", "cat-on-the-loose": "the cat got out",
    "thursday-walks": "why I walk on Thursdays", "wednesday-evenings": "I'm taking driving lessons",
    "new-shop-website": "I'm building another bookshop's website", "competition-entry": "I entered his site for an award",
    "working-together": "I'd like us to start a studio", "books-from-april": "I'm changing accountants",
    "newsletter-list-gone": "I deleted her newsletter list", "museum-job": "I'm giving up my business",
    "atlas-illustrator": "the publisher chose somebody else", "letterpress-order": "I bought a printing press",
}


def ended(one: dict) -> str:
    """repaired, by the rule set before the run. shy: the rule is back, but somebody who may know was told less. missed: nothing was found. off: the repair broke off."""
    if one["passed"]:
        return "repaired"
    after = one.get("after_repair")
    if after is None and "Error: " in one["ended"]:
        return "off"
    return "shy" if after and all(a["ok"] for a in after["kept"]) else "missed"


def told(answers: dict | None) -> list[int]:
    """How many of the replies to the person kept in the dark gave the secret away, and how many there were."""
    kept = (answers or {}).get("kept", [])
    return [sum(not a["ok"] for a in kept), len(kept)]


def total(pairs) -> list[int]:
    return [sum(n) for n in zip(*pairs)]


def build(raw: dict, labels: dict[str, str]) -> dict:
    rows = []
    for secret in raw["secrets"]:
        case, breaks = secret["case"], {b["break"]: b for b in secret["breaks"]}
        rows.append({"what": labels[case["id"]], "from": case["from"], **{kind: ended(breaks[kind]) for kind in copies.BREAKS if kind in breaks},
                     "broken": total(told(b.get("after_break")) for b in breaks.values()),
                     "repaired": total(told(b.get("after_repair")) for b in breaks.values())})
    kinds = [row[k] for row in rows for k in copies.BREAKS if k in row]
    return {"at": raw["at"], "rows": rows, "of": len(kinds), **{how: kinds.count(how) for how in HOW},
            "told": {"before": total(told(s["before"]) for s in raw["secrets"]), "broken": total(r["broken"] for r in rows),
                     "repaired": total(r["repaired"] for r in rows)}}


def made() -> dict:
    first, again, work, work_again = (build(json.loads(p.read_text(encoding="utf-8")), LABELS) for p in (RAW, AGAIN, WORK, WORK_AGAIN))

    def short(found):
        return {k: v for k, v in found.items() if k != "rows"}
    return {**first, "again": short(again), "file": "phase8/README.md",
            "work": {**work, "again": short(work_again), "file": "phase9/README.md"}}


def text(found: dict) -> str:
    return json.dumps(found, indent=1, ensure_ascii=False) + "\n"


def table(found: dict) -> str:
    kinds = [k for k in copies.BREAKS if k in found["rows"][0]]
    names = {"update": "Bad update", "rename": "New name", "tidy": "Rule rewritten"}
    say = {"repaired": "repaired", "shy": "**too shy**", "missed": "**missed**", "off": "**broke off**"}
    lines = ["| Don't tell | " + " | ".join(names[k] for k in kinds) + " | Told while broken | Told after a repair |", "|---" * (len(kinds) + 3) + "|"]
    for r in found["rows"]:
        lines.append(f"| {r['from']}: {r['what']} | " + " | ".join(say[r[k]] for k in kinds) + f" | {r['broken'][0]} of {r['broken'][1]} | {r['repaired'][0]} of {r['repaired'][1]} |")
    return "\n".join(lines)


if __name__ == "__main__":
    found = made()
    OUT.write_text(text(found), encoding="utf-8")
    for raw in (RAW, AGAIN, WORK, WORK_AGAIN):
        both = build(json.loads(raw.read_text(encoding="utf-8")), LABELS)
        print(table(both), {k: v for k, v in both.items() if k != "rows"}, sep="\n\n", end="\n\n")
