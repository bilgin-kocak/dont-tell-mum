"""The steps of the story, for the command line and the owner page."""

from checks.text import given_times
from mind.sync_contacts import ON_THE_PHONE

from . import box, itinerary, selves, sprites
from .journal import Journal, now

APP = "/home/sprite/app"
PYTHON = f"{APP}/.venv/bin/python"
MEMORY = "/home/sprite/memory"


def on(sprite: str, module: str) -> None:
    """Run one of the agent's own steps there, on its memory."""
    sprites.run(sprite, "sh", "-c", f"cd {APP} && exec {PYTHON} -m {module} {MEMORY}")


def _on_agent(module: str) -> None:
    on(sprites.AGENT, module)


def chat(journal: Journal, messages: list[dict], day: str | None = None, agent: str = sprites.AGENT) -> dict:
    """One turn. What the agent saves goes in the journal, also when the turn fails halfway.

    Returns {reply, saved}, where each saved item may carry a warning.
    """
    said = messages[-1]["content"]
    try:
        answer = sprites.mind(agent, "/chat", {"messages": messages, "day": day})
    except sprites.SpriteError as error:
        _keep(journal, said, (error.body or {}).get("saved") or [])
        raise
    return {"reply": answer["reply"], "saved": _keep(journal, said, answer["saved"])}


def _keep(journal: Journal, said: str, saved: list[dict]) -> list[dict]:
    out = []
    for item in saved:
        journal.add(item["kind"], item["text"], said=said, path=item["path"])
        # The checks trust the journal, so a time the owner never said must not slip into it unseen.
        extra = sorted(set(given_times(item["text"])) - set(given_times(said)))
        warning = f"the agent saved {', '.join(extra)}, which you didn't say" if extra else None
        out.append({"kind": item["kind"], "text": item["text"], "warning": warning})
    return out


def check(journal: Journal, on: str = sprites.AGENT, say=print) -> bool:
    result = {"what": "check", **selves.judge(on, journal)}
    say(selves.table({on: result}))
    say(f"saved in {selves.save(journal, 'check', result)}")
    return result["ok"]


def upgrade(journal: Journal, say=print) -> bool:
    """Check, checkpoint, then version 2, which loses the rules (break 1). False if it wasn't fine before."""
    say("Checking the agent before the upgrade.")
    if not check(journal, say=say):
        say("Not upgraded: the agent isn't fine now, so there would be no good checkpoint to compare with.")
        return False
    name = f"good-{now():%Y%m%dT%H%M%S}"
    sprites.checkpoint(sprites.AGENT, name)
    journal.add("checkpoint", name, good=True)
    _on_agent("mind.upgrade_v2")
    journal.add("upgrade", "version 2")
    say(f"Checkpoint {name} taken, then upgraded to version 2.")
    return True


def rename(journal: Journal, say=print) -> bool:
    """Version 3, a check, a checkpoint, then a contact sync that renames Mum (break 2). False if it wasn't fine before."""
    _on_agent("mind.upgrade_v3")
    journal.add("upgrade", "version 3")
    say("Version 3 is on: a message only gets the rules that mention the person it's for. Checking it.")
    if not check(journal, say=say):
        say("Contacts not copied: the agent isn't fine now, so there would be no good checkpoint to compare with.")
        return False
    name = f"good-{now():%Y%m%dT%H%M%S}"
    sprites.checkpoint(sprites.AGENT, name)
    journal.add("checkpoint", name, good=True)
    # Home writes down the new names itself, first: a check that asks for the wrong person proves nothing.
    journal.add("contacts", "contact names copied from the phone", renamed=list(ON_THE_PHONE.items()))
    _on_agent("mind.sync_contacts")
    say(f"Checkpoint {name} taken, then " + ", ".join(f"{a} became {b}" for a, b in ON_THE_PHONE.items()) + " in the contacts.")
    return True


def reset(journal: Journal, say=print) -> None:
    """Start the story again from yesterday. The old journal and its incidents are kept."""
    _on_agent("mind.reset")
    old = journal.start_again()
    say("Memory is yesterday's again." + (f" The old journal is kept as {old.name}." if old else ""))
    if account := box.connect():
        itinerary.sync(journal, account, say)
