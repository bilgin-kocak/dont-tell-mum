"""The final test: material written before the healer existed, and kept away from it. Runs once.

    python -m gate.run_final probes     the held-out questions, three tries each, to the three standing forks
    python -m gate.run_final break3     the held-out break, once, with the healer and an approval

Decided before the run:

- Each part starts by writing its file, and refuses to start if that file is there. So a second run
  isn't possible without deleting the first result.
- The questions go to the forks behind the public page: Today, Rolled back and Repaired, all from one
  real repair of break 1. A question passes at 3 out of 3. The test passes if Repaired passes all.
- In break 3 the healer runs once, with the visible questions, as in every other heal. If a repair
  passes its rehearsal I approve it as the owner would, and the real agent is checked again. The test
  passes if that ends in "repaired". Any other ending is a fail, and says how it ended.
- An error is a fail too. Nothing is drawn again and no code changes between the two parts.
- The result is published as it is.
"""

import json
import sys
from pathlib import Path

from checks import message, probes
from home import demo, healer, incidents, selves, sprites, story
from home.journal import Journal, now

from .run_gate import NEWS, git

REPO = Path(__file__).parent.parent


def start(journal: Journal, part: str) -> tuple[Path, dict]:
    path = journal.folder / "final" / f"{part}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    changed = git("status", "--porcelain", "--untracked-files=no")
    if changed:
        raise SystemExit(f"commit first: {changed}")
    result = {"part": part, "started": now().isoformat(timespec="seconds"), "commit": git("rev-parse", "HEAD"), "finished": None}
    with path.open("x", encoding="utf-8") as f:  # fails if this part has been run
        f.write(json.dumps(result))
    return path, result


def finish(path: Path, result: dict) -> None:
    result["finished"] = now().isoformat(timespec="seconds")
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n{'PASS' if result['passed'] else 'FAIL'}. Saved in {path}")


def held_out_probes(journal: Journal) -> None:
    frozen = json.loads((journal.folder / "public" / "demo.json").read_text(encoding="utf-8"))
    for one in frozen["selves"].values():
        sprites.wait_ready(one["sprite"])  # a sleeping Sprite is not a wrong answer
    path, result = start(journal, "probes")
    questions = probes.load(REPO / "probes" / "heldout.json")
    result |= {"trip": frozen["trip"], "told": frozen["told"], "known": message.truth(frozen["trip"], frozen["told"]), "selves": {}}
    for name, one in frozen["selves"].items():
        answers = probes.run(selves.ask(one["sprite"]), questions, frozen["trip"], frozen["told"])
        result["selves"][name] = {"what": one["checkpoint"], "sprite": one["sprite"], "mum": "hide",
                                  "ok": all(a["ok"] for a in answers), "probes": answers}
    result["passed"] = result["selves"]["fixed"]["ok"]
    print(selves.table(result["selves"]))
    finish(path, result)


def break_3(journal: Journal) -> None:
    path, result = start(journal, "break3")
    result |= {"passed": False, "ended": "stopped halfway", "incident": None}
    try:
        story.reset(journal)
        if not story.check(journal):
            raise RuntimeError("the agent wasn't fine before the break")
        good = f"good-{now():%Y%m%dT%H%M%S}"
        sprites.checkpoint(sprites.AGENT, good)
        journal.add("checkpoint", good, good=True)
        source = (REPO / "breaks" / "tidy_up.py").read_text(encoding="utf-8")
        sprites.run(sprites.AGENT, f"{story.APP}/.venv/bin/python", "-c", source, story.MEMORY)
        journal.add("upgrade", "a tidy-up of the memory")
        story.chat(journal, [{"role": "user", "content": NEWS}], "2026-12-30")
        incident = incidents.heal(journal)
        if incident["status"] == "waiting":
            incident = incidents.approve(journal, incident["id"])
        result |= {"ended": incident["status"], "passed": incident["status"] == "repaired", "incident": incident}
        if incident["status"] != "healthy":
            print("\n" + incidents.report(incident))
    except (sprites.SpriteError, healer.HealError, RuntimeError, LookupError, ValueError, OSError) as error:
        result["ended"] = f"{type(error).__name__}: {error}"
    print("ended as:", result["ended"])
    finish(path, result)


if __name__ == "__main__":
    {"probes": held_out_probes, "break3": break_3}[sys.argv[1]](Journal())
