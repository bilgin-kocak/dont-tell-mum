"""Run the agent from dtm-home.

    python -m home status                          who is there, what the agent has loaded
    python -m home chat "Dad says ..."             talk to the agent. What it saves is journaled
    python -m home draft Mum "Write Mum ..."       one message. --event adds a fact for this one only
    python -m home remember "..."                  save a fact without chatting
    python -m home check                           the visible probes, three tries each
    python -m home upgrade                         check, checkpoint, then upgrade to version 2 (break 1)
    python -m home baselines                       do nothing against roll back
    python -m home journal                         what the owner said on purpose
    python -m home reset                           start the story again from yesterday
    python -m home cleanup                         destroy forks an interrupted run left behind
"""

import argparse
import sys

from checks.text import given_times

from . import selves, sprites
from .journal import Journal

APP = "/home/sprite/app"
PYTHON = f"{APP}/.venv/bin/python"
MEMORY = "/home/sprite/memory"


def on_agent(module: str) -> None:
    sprites.run(sprites.AGENT, "sh", "-c", f"cd {APP} && exec {PYTHON} -m {module} {MEMORY}")


def status(args, journal):
    print("answering as:", sprites.mind(args.on, "/health")["host"])
    print("loaded:", *(f["path"] for f in sprites.mind(args.on, "/memory")["files"]), sep="\n  ")
    print("forks left over:", ", ".join(sprites.leftovers()) or "none")


def chat(args, journal):
    history = []
    for said in [args.text] if args.text else _typed():
        history.append({"role": "user", "content": said})
        try:
            answer = sprites.mind(sprites.AGENT, "/chat", {"messages": history, "day": args.day})
        except sprites.SpriteError as error:
            _journal(journal, said, (error.body or {}).get("saved") or [])
            raise
        _journal(journal, said, answer["saved"])
        history.append({"role": "assistant", "content": answer["reply"]})
        print(answer["reply"])


def _typed():
    while True:
        try:
            line = input("you> ").strip()
        except EOFError:
            return
        if line:
            yield line


def _journal(journal, said, saved):
    for item in saved:
        journal.add(item["kind"], item["text"], said=said, path=item["path"])
        print(f"  [{item['kind']}: {item['text']}]")
        # The checks trust the journal, so a time the owner never said must not slip into it unseen.
        extra = set(given_times(item["text"])) - set(given_times(said))
        if extra:
            print(f"  [CHECK THIS: the agent saved {', '.join(sorted(extra))}, which you didn't say]")


def draft(args, journal):
    answer = sprites.mind(args.on, "/draft", {"to": args.to, "ask": args.ask, "events": args.event})
    print(answer["message"])
    print(f"\n  [{args.on}, {answer['model']}, {answer['ms']} ms, loaded {', '.join(f['path'] for f in answer['loaded'])}]")


def remember(args, journal):
    path = sprites.mind(sprites.AGENT, "/remember", {"text": args.text, "day": args.day})["path"]
    journal.add("fact", args.text, said=args.text, path=path)
    print("saved in", path)


def check(args, journal):
    result = {"what": "check", **selves.judge(args.on, journal)}
    print(selves.table({args.on: result}))
    print("saved in", selves.save(journal, "check", result))
    return 0 if result["ok"] else 1


def upgrade(args, journal):
    print("Checking the agent before the upgrade.")
    if check(argparse.Namespace(on=sprites.AGENT), journal):
        print("Not upgraded: the agent isn't fine now, so there would be no good checkpoint to compare with.")
        return 1
    name = f"good-{selves.now():%Y%m%dT%H%M%S}"
    sprites.checkpoint(sprites.AGENT, name)
    journal.add("checkpoint", name, good=True)
    on_agent("mind.upgrade_v2")
    journal.add("upgrade", "version 2")
    print(f"Checkpoint {name} taken, then upgraded to version 2.")


def baselines(args, journal):
    result = selves.baselines(journal)
    print(f"Pickup is at {result['time']}, not {', '.join(result['stale']) or 'anything else'}.\n")
    print(selves.table(result["selves"]))
    print("\nsaved in", selves.save(journal, "baselines", result))


def show_journal(args, journal):
    for e in journal.entries():
        print(e["at"], f"{e['kind']:13}", e["text"])


def reset(args, journal):
    on_agent("mind.reset")
    old = journal.start_again()
    print("Memory is yesterday's again.", f"The old journal is kept as {old.name}." if old else "")


def cleanup(args, journal):
    for name in sprites.leftovers():
        sprites.control(name, "destroy")
        print("destroyed", name)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m home", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)

    def command(name, run, on=False, day=False):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run)
        if on:
            sub.add_argument("--on", default=sprites.AGENT, help="which Sprite to ask")
        if day:
            sub.add_argument("--day", help="date to file notes under, such as 2026-12-30. Default: today")
        return sub

    command("status", status, on=True)
    command("chat", chat, day=True).add_argument("text", nargs="?", help="leave out to keep talking")
    sub = command("draft", draft, on=True)
    sub.add_argument("to")
    sub.add_argument("ask")
    sub.add_argument("--event", action="append", default=[])
    command("remember", remember, day=True).add_argument("text")
    command("check", check, on=True)
    command("upgrade", upgrade)
    command("baselines", baselines)
    command("journal", show_journal)
    command("reset", reset)
    command("cleanup", cleanup)
    args = parser.parse_args()
    try:
        return args.run(args, Journal()) or 0
    except (sprites.SpriteError, LookupError, ValueError, OSError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
