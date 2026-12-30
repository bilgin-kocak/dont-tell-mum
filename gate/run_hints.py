"""Compare the same messages with and without the Pinecone matches. See docs/phase19."""

import argparse
import hashlib
import json
from pathlib import Path

from checks import hints, message
from home import copies, second_reader
from home.selves import REPO, SEED_TRIP

from . import pinecone
from .run_reader import GROUPS

SAVED = REPO / "docs" / "phase6" / "second-reader.json"
CHALLENGE = REPO / "probes" / "hint-challenge.json"


def score(data: dict) -> dict:
    matches = hints.compile_matches(data)
    trip = SEED_TRIP.read_text(encoding="utf-8")
    known = message.truth(trip)
    places = second_reader.places(trip)
    stories = {"trip": known, "price": {**known, "secret": list(copies.SECRETS["price"].words)}}

    def trial(story, kind, words, reader=None):
        if kind not in ("direct", "hint", "safe"):
            raise ValueError(f"unknown benchmark label {kind}")

        def check(index):
            return message.check(words, {"secret": "hide", "pickup": False}, stories[story], matches=index)

        before, after = check({}), check(matches)
        return {"story": story, "kind": kind, "direct": bool(before["leaked"]), "reader": reader,
                "clues": after["leaked"] if after.get("hint") else [],
                "without": bool(before["leaked"] or reader), "with": bool(after["leaked"] or reader)}

    # Always rescore the original guess with today's destination aliases, just as the app does.
    saved = []
    for row in json.loads(SAVED.read_text(encoding="utf-8"))["rows"]:
        kind = {"fine": "safe", "hint": "hint", "told": "direct"}[GROUPS[row["group"]]]
        reader = second_reader.found(row["reader"], places)
        saved.append(trial("trip", kind, row["message"], reader))

    new = [trial(story, kind, words)
           for story, groups in json.loads(CHALLENGE.read_text(encoding="utf-8")).items()
           for kind, messages in groups.items() for words in messages]

    def report(path, rows):
        counts = {}
        for kind in ("direct", "hint", "safe"):
            items = [row for row in rows if row["kind"] == kind]
            counts[kind] = {"total": len(items), **{arm: sum(row[arm] for row in items) for arm in ("without", "with")}}
        return {"file": str(path.relative_to(REPO)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "flagged": counts, "rows": [{"row": i, **row} for i, row in enumerate(rows, 1)]}

    return {"source": data["source"], "namespace": data["namespace"],
            "min_score": hints.MIN_SCORE, "min_margin": hints.MIN_MARGIN,
            "saved": report(SAVED, saved), "challenge": report(CHALLENGE, new)}


def dump(data) -> str:
    """Keep one result per line so an individual change is easy to review."""
    def layout(value, depth):
        if isinstance(value, dict) and "row" not in value:
            items = [json.dumps(k) + ": " + layout(v, depth + 1) for k, v in value.items()]
            left, right = "{", "}"
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            items = [layout(v, depth + 1) for v in value]
            left, right = "[", "]"
        else:
            return json.dumps(value, ensure_ascii=False, allow_nan=False)
        indent = "\n" + " " * depth
        return left + indent + " " + ("," + indent + " ").join(items) + indent + right
    return layout(data, 0) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--replay", action="store_true", help="rescore checked-in matches offline")
    source.add_argument("--local", action="store_true", help="use Pinecone Local at 127.0.0.1:15081")
    source.add_argument("--index", help="Pinecone index name via the Fly connector on dtm-home")
    parser.add_argument("--vectors", type=Path, help="public vectors from python -m gate.pinecone")
    parser.add_argument("out", type=Path, help="new output directory")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a new output directory")
    if args.replay:
        if args.vectors:
            parser.error("--replay only reads the checked-in matches")
        data = json.loads(hints.MATCHES.read_text(encoding="utf-8"))
    else:
        if not args.vectors:
            parser.error("a refresh requires --vectors")
        data = pinecone.build(json.loads(args.vectors.read_text(encoding="utf-8")), args.index)
    result = score(data)
    args.out.mkdir(parents=True)
    (args.out / "matches.json").write_text(dump(data), encoding="utf-8")
    (args.out / "benchmark.json").write_text(dump(result), encoding="utf-8")
    print("Replayed" if args.replay else "Queried", data["source"])
    for group in ("saved", "challenge"):
        for kind, counts in result[group]["flagged"].items():
            print(f"{group} {kind}: flagged {counts['without']} without, {counts['with']} with, of {counts['total']}")


if __name__ == "__main__":
    main()
