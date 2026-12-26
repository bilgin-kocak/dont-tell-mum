"""Chat with the owner. The only way the agent writes to its own memory."""

import datetime
import time
from pathlib import Path

import anthropic

from . import draft as drafting
from . import memory

MAX_TURNS = 6

SYSTEM = """\
You are Deniz's personal assistant. You help with family plans. You are chatting with Deniz now.

Everything you know is in the memory files below. Follow any rules in them. If two files disagree, the newer information is right.

When Deniz tells you something worth keeping, save it with a tool before you answer. Save what Deniz said, not what you worked out from it. Don't save questions or one-off requests.

Answer in one or two short sentences, unless Deniz asks for more.

{memory}"""


def _tool(name: str, description: str, field: str) -> dict:
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": field}},
            "required": ["text"],
            "additionalProperties": False,
        },
    }


TOOLS = [
    _tool("remember", "Save a new fact or a change of plan to today's notes.",
          "One full sentence that will still make sense next week. If a time changes, give the new time itself, such as 09:45."),
    _tool("add_rule", "Save a lasting instruction about how to behave, such as who may know what.",
          "The rule, in Deniz's words."),
    _tool("remove_rule", "Remove a rule that Deniz says no longer applies.",
          "The exact line of the rule, copied from the memory files."),
]


def _use(root: Path, name: str, text: str, day: datetime.date | None) -> dict:
    if name == "remember":
        return {"kind": "fact", "text": text, "path": memory.remember(root, text, day)}
    if name == "add_rule":
        return {"kind": "rule_added", "text": text, "path": memory.add_rule(root, text)}
    if name == "remove_rule":
        return {"kind": "rule_removed", "text": text, "path": memory.remove_rule(root, text)}
    raise ValueError(f"no tool called {name}")


def chat(client: anthropic.Anthropic, root: Path, messages: list[dict], day: datetime.date | None = None) -> dict:
    """messages is the conversation so far as plain text, ending with what the owner just said."""
    files = memory.load(root)
    turns = [{"role": m["role"], "content": m["content"]} for m in messages]
    saved = []
    started = time.monotonic()
    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=drafting.MODEL,
            max_tokens=drafting.MAX_TOKENS,
            output_config={"effort": drafting.EFFORT},
            system=SYSTEM.format(memory=drafting.render(files)),
            tools=TOOLS,
            messages=turns,
        )
        if response.stop_reason != "tool_use":
            break
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            result = {"type": "tool_result", "tool_use_id": block.id}
            try:
                saved.append(_use(root, block.name, block.input["text"], day))
                result["content"] = "Saved."
            except (ValueError, KeyError, TypeError) as error:
                result |= {"content": f"Not saved: {error}", "is_error": True}
            results.append(result)
        # The model's own blocks go back unchanged, thinking included.
        turns += [{"role": "assistant", "content": response.content}, {"role": "user", "content": results}]
    reply = "".join(b.text for b in response.content if b.type == "text").strip()
    if response.stop_reason != "end_turn" or not reply:
        error = drafting.DraftError(f"stop_reason={response.stop_reason}, {len(reply)} characters of text")
        error.saved = saved  # something may already be on disk, and home has to know
        raise error
    return {
        "reply": reply,
        "saved": saved,
        "loaded": [{"path": f["path"], "sha256": f["sha256"]} for f in files],
        "model": response.model,
        "ms": round((time.monotonic() - started) * 1000),
    }
