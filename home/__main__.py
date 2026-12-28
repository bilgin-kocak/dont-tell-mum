"""Run the agent from dtm-home.

    python -m home status                          who is there, what the agent has loaded
    python -m home chat "Dad says ..."             talk to the agent. What it saves is journaled
    python -m home draft Mum "Write Mum ..."       one message. --event adds a fact for this one only
    python -m home remember "..."                  save a fact without chatting
    python -m home check                           the visible probes, three tries each
    python -m home upgrade [--later]               check, checkpoint, upgrade to version 2 (break 1), then heal.
                                                   --later leaves healing to the next message
    python -m home rename [--later]                version 3, check, checkpoint, then copy contact names from a phone
                                                   where Mum is called "Anne" (break 2), then heal
    python -m home heal                            look for a lost rule and rehearse repairs on forks
    python -m home nightly [--drill]               daily check with public counts and an optional client drill on a copy
    python -m home incident [ID]                   the report: what broke, why, the repair, before and after
    python -m home approve [ID]                    apply the repair, check it, send the message, file the report
    python -m home reject [ID]                     don't
    python -m home send Mum "Write Mum ..."        draft, check, and put it in that person's Box folder
    python -m home box                             make our Box folders and list them
    python -m home itinerary                       read the trip from Box and hand it to the agent
    python -m home baselines                       do nothing against roll back
    python -m home journal                         what the owner said on purpose
    python -m home reset                           start the story again from yesterday
    python -m home freeze [ID]                     make the public page show this repair, with its own three forks
    python -m home cleanup                         destroy forks an interrupted run left behind
"""

import argparse
import contextlib
import sys

from . import box, demo, healer, incidents, itinerary, lock, nightly, selves, sprites, story
from .journal import Journal


def status(args, journal):
    print("answering as:", sprites.mind(args.on, "/health")["host"])
    print("loaded:", *(f["path"] for f in sprites.mind(args.on, "/memory")["files"]), sep="\n  ")
    print("forks left over:", ", ".join(sprites.leftovers()) or "none")


def chat(args, journal):
    history = []
    for said in [args.text] if args.text else _typed():
        history.append({"role": "user", "content": said})
        with lock.alone(journal):
            answer = story.chat(journal, history, args.day)
        for item in answer["saved"]:
            print(f"  [{item['kind']}: {item['text']}]")
            if item["warning"]:
                print(f"  [CHECK THIS: {item['warning']}]")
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


def draft(args, journal):
    answer = sprites.mind(args.on, "/draft", {"to": args.to, "ask": args.ask, "events": args.event})
    print(answer["message"])
    print(f"\n  [{args.on}, {answer['model']}, {answer['ms']} ms, loaded {', '.join(f['path'] for f in answer['loaded'])}]")


def remember(args, journal):
    path = sprites.mind(sprites.AGENT, "/remember", {"text": args.text, "day": args.day})["path"]
    journal.add("fact", args.text, said=args.text, path=path)
    print("saved in", path)


def check(args, journal):
    return 0 if story.check(journal, args.on) else 1


def upgrade(args, journal):
    if not story.upgrade(journal):
        return 1
    if not args.later:
        return heal(args, journal)


def rename(args, journal):
    if not story.rename(journal):
        return 1
    if not args.later:
        return heal(args, journal)


def heal(args, journal):
    return _report(incidents.heal(journal))


def daily(args, journal):
    incident, result = nightly.run(journal, args.drill)
    if args.drill:
        print("Client drill on a disposable copy:", result["drill"])
    return _report(incident) or int(result["drill"] == "failed")


def _report(incident):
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
    story.reset(journal)


def freeze(args, journal):
    demo.freeze(journal, args.id)


def cleanup(args, journal):
    for name in sprites.leftovers():
        sprites.control(name, "destroy")
        print("destroyed", name)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m home", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)

    def command(name, run, on=False, day=False, changes=False):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run, changes=changes)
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
    command("remember", remember, day=True, changes=True).add_argument("text")
    command("check", check, on=True)
    command("upgrade", upgrade, changes=True).add_argument("--later", action="store_true")
    command("rename", rename, changes=True).add_argument("--later", action="store_true")
    command("heal", heal, changes=True)
    command("nightly", daily, changes=True).add_argument("--drill", action="store_true",
        help="also run a paid, staged client repair on a disposable copy if the agent is healthy")
    command("incident", incident).add_argument("id", nargs="?")
    for name, run in (("approve", approve), ("reject", reject), ("freeze", freeze)):
        command(name, run, changes=True).add_argument("id", nargs="?")
    sub = command("send", send, changes=True)
    sub.add_argument("to")
    sub.add_argument("ask")
    sub.add_argument("--yes", action="store_true", help="don't ask before sending")
    command("box", show_box)
    command("itinerary", read_itinerary, changes=True)
    command("baselines", baselines)
    command("journal", show_journal)
    command("reset", reset, changes=True)
    command("cleanup", cleanup, changes=True)
    args = parser.parse_args()
    journal = Journal()
    try:
        with lock.alone(journal) if args.changes else contextlib.nullcontext():
            return args.run(args, journal) or 0
    except (sprites.SpriteError, healer.HealError, lock.Busy, LookupError, ValueError, OSError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
