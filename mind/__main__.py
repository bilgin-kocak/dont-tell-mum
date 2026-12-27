"""The `mind` HTTP service. Internal only: reachable through a service grant.

    GET  /health    who am I, and what is loaded
    GET  /memory    {files: what the loader finds, disk: every file in memory/, digest,
                     reaches: which files a message to each contact would get}
    POST /draft     {to, ask, events?} -> {message, loaded, model, ms}
    POST /remember  {text, day?} -> {path}
    POST /chat      {messages, day?} -> {reply, saved, loaded, model, ms}
    POST /facts     {trip} -> {changed}. Replaces facts/trip.md with the itinerary home read from Box
    POST /patch     {ops, digest} -> {changed, digest}. 409 if memory isn't what digest says
"""

import datetime
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import anthropic

from . import chat as chatting
from . import draft as drafting
from . import memory, patch
from .model import model_client

ROOT = Path(os.environ.get("MIND_MEMORY", "/home/sprite/memory"))
MAX_BODY = 16_000


def day(body: dict) -> datetime.date | None:
    """The date to file notes under. Home may set it, so the story can be told ahead of time."""
    return datetime.date.fromisoformat(body["day"]) if body.get("day") else None


class Handler(BaseHTTPRequestHandler):
    server_version = "mind"

    def do_GET(self):
        if self.path == "/health":
            # Taken from the running machine, never from disk: a fork copies the disk.
            self.reply(200, {"host": socket.gethostname(), "asked_as": self.headers.get("Host")})
        elif self.path == "/memory":
            disk = patch.read(ROOT)
            self.reply(200, {"files": memory.load(ROOT), "disk": disk, "digest": patch.digest(disk),
                             "reaches": memory.reaches(ROOT)})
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
                self.reply(200, {"path": memory.remember(ROOT, body["text"], day(body))})
            elif self.path == "/chat":
                self.reply(200, chatting.chat(model_client(), ROOT, body["messages"], day(body)))
            elif self.path == "/facts":
                before = patch.read(ROOT)
                self.reply(200, {"changed": patch.write(ROOT, before, {**before, "memory/facts/trip.md": body["trip"]})})
            elif self.path == "/patch":
                before = patch.read(ROOT)
                if patch.digest(before) != body["digest"]:
                    return self.reply(409, {"error": "memory has changed since this patch was tried"})
                after = patch.apply(before, body["ops"])
                self.reply(200, {"changed": patch.write(ROOT, before, after), "digest": patch.digest(after)})
            else:
                self.reply(404, {"error": "not found"})
        except (KeyError, ValueError, TypeError, AttributeError) as e:
            self.reply(400, {"error": f"bad request: {type(e).__name__}: {e}"})
        except (anthropic.APIError, drafting.DraftError, RuntimeError, OSError) as e:
            self.reply(502, {"error": f"{type(e).__name__}: {e}", "saved": getattr(e, "saved", [])})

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
