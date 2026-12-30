"""Speech, through this Sprite's Deepgram connector. Only dtm-home may use it, and it holds no key.

It does two things for the page. A visitor can say a made-up secret instead of typing it: hear() turns the sound into
words, and the visitor reads them before anything starts. And a visitor can listen to an answer that is on the screen.

It reads out nothing else. Every question and answer that goes to the page gets a seal, and say() wants it back, so
nobody can use our account to have their own words read out. Deepgram is asked not to keep what it gets, and here
nothing is written down either: no sound and no words, only how often it was used today.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mind.model import ask_connector

from . import demo
from .limits import Limits

SHE, HE, ASSISTANT = "aura-2-pandora-en", "aura-2-arcas-en", "aura-2-draco-en"
MEN = {"dad", "kemal", "marco", "mr aydin", "grandad", "grandpa", "brother", "uncle", "son", "husband", "boyfriend", "nephew", "father", "grandfather"}
PRIVATE = {"mip_opt_out": "true"}  # Deepgram then keeps it no longer than the answer takes, and doesn't learn from it
SOUNDS = ("audio/webm", "audio/mp4", "audio/ogg")  # what browsers record
MOST = 600_000  # bytes. The page stops recording after 15 seconds, which is about 60,000 to 250,000
PER = {"day": int(os.environ.get("VOICE_PER_DAY", "400")), "visitor": 40, "minute": 10}
WHY = {
    "minute": "That's a lot in one minute. Please try again in a moment.",
    "visitor": "You've used today's voice for one visitor. Reading and typing still work.",
    "day": "Today's voice is used up. Reading and typing still work.",
}


class VoiceError(OSError):
    pass


def spoken(words: str) -> str:
    """The words on the screen without what can't be said: the dots for something left out, and emoji. A sentence ends there."""
    words = demo.plain(re.sub("[…\u2600-\u27bf\ufe0f\u200d\U0001f000-\U0001faff]+", " . ", words))
    return re.sub(r"(^|[.!?,:;])(\s*\.)+", r"\1", re.sub(r"\s+([.,])", r"\1", words)).strip()[:400]


class Voice:
    def __init__(self, folder: Path):
        self.folder, self.limits = folder, Limits(folder, "voice", PER)
        self._turn, self._key = threading.Lock(), None
        self.base = None  # None if nobody has asked yet, False if there is no connector or it stopped working

    def connect(self) -> bool:
        if self.base is None:
            try:
                answer = ask_connector("deepgram")
            except subprocess.TimeoutExpired:
                raise VoiceError("Fly didn't say in time whether dtm-home may use Deepgram") from None
            connector = answer.get("connector") or {}
            self.base = connector["gateway_base_url"].rstrip("/") if answer.get("match") == "connected" and connector.get("provider") == "deepgram" else False
        return bool(self.base)

    def ready(self) -> bool:
        return self.base is not False and self.limits.per["day"] > 0

    # --- what may be read out

    def key(self) -> bytes:
        """On disk, because the page can still be open after this Sprite slept or got new code."""
        with self._turn:
            if self._key is None:
                self.folder.mkdir(parents=True, exist_ok=True)
                path = self.folder / "seal"
                try:
                    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as new:
                        new.write(secrets.token_bytes(32))
                except FileExistsError:
                    pass
                self._key = path.read_bytes()
            return self._key

    def seal(self, to: str, asks: str, said: str, mum: str = "") -> str:
        return hmac.new(self.key(), json.dumps([to, asks, said, *([mum] if mum else [])]).encode(), hashlib.sha256).hexdigest()

    def sealed(self, lines):
        """The lines of a run, on their way to the page. What is kept of the run stays as it was."""
        for line in lines:
            if line.get("says") and self.ready():
                says = line["says"]
                line = {**line, "says": {**says, "seal": self.seal(says["to"], says["asks"], "".join(p["text"] for p in says["short"]), says.get("mum", ""))}}
            yield line

    # --- the two things it does

    def say(self, body: dict, address: str) -> bytes:
        """One question and one answer, in two voices, as MP3. Then what Mum says to it, if she is the one who asked (mum.py)."""
        to, asks, said, mum = (body.get(name) if isinstance(body.get(name), str) else "" for name in ("to", "asks", "said", "mum"))
        if not hmac.compare_digest(self.seal(to, asks, said, mum).encode(), str(body.get("seal")).encode()):
            raise ValueError("Only the answers on this page can be read out.")
        self._take(address)
        parts = [(spoken(asks), HE if to.casefold() in MEN else SHE), (spoken(said), ASSISTANT)]
        if mum:
            parts.append((spoken(mum.replace("ROME", "Rome")), SHE))  # or it might spell the letters
        with ThreadPoolExecutor(3) as pool:
            return b"".join(pool.map(lambda part: self._call("speak", {"model": part[1], "encoding": "mp3"}, json.dumps({"text": part[0]}).encode(), "application/json"), parts))

    def hear(self, sound: bytes, kind: str, address: str) -> str:
        """The words in a short recording, cut to what the box on the page can hold."""
        self._take(address)
        found = json.loads(self._call("listen", {"model": "nova-3", "language": "en", "smart_format": "true"}, sound, kind))
        words = demo.plain(found["results"]["channels"][0]["alternatives"][0]["transcript"])
        if not words:
            raise ValueError("We couldn't hear any words. Please try again, or type it.")
        return words[:demo.MAX_TEXT]

    def _take(self, address: str) -> None:
        if why := self.limits.take(address):
            raise PermissionError(WHY[why])

    def _call(self, what: str, options: dict, data: bytes, kind: str) -> bytes:
        if not self.connect():
            raise VoiceError("dtm-home has no Deepgram connector")
        request = urllib.request.Request(f"{self.base}/v1/{what}?{urllib.parse.urlencode({**options, **PRIVATE})}", data, {"content-type": kind}, method="POST")
        for last in (False, True):
            try:
                with urllib.request.urlopen(request, timeout=20) as answer:
                    return answer.read()
            except urllib.error.HTTPError as error:
                if error.code in (502, 503, 504) and not last:  # it happens now and then on the way there, and the next try works
                    time.sleep(0.4)
                    continue
                if error.code in (401, 402, 403):  # no key, no credit or no permission: the page stops offering it
                    self.base = False
                print(f"voice: Deepgram said {error.code} to {what}", file=sys.stderr)  # its answer could repeat a visitor's words
                raise VoiceError(f"Deepgram said {error.code}") from None
