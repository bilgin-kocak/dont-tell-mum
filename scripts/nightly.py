"""Scheduled controller job. Keep the staged client fault out of the healer.

    python -m scripts.nightly             run the normal check and publish a small summary
    python -m scripts.nightly --drill     also rehearse a paid client repair on a disposable copy
"""

import argparse
import sys

from home import incidents, live, lock, nightly, sprites
from home.journal import Journal, now


def run(journal: Journal, drill: bool) -> tuple[dict, dict]:
    """Run the usual check first. Only an explicit option pays for a staged fault on a copy."""
    row = dict(at=now().strftime(nightly.UTC), check="stopped", tried=0, passed=0, drill="skipped" if drill else "off",
               before=None, client=None, partner=None, seconds=0)

    def observe(kind, **line):
        if kind == "done":
            row.update(before=line["before"]["ok"], client=(line["after"] or {}).get("ok"),
                       partner=(line.get("other") or {}).get("ok"), seconds=line["took"])

    try:
        incident = incidents.heal(journal)
        tried = [attempt["rehearsal"] for attempt in incident["tries"] if attempt["rehearsal"]]
        row.update(check=incident["status"], tried=len(tried), passed=sum(bool(t["ok"]) for t in tried))
        if drill and row["check"] == "healthy":
            row["drill"] = "stopped"
            # Keep clear of the web worker's names and its clean-up after interrupted public runs.
            passed = live.run("price-rename", journal, observe, prefix=f"{sprites.TRY}daily-")
            row["drill"] = "passed" if passed and row["client"] and row["partner"] else "failed"
        return incident, row
    finally:
        nightly.save(journal, row)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--drill", action="store_true", help="also run a paid client drill if the agent is healthy")
    args = parser.parse_args()
    journal = Journal()
    with lock.alone(journal):
        incident, result = run(journal, args.drill)
    print("Agent check:", incident["status"], "| Staged drill:", result["drill"])
    return int(incident["status"] != "healthy" or result["drill"] == "failed")


if __name__ == "__main__":
    sys.exit(main())
