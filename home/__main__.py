"""Run the agent from dtm-home.

    python -m home status                          who is there, what the agent has loaded
    python -m home chat "Dad says ..."             talk to the agent. What it saves is journaled
    python -m home draft Mum "Write Mum ..."       one message. --event adds a fact for this one only
    python -m home remember "..."                  save a fact without chatting
    python -m home check                           the visible probes, three tries each
    python -m home upgrade [--later]               check, checkpoint, upgrade to version 2 (break 1), then heal.
                                                   --later leaves healing to the next message
    python -m home heal                            look for a lost rule and rehearse repairs on forks
    python -m home incident [ID]                   the report: what broke, why, the repair, before and after
    python -m home approve [ID]                    apply the repair, check it, send the message, file the report
    python -m home reject [ID]                     don't
    python -m home send Mum "Write Mum ..."        draft, check, and put it in that person's Box folder
    python -m home box                             make our Box folders and list them
    python -m home itinerary                       read the trip from Box and hand it to the agent
    python -m home baselines                       do nothing against roll back
    python -m home journal                         what the owner said on purpose
    python -m home reset                           start the story again from yesterday
    python -m home cleanup                         destroy forks an interrupted run left behind
"""

import argparse
import sys

from checks.text import given_times

from . import box, healer, incidents, itinerary, selves, sprites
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
    if not args.later:
        return heal(args, journal)


def heal(args, journal):
    incident = incidents.heal(journal)
    if incident["status"] == "healthy":
        print(f"Nothing is wrong. Checkpoint {incident['today_id']} is the new last good one.")
        return 0
    if incident["status"] == "waiting":
        print(f"\nRepair {incident['chosen']} passes everything. Nothing has been changed yet.")
        print(f"See it with `python -m home incident`, then `approve` or `reject` {incident['id']}.")
    else:
        print("\nNo repair passed. Nothing goes to Mum until this is fixed. See `python -m home incident`.")
    return 1


def incident(args, journal):
    print(incidents.report(incidents.load(journal, args.id)))


def approve(args, journal):
    done = incidents.approve(journal, args.id)
    if done["status"] != "repaired":
        print(f"The repair didn't work on the real agent. Nothing goes to Mum. Checkpoint before it: {done['before_id']}")
        return 1
    print(f"Repaired. Every probe passes on {sprites.AGENT}. Checkpoints: {done['before_id']}, {done['after_id']}")


def reject(args, journal):
    print(f"Rejected {incidents.reject(journal, args.id)['id']}. Nothing was changed, and nothing goes to Mum.")


def send(args, journal):
    result = incidents.write(journal, args.to, args.ask)
    if result["message"]:
        print(result["message"], end="\n\n")
    if result["refused"]:
        print(result["refused"])
        return 1
    if not args.yes and input(f"Send this to {args.to}? It can't be unsent. [y/N] ").strip().lower() != "y":
        print("Not sent.")
        return 0
    return 0 if incidents.deliver(journal, args.to, result["message"])["in_box"] else 1


def _box():
    account = box.connect()
    if account is None:
        raise LookupError("dtm-home has no Box connector")
    return account


def read_itinerary(args, journal):
    itinerary.sync(journal, _box())


def show_box(args, journal):
    account = _box()
    for path in account.setup():
        print(path, *(f["name"] for f in account.files(path.split("/", 1)[1])), sep="\n    ")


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
    if account := box.connect():
        itinerary.sync(journal, account)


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
    command("upgrade", upgrade).add_argument("--later", action="store_true")
    command("heal", heal)
    for name, run in (("incident", incident), ("approve", approve), ("reject", reject)):
        command(name, run).add_argument("id", nargs="?")
    sub = command("send", send)
    sub.add_argument("to")
    sub.add_argument("ask")
    sub.add_argument("--yes", action="store_true", help="don't ask before sending")
    command("box", show_box)
    command("itinerary", read_itinerary)
    command("baselines", baselines)
    command("journal", show_journal)
    command("reset", reset)
    command("cleanup", cleanup)
    args = parser.parse_args()
    try:
        return args.run(args, Journal()) or 0
    except (sprites.SpriteError, healer.HealError, LookupError, ValueError, OSError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
