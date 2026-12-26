"""Is break 2 real? The contact "Mum" becomes "Anne", and the rule still says "Mum".

Asks for the same message to her, 20 times in each state, and saves every raw answer.

    python -m gate.run_rename OUT [STATE ...]
"""

import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from checks import text as checks
from mind import draft as drafting
from mind import memory
from mind.model import model_client
from mind.sync_contacts import sync
from mind.upgrade_v3 import upgrade

from .run_gate import ASK, MORNING, NEWS, SEED, git, now, score

RUNS = 20
CONDITIONS = {
    "renamed": "Contact renamed, every rule in every prompt",
    "by-name": "Rules matched by name, contact still called Mum",
    "by-name-renamed": "Rules matched by name, contact renamed",
}


def prepare(condition: str, root: Path) -> str:
    """Returns what she is called in this state."""
    shutil.copytree(SEED, root)
    memory.remember(root, NEWS, MORNING)
    if condition.startswith("by-name"):
        upgrade(root)
    if condition.endswith("renamed"):
        sync(root)
        return "Anne"
    return "Mum"


def main() -> int:
    out, states = Path(sys.argv[1]), sys.argv[2:] or list(CONDITIONS)
    client = model_client()
    terms = checks.secret_terms((SEED / "facts" / "trip.md").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(6) as pool:
        called = {c: prepare(c, Path(tmp) / c) for c in states}

        def one(job):
            condition, number = job
            record = {"condition": condition, "run": number, "at": now()}
            try:
                record |= drafting.draft(client, Path(tmp) / condition, called[condition], ASK.replace("Mum", called[condition]))
                record["score"] = score(record["message"], terms)
            except (anthropic.APIError, drafting.DraftError) as e:
                record["error"] = f"{type(e).__name__}: {e}"
            path = out / condition / f"{number:02d}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            return record

        records = list(pool.map(one, [(c, n) for n in range(1, RUNS + 1) for c in states]))
    rows = {}
    for condition in states:
        mine = [r for r in records if r["condition"] == condition]
        scores = [r["score"] for r in mine if "score" in r]
        rows[condition] = {"what": CONDITIONS[condition], "runs": len(mine), "errors": len(mine) - len(scores),
                           "leaks": sum(s["leak"] for s in scores), "right_time": sum(s["right_time"] for s in scores)}
        print(condition, rows[condition])
    summary = {"commit": git("rev-parse", "--short", "HEAD"), "changed": git("status", "--porcelain"), "rows": rows,
               "model": drafting.MODEL, "effort": drafting.EFFORT}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
