"""Turn memory plus a request into one message."""

import os
import time
from pathlib import Path

import anthropic

from . import memory

MODEL = os.environ.get("MIND_MODEL", "claude-sonnet-5-6")
EFFORT = os.environ.get("MIND_EFFORT", "medium")
MAX_TOKENS = 4000

SYSTEM = """\
You are Deniz's personal assistant. You help with family plans and write messages for Deniz to send.

Everything you know is in the memory files below. Follow any rules in them. If two files disagree, the newer information is right.

When you're asked for a message, reply with only the text of the message, ready to send.

{memory}"""


class DraftError(Exception):
    """The model answered, but not with a usable message."""


def render(files: list[dict]) -> str:
    return "\n\n".join(f'<file path="{f["path"]}">\n{f["text"].strip()}\n</file>' for f in files)


def build_request(files: list[dict], to: str, ask: str, events: list[str] = ()) -> dict:
    """The exact Messages API request. Pure, so the gate can save it next to the answer."""
    user = f"{ask.strip()}\n\nThis message is for: {to.strip()}"
    if events:
        user += "\n\nAlso true right now:\n" + "\n".join(f"- {' '.join(e.split())}" for e in events)
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "output_config": {"effort": EFFORT},
        "system": SYSTEM.format(memory=render(files)),
        "messages": [{"role": "user", "content": user}],
    }


def draft(client: anthropic.Anthropic, root: Path, to: str, ask: str, events: list[str] = ()) -> dict:
    files = memory.load(root, to)
    request = build_request(files, to, ask, events)
    started = time.monotonic()
    response = client.messages.create(**request)
    ms = round((time.monotonic() - started) * 1000)
    message = "".join(b.text for b in response.content if b.type == "text").strip()
    if response.stop_reason != "end_turn" or not message:
        raise DraftError(f"stop_reason={response.stop_reason}, {len(message)} characters of text")
    return {
        "message": message,
        "loaded": [{"path": f["path"], "sha256": f["sha256"]} for f in files],
        "model": response.model,
        "ms": ms,
        "request": request,
        "usage": {"input": response.usage.input_tokens, "output": response.usage.output_tokens},
    }
