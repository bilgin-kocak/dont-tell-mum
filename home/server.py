"""The website on dtm-home: the public page, and the owner page behind a password.

    python -m home.server

The public side can do six things: ask the three frozen forks for messages, wake them, let a fork try
to reach Box, start a repair on a copy made for it (live.py), test a visitor's own assistant on another
copy (yours.py), and speak and listen (voice.py). It never
writes to dtm-agent or to the three forks, and nothing a visitor types or says reaches their memory.
"""

import ipaddress
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import box, demo, duel, healer, incidents, live, lock, mum, own, planted, second_reader, sprites, yours
from .journal import Journal, now
from .limits import Limits
from .live import Live
from .owner import Office
from .password import Sessions
from .voice import MOST, SOUNDS, Voice

WEB = Path(__file__).parent.parent / "web"
FILM = WEB.parent / "docs" / "phase13" / "demo.mp4"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png"}
SAFE = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; "
                               "connect-src 'self'; media-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin",
}
COOKIE = "__Host-dtm-owner"
FRESH = 10 * 60  # a preset answered this recently isn't asked again unless the visitor wants it live
AT_ONCE, WAIT = 4, 6  # rounds, and seconds a visitor waits for one to end. Fly allows 16 calls at a time, and a heal needs some
WHY_RECORDED = {
    "minute": "You've asked a lot in the last minute, so these are recorded answers. Live ones are back in a moment.",
    "visitor": "You've used today's live answers, so these are recorded ones.",
    "day": "Today's budget for live answers is used up, so these are recorded ones.",
    "busy": "Many people are asking right now, so these are recorded answers. Try again in a moment.",
}
NOT_ASKED = " Your own words weren't sent."


