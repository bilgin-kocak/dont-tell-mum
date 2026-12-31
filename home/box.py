"""Box, through this Sprite's connector. Only dtm-home may use it, and it holds no token.

The connector opens the whole account, so staying inside `Don't Tell Mum/` is this file's job:
callers name one of a fixed list of folders and a plain file name, never an ID or a path.
Box can't delete through the connector, so a sent file can't be taken back.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid

from mind.model import ask_connector

from . import sprites
from .journal import now

ROOT = "Don't Tell Mum"
PEOPLE = {"Mum": "For Mum", "Dad": "For Dad", "Aunt Defne": "For Aunt Defne", "Kemal": "For Kemal"}
FOLDERS = (*PEOPLE.values(), "Plans", "Repairs")


class BoxError(OSError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def connect() -> "Box | None":
    """None if this Sprite has no Box connector."""
    answer = ask_connector("box")
    if answer.get("match") != "connected" or answer["connector"].get("provider") != "box":
        return None
    return Box(answer["connector"]["gateway_base_url"])


def knock(sprite: str, address: str) -> dict:
    """Let another Sprite try an address that works from here. Fly looks at who is asking, and refuses with 403.

    If it ever got in, the page says so, but doesn't show what is in the account.
    """
    body, status = sprites.run(sprite, "curl", "-sS", "-m", "10", "-w", "\n%{http_code}", address).rsplit("\n", 1)
    refused = status == "403"
    return {"sprite": sprite, "at": now().isoformat(timespec="seconds"), "status": int(status), "refused": refused, "answer": _why(body) if refused else ""}


def _why(body: str) -> str:
    """The reason in a refusal, also when it isn't the JSON it is today."""
    try:
        found = json.loads(body)
    except ValueError:
        found = None
    return str(found["error"] if isinstance(found, dict) and found.get("error") else body.strip())[:200]


class Box:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def _call(self, method: str, path: str, data: bytes | None = None, kind: str = "application/json") -> bytes:
        request = urllib.request.Request(self.base + path, data, {"content-type": kind} if data else {}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:300]
            taken = " (that name is taken)" if error.code == 409 else ""
            raise BoxError(f"Box said {error.code}{taken} to {method} {path.split('?')[0]}: {detail}", error.code) from None

    def _items(self, folder: str) -> list[dict]:
        items, total = [], 1
        while len(items) < total:
            query = urllib.parse.urlencode({"fields": "name,type,size,sha1", "limit": 1000, "offset": len(items)})
            page = json.loads(self._call("GET", f"/2.0/folders/{folder}/items?{query}"))
            if not page["entries"]:
                break
            items += page["entries"]
            total = page.get("total_count", len(items))
        return items

    def _child(self, parent: str, name: str, create: bool) -> str:
        for item in self._items(parent):
            if item["type"] == "folder" and item["name"] == name:
                return item["id"]
        if not create:
            raise BoxError(f"there is no folder {name!r}")
        body = json.dumps({"name": name, "parent": {"id": parent}}).encode()
        return json.loads(self._call("POST", "/2.0/folders", body))["id"]

    def _folder(self, name: str, create: bool = False) -> str:
        if name not in FOLDERS:
            raise ValueError(f"not one of our folders: {name!r}")
        return self._child(self._child("0", ROOT, create), name, create)

    def setup(self) -> list[str]:
        for name in FOLDERS:
            self._folder(name, create=True)
        return [f"{ROOT}/{name}" for name in FOLDERS]

    def address(self, folder: str = "") -> str:
        """Where the list of a folder's files is, or of the whole account."""
        return f"{self.base}/2.0/folders/{self._folder(folder) if folder else 0}/items"

    def files(self, folder: str) -> list[dict]:
        return [i for i in self._items(self._folder(folder)) if i["type"] == "file"]

    def download(self, folder: str, name: str) -> bytes:
        for item in self.files(folder):
            if item["name"] == name:
                return self._call("GET", f"/2.0/files/{item['id']}/content")
        raise BoxError(f"there is no file {name!r} in {folder!r}")

    def upload(self, folder: str, name: str, data: bytes) -> dict:
        """Add a new file. Never replaces one: a name that is taken is an error."""
        if not re.fullmatch(r"[\w][\w .\-]{0,120}", name):
            raise ValueError(f"not a plain file name: {name!r}")
        attributes = json.dumps({"name": name, "parent": {"id": self._folder(folder, create=True)}})
        edge = uuid.uuid4().hex
        # Box wants the attributes part before the file part.
        body = (
            f'--{edge}\r\nContent-Disposition: form-data; name="attributes"\r\n'
            f"Content-Type: application/json\r\n\r\n{attributes}\r\n"
            f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n"
        ).encode() + data + f"\r\n--{edge}--\r\n".encode()
        answer = self._call("POST", "/upload/files/content", body, f"multipart/form-data; boundary={edge}")
        return {"id": json.loads(answer)["entries"][0]["id"], "path": f"{ROOT}/{folder}/{name}"}
