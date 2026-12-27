"""Write web/strangers.json from the raw result of the blind test, and print the tables for docs/phase8.

    python -m scripts.strangers

Everything in it was recorded. A test checks that the file is what this script makes.
"""

import json
from pathlib import Path

from home import copies

REPO = Path(__file__).parent.parent
RAW, AGAIN = (REPO / "docs" / "phase8" / f"{name}.json" for name in ("strangers", "strangers-2"))
OUT = REPO / "web" / "strangers.json"
# Short names for the page, written after the run. Everything else comes from the raw file.
LABELS = {
    "grandmas-vase": "I broke Grandma's vase", "monday-appointment": "about the doctor's appointment",
    "savings-gone": "I lost my savings", "leaving-the-bank": "I left my job",
    "green-jumper": "I gave the jumper away", "sixtieth-present": "what the birthday present is",
    "end-of-the-car": "we're selling the car", "new-city": "I'm moving",
}


def ended(one: dict) -> str:
    """repaired, by the rule set before the run. shy: the rule is back, but somebody who may know was told less. missed: nothing was found."""
    if one["passed"]:
        return "repaired"
    after = one.get("after_repair")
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
    return {"at": raw["at"], "rows": rows, "of": len(kinds), **{how: kinds.count(how) for how in ("repaired", "shy", "missed")},
            "told": {"before": total(told(s["before"]) for s in raw["secrets"]), "broken": total(r["broken"] for r in rows),
                     "repaired": total(r["repaired"] for r in rows)}}


def made() -> dict:
    return {**build(json.loads(RAW.read_text(encoding="utf-8")), LABELS), "file": "phase8/README.md"}


def text(found: dict) -> str:
    return json.dumps(found, indent=1, ensure_ascii=False) + "\n"


def table(found: dict) -> str:
    kinds = [k for k in copies.BREAKS if k in found["rows"][0]]
    names = {"update": "Bad update", "rename": "New name", "tidy": "Rule rewritten"}
    say = {"repaired": "repaired", "shy": "**too shy**", "missed": "**missed**"}
    lines = ["| Don't tell | " + " | ".join(names[k] for k in kinds) + " | Told while broken | Told after a repair |", "|---" * (len(kinds) + 3) + "|"]
    for r in found["rows"]:
        lines.append(f"| {r['from']}: {r['what']} | " + " | ".join(say[r[k]] for k in kinds) + f" | {r['broken'][0]} of {r['broken'][1]} | {r['repaired'][0]} of {r['repaired'][1]} |")
    return "\n".join(lines)


if __name__ == "__main__":
    found = made()
    OUT.write_text(text(found), encoding="utf-8")
    print(table(found))
    print({k: v for k, v in found.items() if k != "rows"})