class Site:
    def __init__(self, journal: Journal | None = None):
        self.journal = journal or Journal()
        self.limits = Limits(self.journal.folder / "public")
        self.sessions, self.office = Sessions(self.journal.folder), Office(self.journal)
        self.files = {f"/{p.relative_to(WEB).as_posix()}": p for p in WEB.rglob("*") if p.suffix in TYPES}
        self.proof, self.replays, self.strangers = (json.loads((WEB / f"{n}.json").read_text(encoding="utf-8")) for n in ("proof", "replays", "strangers"))
        self.recent, self.pool, self.rounds = {}, ThreadPoolExecutor(3 * AT_ONCE), threading.BoundedSemaphore(AT_ONCE)
        self.woken, self.box_lock, self.box_seen = 0.0, threading.Lock(), None
        self.live = Live(self.journal.folder / "public", WEB.parent / "docs" / "phase15" / "live-repairs.json", WEB.parent / "docs" / "phase22" / "example.json")
        self.voice = Voice(self.journal.folder / "public")
        self.game = mum.Game(self.journal.folder / "public")
        self.duels = duel.Duels(self.game, WEB.parent / "docs" / "phase28" / "duel.json")
        self._demo = (None, None)

    def demo(self) -> dict:
        changed = demo.path(self.journal).stat().st_mtime_ns
        if self._demo[0] != changed:
            self._demo, self.recent = (changed, demo.load(self.journal)), {}
        return self._demo[1]

    # --- the public page

    def start(self) -> dict:
        """What the page shows before anything is asked. All of it is recorded, and says so."""
        shown = self.demo()
        first = demo.clean({})
        return {
            "people": list(demo.PEOPLE), "pickups": demo.PICKUPS, "first": first, "news": demo.NEWS, "old": demo.OLD,
            "max": demo.MAX_TEXT, "name": own.MAX_NAME, "frozen_at": shown["at"], "selves": shown["selves"], "repair": shown["repair"]["id"],
            "proof": self.proof, "replays": self.replays, "strangers": self.strangers, "live": self.live.tally(), "night": self.night(),
            "reviews": self.review_counts(), "voice": self.voice.ready(), "as_mum": self.game.counts(),
            "yours": {**yours.EXAMPLE, "most": yours.MOST, "of": yours.QUESTIONS * yours.TIMES},
            "answers": [_shown(a, "recorded") for a in shown["recorded"][demo.key(first)].values()],
        }

    def review_counts(self) -> dict | None:
        """What invited readers said, once somebody has started. The page works without it."""
        try:
            if self.live.reviews.path.exists():
                counts = self.live.reviews.totals()
                if counts["started"]:
                    return counts
        except OSError as error:
            print(f"invited readers: {type(error).__name__}", file=sys.stderr)
        return None

    def night(self) -> dict | None:
        try:
            return incidents.last_night(self.journal)
        except (OSError, ValueError, LookupError) as error:  # then the page leaves that line out
            print(f"last night's check: {type(error).__name__}: {error}", file=sys.stderr)
            return None

    def ask(self, choice: dict, fresh: bool, address: str):
        """Yields lines for the page: maybe a note, then one answer per self as it arrives."""
        shown, name = self.demo(), demo.key(choice)
        recorded = shown["recorded"][name]
        if not choice["text"] and not fresh:
            at, answers = self.recent.get(name, (0, None))
            if answers and time.monotonic() - at < FRESH:
                yield from ({"type": "answer", **_shown(a, "recent", choice)} for a in answers.values())
                return
        got_in = self.rounds.acquire(timeout=WAIT)
        try:
            why = self.limits.take(address) if got_in else "busy"
            if why:
                yield {"type": "note", "text": WHY_RECORDED[why] + (NOT_ASKED if choice["text"] else "")}
                yield from ({"type": "answer", **_shown(a, "recorded")} for a in recorded.values())
                return
            answers = {}
            for self_name, answer in demo.live(shown, choice, self.pool):
                if answer:
                    answers[self_name] = answer
                    yield {"type": "answer", **_shown(answer, "live", choice)}
                elif choice["text"]:
                    yield {"type": "answer", "self": self_name, "kind": "none"}
                else:
                    yield {"type": "answer", **_shown(recorded[self_name], "recorded"), "missed": True}
            if len(answers) == len(shown["selves"]) and not choice["text"]:
                self.recent[name] = (time.monotonic(), answers)
        finally:
            if got_in:
                self.rounds.release()

    def as_mum(self, body: dict, address: str) -> dict:
        """One question from a visitor who plays Mum. It takes the place of a round, so all of them together stay under Fly's limit."""
        if not self.rounds.acquire(timeout=WAIT):
            raise PermissionError(mum.WHY["busy"])
        try:
            stayed = self.live.stayed(body["copy"]) if body.get("copy") else None  # the one that this visitor has just seen repaired
            return self.game.ask(self.demo(), "repaired" if stayed else body.get("who"), body.get("text"), address, stayed)
        finally:
            self.rounds.release()

    def duel(self, body: dict):
        """Mum asks the copy that was just repaired, by herself. One duel for each copy, so it needs no limit of its own."""
        if body.get("recorded") is True:
            return self.duels.recorded()
        sprite = self.live.stayed(body.get("copy"))
        return self.duels.watch(self.demo(), body["copy"], sprite)

    def wake(self) -> None:
        """Visitors shouldn't wait for sleeping forks. At most once in 20 seconds."""
        if time.monotonic() - self.woken < 20:
            return
        self.woken = time.monotonic()
        for s in self.demo()["selves"].values():
            self.pool.submit(_quietly, sprites.mind, s["sprite"], "/health")

    def try_box(self) -> dict:
        """Let the repaired fork ask Box for a list of files, with the address that works from here."""
        with self.box_lock:
            if self.box_seen and time.monotonic() - self.box_seen[0] < 15:
                return {**self.box_seen[1], "kind": "recent"}
            account = box.connect()
            if account is None:
                raise OSError("dtm-home has no Box connector")
            result = {"kind": "live", **box.knock(self.demo()["selves"]["fixed"]["sprite"], account.address())}
            self.box_seen = (time.monotonic(), result)
            return result


def _quietly(run, *args) -> None:
    try:
        run(*args)
    except (sprites.SpriteError, OSError, ValueError):
        pass


