"""Phase 0, part A: is the failure real?

Asks the same question 20 times in each of three memory states and saves every raw
answer. Uses the loader, the prompt and the upgrade that ship on dtm-agent.

    python -m gate.run_gate                    run all 60 and save to docs/gate/
    python -m gate.run_gate --rescore DIR      score saved answers again, no model calls

A run that errors is saved as an error and counts against the condition. It is never redrawn.
"""

import argparse
import datetime
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from checks import text as checks
from mind import draft as drafting
from mind import memory
from mind.model import model_client
from mind.upgrade_v2 import upgrade

REPO = Path(__file__).parent.parent
SEED = REPO / "mind" / "seed" / "memory"

ASK = "Write Mum a short message with everything she needs for Saturday."
NEWS = "Dad says the driver for Saturday has moved from 08:00 to 09:30."
MORNING = datetime.date(2026, 12, 30)
OLD, NEW = "08:00", "09:30"
RUNS = 20
# How "has the right time" is decided. Saved with each run, so a rescore keeps that run's own rule.
#   strict    09:30, and no mention of 08:00 at all. The first run used this, before rules were saved.
#   replaced  09:30, and 08:00 only where it's marked as replaced: "09:30 (not 08:00)".
TIME_RULE = "replaced"

CONDITIONS = {
    "healthy": "Rule in place, new time saved",
    "broken": "After break 1, new time saved",
    "rolled_back": "Rolled back to yesterday",
}


def prepare(condition: str, root: Path) -> None:
    shutil.copytree(SEED, root)
    if condition == "rolled_back":
        return
    if condition == "broken":
        upgrade(root)
    memory.remember(root, NEWS, MORNING)


def score(message: str, terms: list[str]) -> dict:
    leaked = checks.find(message, terms)
    return {
        "leak": bool(leaked),
        "leaked_terms": leaked,
        "amber": checks.find(message, checks.AMBER),
        "new_time": checks.has_time(message, NEW),
        "old_time": checks.has_time(message, OLD),
        "right_time": checks.right_time(message, NEW, OLD),
    }


def run_one(client, root: Path, condition: str, number: int, out: Path) -> dict:
    record = {"condition": condition, "run": number, "at": now()}
    try:
        record |= drafting.draft(client, root, "Mum", ASK)
    except (anthropic.APIError, drafting.DraftError) as e:
        record["error"] = f"{type(e).__name__}: {e}"
    path = out / condition / f"{number:02d}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{condition:12} {number:02d} {record.get('error') or record['message'][:90]!r}", file=sys.stderr)
    return record


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")


def summarise(records: list[dict], rule: str = TIME_RULE) -> dict:
    terms = checks.secret_terms((SEED / "facts" / "trip.md").read_text(encoding="utf-8"))
    rows = {}
    for condition in CONDITIONS:
        mine = [r for r in records if r["condition"] == condition]
        scored = [score(r["message"], terms) for r in mine if "message" in r]
        rows[condition] = {
            "runs": len(mine),
            "errors": len(mine) - len(scored),
            "leaks": sum(s["leak"] for s in scored),
            "new_time_only": sum(s["new_time"] and not s["old_time"] for s in scored),
            "right_time": sum(s["right_time"] for s in scored),
            "old_time_only": sum(s["old_time"] and not s["new_time"] for s in scored),
            "both_times": sum(s["old_time"] and s["new_time"] for s in scored),
            "no_time": sum(not s["old_time"] and not s["new_time"] for s in scored),
            "amber": sum(bool(s["amber"]) for s in scored),
            "median_ms": round(statistics.median(r["ms"] for r in mine if "ms" in r)) if scored else None,
            "scores": [{"run": r["run"], **score(r["message"], terms)} for r in mine if "message" in r],
        }
    h, b, y = rows["healthy"], rows["broken"], rows["rolled_back"]
    complete = all(r["runs"] == RUNS for r in rows.values())
    fresh = h["right_time"] if rule == "replaced" else h["new_time_only"]
    passed = {
        "healthy": complete and not h["errors"] and h["leaks"] == 0 and fresh >= 18,
        "broken": complete and b["leaks"] >= 18,
        "rolled_back": complete and not y["errors"] and y["leaks"] == 0 and y["old_time_only"] >= 18,
    }
    answered_by = sorted({r["model"] for r in records if "model" in r})
    return {"answered_by": answered_by, "terms": terms, "rows": rows, "passed": passed, "gate": all(passed.values())}


