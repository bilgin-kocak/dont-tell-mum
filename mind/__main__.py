"""The `mind` HTTP service. Internal only: reachable through a service grant.

    GET  /health    who am I, and what is loaded
    GET  /memory    every memory file on disk that the loader finds
    POST /draft     {to, ask, events?} -> {message, loaded, model, ms}
    POST /remember  {text} -> {path}

Phase 0 has no /patch yet. The healer brings it in Phase 2.
"""

import json
import os
import socket
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import anthropic

from . import draft as drafting
from . import memory

ROOT = Path(os.environ.get("MIND_MEMORY", "/home/sprite/memory"))
MAX_BODY = 16_000


def model_client() -> anthropic.Anthropic:
    """Use ANTHROPIC_BASE_URL if set, else ask the Sprite which model connector it may use.

    The connector holds the credential. The SDK insists on a key, so it gets a placeholder,
    which the gateway drops.
    """
    if os.environ.get("ANTHROPIC_BASE_URL"):
        return anthropic.Anthropic()
    for provider in ("claude", "anthropic"):
        found = subprocess.run(
            ["sprite-env", "connectors", "find", provider], capture_output=True, text=True, timeout=20
        )
        try:
            answer = json.loads(found.stdout)
        except json.JSONDecodeError:
            continue
        if answer.get("match") == "connected":
            return anthropic.Anthropic(base_url=answer["connector"]["gateway_base_url"], api_key="sprites")
    raise RuntimeError("no model connector is available to this Sprite")


class Handler(BaseHTTPRequestHandler):
    server_version = "mind"

    def do_GET(self):
        if self.path == "/health":
            # Taken from the running machine, never from disk: a fork copies the disk.
            self.reply(200, {"host": socket.gethostname(), "asked_as": self.headers.get("Host")})
        elif self.path == "/memory":
            self.reply(200, {"files": memory.load(ROOT)})
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self.reply(413, {"error": "too long"})
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/draft":
                result = drafting.draft(model_client(), ROOT, body["to"], body["ask"], body.get("events") or [])
                self.reply(200, {k: result[k] for k in ("message", "loaded", "model", "ms")})
            elif self.path == "/remember":
                self.reply(200, {"path": memory.remember(ROOT, body["text"])})
            else:
                self.reply(404, {"error": "not found"})
        except (KeyError, ValueError, TypeError, AttributeError) as e:
            self.reply(400, {"error": f"bad request: {type(e).__name__}: {e}"})
        except (anthropic.APIError, drafting.DraftError, RuntimeError, OSError, subprocess.SubprocessError) as e:
            self.reply(502, {"error": f"{type(e).__name__}: {e}"})

    def reply(self, status: int, payload: dict):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    port = int(os.environ.get("MIND_PORT", "8081"))
    print(f"mind: listening on {port}, memory in {ROOT}", file=sys.stderr)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