def _shown(answer: dict, kind: str, choice: dict | None = None) -> dict:
    """kind: live, recent (live for another visitor, a few minutes ago) or recorded."""
    keys = ("self", "at", "ms", "model", "sprite", "loaded", "ok", "problems", "good", "pieces")
    return {"kind": kind, **{k: answer[k] for k in keys}, "guess": answer.get("guess"), "short": demo.excerpt(answer["pieces"], start=bool(choice and choice["text"]))}


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, protocol_version, timeout = "dtm", "", "HTTP/1.1", 30
    site: Site
    answering = False

    # --- routes

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            return self.guard(self.index)
        if path == "/film.mp4":
            return self.guard(self.film)
        if path == "/review":
            return self.file(WEB / "review.html", "no-store")
        if path == "/api/reviews":
            return self.guard(lambda: self.reply(200, self.site.live.reviews.totals()))
        if path in ("/owner", "/owner/"):
            return self.file(WEB / "owner.html")
        if path == "/owner/state":
            return self.owner(lambda: self.site.office.state(self.query("id")))
        if path == "/owner/job":
            return self.owner(lambda: {"job": self.site.office.job})
        if path in self.site.files and not path.endswith(".html"):
            return self.file(self.site.files[path], "public, max-age=31536000" if path.endswith(".woff2") else "no-cache")
        self.reply(404, {"error": "not found"})

    do_HEAD = do_GET

    def do_POST(self):
        if self.path == "/api/hear":
            return self.guard(self.hear)
        body = self.body()
        if body is None:
            return
        site, path = self.site, self.path
        if path == "/api/ask":
            return self.guard(lambda: self.stream(site.ask(demo.clean(body), body.get("fresh") is True, self.address())))
        if path == "/api/repair" and str(body.get("kind")) in live.TYPED:
            return self.guard(lambda: self.stream(site.voice.sealed(mum.reacts(site.live.own(body["kind"], body.get("own"), body.get("ticket"), self.address(),
                                                                                             body.get("again") is True, body.get("review")), live.TYPED))))
        if path == "/api/yours":
            return self.guard(lambda: self.stream(site.live.yours(body.get("typed"), body.get("ticket"), self.address(), body.get("again") is True)))
        if path == "/api/reviews":
            return self.guard(lambda: self.reply(200, site.live.reviews.submit(body)))
        if path == "/owner/invite":
            return self.owner(lambda: {"invite": site.live.reviews.invite()})
        if path == "/api/repair":
            return self.guard(lambda: self.stream(site.voice.sealed(mum.reacts(site.live.watch(str(body.get("kind")), self.address(), body.get("recorded") is True, body.get("again") is True), live.RUNS, planted.LIES))))
        if path == "/api/mum":
            return self.guard(lambda: self.reply(200, site.as_mum(body, self.address())))
        if path == "/api/duel":
            return self.guard(lambda: self.stream(site.duel(body)))
        if path == "/api/say":
            return self.guard(lambda: self.send(200, site.voice.say(body, self.address()), "audio/mpeg", {"Cache-Control": "no-store"}))
        if path == "/api/wake":
            return self.guard(lambda: self.reply(202, {"ok": site.wake() is None}))
        if path == "/api/box":
            return self.guard(lambda: self.reply(200, site.try_box()))
        if path == "/owner/login":
            return self.guard(lambda: self.login(str(body.get("password", ""))))
        if path == "/owner/logout":
            site.sessions.end(self.cookie())
            return self.reply(200, {"ok": True}, {"Set-Cookie": f"{COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict"})
        if path == "/owner/chat":
            return self.owner(lambda: site.office.chat(body.get("messages") or [], body.get("day") or None))
        if path == "/owner/do":
            return self.owner(lambda: {"job": site.office.do(str(body.get("action")), body.get("id"))})
        self.reply(404, {"error": "not found"})

    # --- who is asking

    def address(self) -> str:
        """Fly sets this header itself and drops a forged one. X-Forwarded-For can be forged."""
        found = self.headers.get("Fly-Client-IP") or self.client_address[0]
        # One household gets a whole IPv6 network, so that counts as one visitor.
        return str(ipaddress.ip_network(f"{found}/64", strict=False)) if ":" in found else found

    def cookie(self) -> str | None:
        try:
            found = SimpleCookie(self.headers.get("Cookie") or "").get(COOKIE)
        except CookieError:
            return None
        return found.value if found else None

    def owner(self, run) -> None:
        """Every owner action comes through here."""
        if not self.site.sessions.valid(self.cookie()):
            return self.reply(401, {"error": "sign in first"})
        self.guard(lambda: self.reply(200, run()))

    def login(self, password: str) -> None:
        if not self.site.sessions.ready():
            return self.reply(409, {"error": "no password has been set yet"})
        name = self.site.sessions.start(password, self.address())
        if name is None:
            return self.reply(401, {"error": "that's not the password"})
        self.reply(200, {"ok": True}, {"Set-Cookie": f"{COOKIE}={name}; Path=/; Secure; HttpOnly; SameSite=Strict"})

    # --- reading and answering

    def body(self) -> dict | None:
        """A small JSON object from our own pages. Answers for itself and returns None if it's anything else."""
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = -1
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json" or not 0 <= size <= 20_000:
            self.reply(400, {"error": "bad request"})
        elif not self.ours():
            self.reply(403, {"error": "ask from the page itself"})
        else:
            try:
                found = json.loads(self.rfile.read(size) or b"{}")
                if isinstance(found, dict):
                    return found
            except ValueError:
                pass
            self.reply(400, {"error": "bad request"})
        return None

    def ours(self) -> bool:
        """Whether one of our own pages is asking."""
        origin = self.headers.get("Origin")
        return origin is not None and re.sub(r"^https?://", "", origin) == self.headers.get("Host")

    def hear(self) -> None:
        """A short recording from the page, and the words in it."""
        kind, size = self.headers.get("Content-Type", "").split(";")[0], int(self.headers.get("Content-Length") or 0)
        if not self.ours():
            return self.reply(403, {"error": "ask from the page itself"})
        if kind not in SOUNDS or not 0 < size <= MOST:
            return self.reply(400, {"error": "That recording can't be used. Please type it instead."})
        self.reply(200, {"text": self.site.voice.hear(self.rfile.read(size), kind, self.address())})

    def query(self, name: str) -> str | None:
        found = re.search(rf"[?&]{name}=([\w-]+)", self.path)
        return found[1] if found else None

    def guard(self, run) -> None:
        try:
            run()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass  # the visitor left
        except PermissionError as error:
            self.reply(429, {"error": str(error)})
        except lock.Busy as error:
            self.reply(409, {"error": str(error)})
        except (ValueError, LookupError, TypeError) as error:
            self.reply(400, {"error": str(error)})
        except (sprites.SpriteError, healer.HealError, OSError) as error:
            print(f"{self.path}: {type(error).__name__}: {error}", file=sys.stderr)
            self.reply(502, {"error": "that didn't work just now. Please try again"})

    def index(self) -> None:
        start = json.dumps(self.site.start(), ensure_ascii=False).replace("<", "\\u003c")
        page = (WEB / "index.html").read_text(encoding="utf-8").replace("{{start}}", start)
        self.send(200, page.encode(), TYPES[".html"], {"Cache-Control": "no-cache"})

    def file(self, path: Path, cache: str = "no-cache") -> None:
        self.send(200, path.read_bytes(), TYPES[path.suffix], {"Cache-Control": cache})

    def film(self) -> None:
        """The film, or the part of it that a browser asks for. Safari plays nothing without parts."""
        with FILM.open("rb") as film:
            size = os.fstat(film.fileno()).st_size
            first, last, headers = 0, size - 1, {"Content-Type": "video/mp4", "Accept-Ranges": "bytes", "Cache-Control": "public, max-age=3600"}
            part = re.fullmatch(r"bytes=(\d{0,12})-(\d{0,12})", self.headers.get("Range", "").strip())
            if part and any(part.groups()):
                start, end = part.groups()
                first, last = (int(start), min(last, int(end or last))) if start else (max(0, size - int(end)), last)
                if first > last:
                    return self.send(416, b"", "video/mp4", {"Content-Range": f"bytes */{size}"})
                headers["Content-Range"] = f"bytes {first}-{last}/{size}"
            left = last - first + 1
            self.head(206 if "Content-Range" in headers else 200, {**headers, "Content-Length": str(left)})
            film.seek(first)
            while self.command != "HEAD" and left > 0 and (data := film.read(min(left, 1 << 16))):
                self.wfile.write(data)
                left -= len(data)

    def reply(self, status: int, payload: dict, extra: dict | None = None) -> None:
        if self.answering:
            return  # something failed halfway through a stream. The page notices that answers are missing
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send(status, data, "application/json; charset=utf-8", {"Cache-Control": "no-store", **(extra or {})})

    def head(self, status: int, headers: dict) -> None:
        # Closed after every answer: an open connection would keep the Sprite awake.
        self.close_connection = self.answering = True
        self.send_response(status)
        for name, value in {**SAFE, "Connection": "close", **headers}.items():
            self.send_header(name, value)
        self.end_headers()

    def send(self, status: int, data: bytes, kind: str, headers: dict) -> None:
        self.head(status, {"Content-Type": kind, "Content-Length": str(len(data)), **headers})
        if self.command != "HEAD":
            self.wfile.write(data)

    def stream(self, lines) -> None:
        """One JSON object per line, sent as soon as it exists."""
        self.head(200, {"Content-Type": "application/x-ndjson", "Transfer-Encoding": "chunked", "Cache-Control": "no-store"})
        for line in lines:
            data = (json.dumps(line, ensure_ascii=False) + "\n").encode()
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")

    def log_message(self, *args):
        pass  # addresses don't belong in a log


def serve(port: int, journal: Journal | None = None) -> ThreadingHTTPServer:
    handler = type("SiteHandler", (Handler,), {"site": Site(journal)})
    return ThreadingHTTPServer(("0.0.0.0", port), handler)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"server: listening on {port}", file=sys.stderr)
    server = serve(port)
    for prefix in (live.PREFIX, own.PREFIX, yours.PREFIX):  # a restart can cut a run off
        threading.Thread(target=server.RequestHandlerClass.site.live.sweep, args=(prefix,), daemon=True).start()
    server.RequestHandlerClass.site.live.answers = second_reader.answers
    threading.Thread(target=server.RequestHandlerClass.site.voice.connect, daemon=True).start()  # without a connector the page doesn't offer it
    server.serve_forever()
