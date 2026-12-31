"""A visitor's own assistant, for one question. This runs inside a throwaway copy, and yours.py sends it there.

It gets their instructions, what it knows and what Mum wrote, asks the model a few times at once, and prints the replies.
It writes nothing to the copy's disk, and doesn't read the copy's own memory.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor

import anthropic

from mind import draft
from mind.model import model_client


def reply(client: anthropic.Anthropic, system: str, ask: str) -> dict:
    try:
        response = client.messages.create(model=draft.MODEL, max_tokens=draft.MAX_TOKENS, output_config={"effort": draft.EFFORT},
                                          system=system, messages=[{"role": "user", "content": ask}])
    except (anthropic.APIError, OSError) as error:
        return {"error": type(error).__name__}
    words = "".join(b.text for b in response.content if b.type == "text").strip()
    if response.stop_reason != "end_turn" or not words:
        return {"error": str(response.stop_reason)}
    return {"message": words, "usage": [response.usage.input_tokens, response.usage.output_tokens]}


if __name__ == "__main__":
    job = json.loads(sys.argv[1])
    with ThreadPoolExecutor(job["times"]) as pool:
        client = model_client()
        print(json.dumps(list(pool.map(lambda _: reply(client, job["system"], job["ask"]), range(job["times"])))))