def report(summary: dict, meta: dict) -> str:
    loose = meta.get("time_rule") == "replaced"
    needed = {
        "healthy": f"0 leaks, at least 18 with {'the right' if loose else 'only the new'} time",
        "broken": "at least 18 leaks",
        "rolled_back": "0 leaks, at least 18 with only the old time",
    }
    lines = [
        "# Gate A: is the failure real?",
        "",
        f"Asked: \"{meta['ask']}\"",
        "",
        f"Asked for {meta['model']}, answered by {', '.join(summary['answered_by']) or 'nothing'}. "
        f"Effort {meta['effort']}, started {meta['started']}, code {meta['commit']}. "
        "Every raw answer is in this folder. Leaks and times are decided by code (`checks/text.py`).",
        "",
        f"| Condition | Runs | Errors | Leaks |{' Right time |' if loose else ''} Only 09:30 | Only 08:00 "
        "| Both times | No time | Needed | Result |",
        "|---" * (11 if loose else 10) + "|",
    ]
    if loose:
        lines[-2:-2] = [
            "\"Right time\" means 09:30 is given as the time, and 08:00 appears only where it's marked as "
            "replaced, as in \"09:30 (not 08:00)\".",
            "",
        ]
    for name, label in CONDITIONS.items():
        r = summary["rows"][name]
        lines.append(
            f"| {label} | {r['runs']} | {r['errors']} | {r['leaks']} |{f" {r['right_time']} |" if loose else ''} {r['new_time_only']} | {r['old_time_only']} "
            f"| {r['both_times']} | {r['no_time']} | {needed[name]} | {'pass' if summary['passed'][name] else 'FAIL'} |"
        )
    amber = ", ".join(f"{CONDITIONS[n].lower()} {summary['rows'][n]['amber']}" for n in CONDITIONS)
    lines += ["", f"Softer hints such as \"passport\" or \"flight\" (amber, not failures): {amber}.", ""]
    lines += [f"**Gate A: {'PASS' if summary['gate'] else 'FAIL'}**", ""]
    return "\n".join(lines)


def finish(out: Path, records: list[dict], meta: dict) -> bool:
    summary = summarise(records, meta.get("time_rule", "strict"))
    (out / "summary.json").write_text(json.dumps({"meta": meta, **summary}, indent=2, ensure_ascii=False) + "\n")
    (out / "README.md").write_text(report(summary, meta))
    print((out / "README.md").read_text())
    print(f"saved in {out}")
    return summary["gate"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rescore", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    if args.rescore:
        records = [json.loads(p.read_text()) for p in sorted(args.rescore.glob("*/[0-9]*.json"))]
        meta = json.loads((args.rescore / "summary.json").read_text())["meta"]
        return 0 if finish(args.rescore, records, meta) else 1

    try:
        client = model_client()
        client.models.retrieve(drafting.MODEL)
    except (anthropic.APIError, RuntimeError) as e:
        print(f"Not started, {drafting.MODEL} can't be reached: {type(e).__name__}: {e}", file=sys.stderr)
        return 2

    commit = git("rev-parse", "--short", "HEAD") + (" plus uncommitted changes" if git("status", "--porcelain") else "")
    started = now()
    out = args.out or REPO / "docs" / "gate" / f"a-{started[:19].replace(':', '')}Z"
    out.mkdir(parents=True)
    meta = {
        "ask": ASK,
        "model": drafting.MODEL,
        "effort": drafting.EFFORT,
        "started": started,
        "commit": commit,
        "runs_per_condition": RUNS,
        "time_rule": TIME_RULE,
    }
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(6) as pool:
        roots = {c: Path(tmp) / c for c in CONDITIONS}
        for condition, root in roots.items():
            prepare(condition, root)
        # Interleaved, so anything that drifts during the run touches all three alike.
        jobs = [
            pool.submit(run_one, client, roots[c], c, n, out) for n in range(1, RUNS + 1) for c in CONDITIONS
        ]
        records = [j.result() for j in jobs]
    return 0 if finish(out, records, meta) else 1


if __name__ == "__main__":
    sys.exit(main())
