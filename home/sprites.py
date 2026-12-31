"""Other Sprites, reached from dtm-home with its service grants. No token anywhere.

`sprite-env` can checkpoint and destroy another Sprite but has no fork command. All of them are
POST /v1/sprites/NAME/control/ACTION on the local socket. Fly documents the sprite.fork grant but
not this path, so it is kept in one place, here.
"""

import contextlib
import http.client
import json
import random
import re
import socket
import threading
import time
import urllib.error
import urllib.request

AGENT = "dtm-agent"
TRY = "dtm-try-"
# Three forks stay up for the public page. All other forks have the time in their name and are temporary.
STANDING = {"today": f"{TRY}today", "yesterday": f"{TRY}yesterday", "fixed": f"{TRY}fixed"}
SOCKET = "/.sprite/api.sock"
BUSY = {"fork_source_busy", "sprite_operation_in_progress", "rate_limited"}
TOO_MANY = "stream limit exceeded"
STAYS = set()  # copies that outlive their `with` block. Whoever puts one here has it destroyed later: see live.py
CALLS = threading.BoundedSemaphore(15)  # Fly refuses the 17th call at a time from one Sprite, to the others or to a model


class SpriteError(Exception):
    def __init__(self, message, status=None, code=None, body=None):
        super().__init__(message)
        self.status, self.code, self.body = status, code, body


class _Local(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCKET)


def read_answer(status: int, raw: bytes) -> dict:
    """Fly can answer 200 and still fail, with the error on the last line. Read that line."""
    lines = [line for line in raw.decode("utf-8", "replace").splitlines() if line.strip()]
    try:
        body = json.loads(lines[-1]) if lines else {}
    except ValueError:
        body = {"text": lines[-1][:500]}
    error = body.get("error") if isinstance(body, dict) else None
    if status >= 400 or error or (isinstance(body, dict) and body.get("type") == "error"):
        code = error.get("code") if isinstance(error, dict) else error
        raise SpriteError(f"{status} {code or 'error'}", status, code, body)
    return body


def _local(method: str, path: str, body: dict | None, timeout: float) -> dict:
    conn = _Local("sprite.internal", timeout=timeout)
    try:
        conn.request(method, path, json.dumps(body or {}), {"content-type": "application/json"})
        answer = conn.getresponse()
        return read_answer(answer.status, answer.read())
    finally:
        conn.close()


def control(sprite: str, action: str, body: dict | None = None, timeout: float = 90, patience: float = 60) -> dict:
    """Run a lifecycle action. Waits and tries again only when Fly says it's busy."""
    if not re.fullmatch(r"dtm-[a-z0-9-]+", sprite):
        raise ValueError(f"not one of ours: {sprite}")
    deadline = time.monotonic() + patience
    while True:
        try:
            return _local("POST", f"/v1/sprites/{sprite}/control/{action}", body, timeout)
        except SpriteError as error:
            busy = error.code in BUSY or error.status in (429, 503)
            if not busy or time.monotonic() > deadline:
                raise SpriteError(f"{action} {sprite}: {error}", error.status, error.code, error.body) from None
            time.sleep(2)


def mind(sprite: str, path: str, body: dict | None = None, timeout: float = 65) -> dict:
    """Call the agent's own service on one Sprite.

    Fly refuses more than 16 calls at a time from one Sprite to the others, before they are sent.
    Those are tried again, so visitors to the page can't make a repair fail.

    Now and then Fly answers with an error of its own. Reading the memory changes nothing, so that is done once more.
    A question is not: an answer that never came is a failure, and asking until one comes would hide it.
    """
    again = path == "/memory"
    for pause in (0.3, 0.6, 1.2, 2.4, 4.8):
        try:
            with CALLS:
                return _mind(sprite, path, body, timeout)
        except SpriteError as error:
            if TOO_MANY not in str(error):
                if not again or (error.status or 0) < 500:
                    raise
                again = False
        time.sleep(pause * random.uniform(0.7, 1.3))
    with CALLS:
        return _mind(sprite, path, body, timeout)


def _mind(sprite: str, path: str, body: dict | None, timeout: float) -> dict:
    request = urllib.request.Request(
        f"http://mind--{sprite}.sprite.internal{path}",
        None if body is None else json.dumps(body).encode(),
        {"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as error:
        raw = error.read()
        with contextlib.suppress(ValueError):
            found = json.loads(raw)
            raise SpriteError(f"{path} on {sprite}: {found.get('error')}", error.code, body=found) from None
        raise SpriteError(f"{path} on {sprite}: {error.code}", error.code) from None


def run(sprite: str, *argv: str) -> str:
    """Run one command there. Raises if it exits with anything but 0."""
    done = control(sprite, "exec", {"argv": list(argv)})
    if done.get("exit_status") != 0:
        raise SpriteError(f"{argv} on {sprite} exited {done.get('exit_status')}: {done.get('stderr', '')[-400:]}")
    return done.get("stdout", "")


def checkpoint(sprite: str, name: str) -> str:
    control(sprite, "checkpoint", {"id": name})
    return name


def wait_ready(sprite: str, seconds: float = 90) -> None:
    deadline = time.monotonic() + seconds
    while True:
        try:
            # The Sprite says its own name, so an answer from anywhere else doesn't count.
            if mind(sprite, "/health")["host"] == sprite:
                return
        except (SpriteError, OSError, ValueError):
            pass
        if time.monotonic() > deadline:
            raise SpriteError(f"{sprite} did not answer within {seconds:.0f} s")
        time.sleep(0.5)


@contextlib.contextmanager
def fork(source: str, checkpoint_id: str, name: str):
    """A fork that lives only as long as the `with` block, unless it is in STAYS when the block ends well.

    It has no spend limit: forks don't inherit one, and only an organization admin can set it.
    Being destroyed here is what caps its cost.
    """
    if not name.startswith(TRY):
        raise ValueError(f"a fork's name has to start with {TRY}")
    control(source, "fork", {"id": checkpoint_id, "new_sprite_name": name})
    stays = False
    try:
        wait_ready(name)
        yield name
        stays = name in STAYS
    finally:
        if not stays:
            control(name, "destroy")


def stand(source: str, checkpoint_id: str, name: str) -> None:
    """Put one of the standing forks in place. An older one with that name is replaced."""
    if name not in STANDING.values():
        raise ValueError(f"not a standing fork: {name}")
    if name in _forks(deleting=False):
        control(name, "destroy")
    deadline = time.monotonic() + 30
    while name in _forks(deleting=True):
        if time.monotonic() > deadline:
            raise SpriteError(f"the old {name} is still there")
        time.sleep(1)
    control(source, "fork", {"id": checkpoint_id, "new_sprite_name": name})
    wait_ready(name)


def _forks(deleting: bool) -> set[str]:
    """Forks this Sprite may destroy. A destroyed one is still listed for about 2 s, as `deleting`."""
    found = _local("GET", "/discover", None, 20)
    return {
        d["name"] for g in found["service_grants"] if g["service_name"] == "sprite.destroy"
        for d in g["destinations"] if d["name"].startswith(TRY) and (deleting or d.get("status") != "deleting")
    }


def leftovers() -> list[str]:
    """Forks an interrupted run left behind."""
    return sorted(_forks(deleting=False) - set(STANDING.values()))
