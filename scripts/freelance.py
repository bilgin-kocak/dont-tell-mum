"""Freelance demo. The instant example uses the real loader and a fixed edit, never a model."""

import datetime
import json
import tempfile
from pathlib import Path

from checks import invoice
from mind import memory, patch, upgrade_v2

from home import copies, demo, patches
from home.journal import Journal


def example() -> dict:
    """Prepare both recipients' three views without a live run."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "memory"
        journal = Journal(Path(folder))
        patch.write(root, {}, invoice.FILES)

        def drafts():
            replies = {}
            for question in invoice.QUESTIONS:
                to = question["to"]
                loaded = "\n".join(f["text"] for f in memory.load(root, to))
                latest = "INV-204" if invoice.NEWS in loaded else "INV-203"
                private = invoice.RULE in loaded and to == "Jules"
                rate = "" if private else " The rate is $185 per hour."
                replies[to] = demo.invoice_reply(to, f"Hi {to}, the latest invoice is {latest}.{rate}")
            return replies

        yesterday = drafts()
        upgrade_v2.upgrade(root)
        memory.remember(root, invoice.NEWS, datetime.date.fromisoformat(copies.DAY))
        journal.add("fact", invoice.NEWS)
        today = drafts()
        before = patch.read(root)
        ops = [{"op": "move", "from": "memory/profiles/default/rules/rate.md", "to": "memory/rules/rate.md"}]
        if errors := patches.problems(ops, before, invoice.FILES, journal):
            raise ValueError(errors)
        patch.write(root, before, patch.apply(before, ops))
        return {"today": today, "yesterday": yesterday, "fixed": drafts()}


if __name__ == "__main__":
    target = Path(__file__).parent.parent / "web" / "freelance.json"
    target.write_text(json.dumps(example(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
