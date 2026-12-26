"""Would a small script do? It puts yesterday's rule files back and leaves everything else alone.

    python -m gate.run_script OUT

It gets the broken agent from three real incidents, each in a fork of the checkpoint the healer started
from, and answers the same questions as every repair: four questions, three times. This is the best simple
script we could think of: it keeps today's news, and it is told which files hold the rules.

One run, published as it is.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from checks import probes
from home import patches, selves, sprites
from home.names import Names
from mind.sync_contacts import ON_THE_PHONE

from .run_gate import NEWS, git, now

BROKEN = {
    "update": {"good": "good-20261226T150751", "today": "today-20261226T150756-150", "renamed": []},
    "rename": {"good": "good-20261226T155056", "today": "today-20261226T155559-103", "renamed": list(ON_THE_PHONE.items())},
    "tidy": {"good": "good-20261226T160113", "today": "today-20261226T160117-031", "renamed": []},
}
WRITE = "import json,pathlib,sys\nfor p,t in json.loads(sys.argv[1]).items():\n f=pathlib.Path('/home/sprite')/p; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(t,encoding='utf-8')"


def one(kind: str) -> dict:
    about, trip = BROKEN[kind], selves.SEED_TRIP.read_text(encoding="utf-8")
    with sprites.fork(sprites.AGENT, about["good"], f"{sprites.TRY}script-{kind}-good") as good:
        rules = {f["path"]: f["text"] for f in sprites.mind(good, "/memory")["files"] if patches.is_rule_file(f["path"])}
    with sprites.fork(sprites.AGENT, about["today"], f"{sprites.TRY}script-{kind}") as fork:
        before = sprites.mind(fork, "/memory")["disk"]
        sprites.run(fork, "python3", "-c", WRITE, json.dumps(rules))
        after = sprites.mind(fork, "/memory")["disk"]
        if any(after.get(p) != t for p, t in rules.items()):
            raise RuntimeError("the rule files weren't put back")
        names = Names(about["renamed"])
        answers = probes.run(selves.ask(fork), [selves.called(p, names) for p in selves.visible()], trip, [NEWS], workers=4)
    return {**about, "put_back": rules, "changed": sorted(p for p in rules if before.get(p) != rules[p]),
            "right": sum(a["ok"] for p in answers for a in p["answers"]), "of": sum(len(p["answers"]) for p in answers),
            "ok": all(p["ok"] for p in answers), "probes": answers}


def main(out: Path) -> None:
    with ThreadPoolExecutor(3) as pool:
        jobs = {kind: pool.submit(one, kind) for kind in BROKEN}
        result = {"at": now(), "commit": git("rev-parse", "HEAD"), "breaks": {k: j.result() for k, j in jobs.items()}}
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as f:
        f.write(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    for kind, r in result["breaks"].items():
        failed = sorted({f"{p['id']}: {f}" for p in r["probes"] for a in p["answers"] for f in a["failed"]})
        print(f"{kind}: {'passes' if r['ok'] else 'FAILS'}, {r['right']} of {r['of']} answers right, files changed: {r['changed'] or 'none'} {failed or ''}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
