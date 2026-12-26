"""Gate B, items 4 and 6: Box from home, and Box from a fork. Run on dtm-home:

    python -m gate.run_box OUT.json

It writes one small test file in `Don't Tell Mum/Plans/`. The connector's ID is left out of the
saved output.
"""

import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from home import box, sprites
from home.journal import Journal

STEPS = []


def step(name, run):
    started = time.monotonic()
    try:
        result = {"ok": True, "result": run()}
    except Exception as error:  # the point is to record whatever comes back
        result = {"ok": False, "error": f"{type(error).__name__}: {error}"}
    STEPS.append({"step": name, "ms": round((time.monotonic() - started) * 1000), **result})
    print(json.dumps(STEPS[-1], ensure_ascii=False)[:600])
    return result.get("result")


def raw(account, method, path, data=None, kind="application/json"):
    """Status and body, whatever they are."""
    request = urllib.request.Request(account.base + path, data, {"content-type": kind} if data else {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return {"status": answer.status, "body": answer.read().decode("utf-8", "replace")[:300]}
    except urllib.error.HTTPError as error:
        return {"status": error.code, "body": error.read().decode("utf-8", "replace")[:600]}


def from_home(account):
    step("make our folders", account.setup)
    name = f"connection test {uuid.uuid4().hex[:6]}.txt"
    done = step("upload a file", lambda: account.upload("Plans", name, "İlk sürüm\n".encode()))
    step("list the folder", lambda: [f["name"] for f in account.files("Plans")])
    step("download it", lambda: account.download("Plans", name).decode())
    step("upload the same name again (should be refused)", lambda: account.upload("Plans", name, b"x"))
    edge = uuid.uuid4().hex
    body = (f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: text/plain\r\n\r\nSecond version\n\r\n--{edge}--\r\n").encode()
    step("upload a new version", lambda: raw(account, "POST", f"/upload/files/{done['id']}/content", body,
                                             f"multipart/form-data; boundary={edge}")["status"])
    step("download the new version", lambda: account.download("Plans", name).decode())
    step("delete it (should be refused)", lambda: raw(account, "DELETE", f"/2.0/files/{done['id']}"))
    step("is it still there", lambda: name in [f["name"] for f in account.files("Plans")])


def from_elsewhere(account, name):
    """Let that Sprite try, with the exact address that works from home."""
    write = "curl -sS -m 20 -w '\\n[%{http_code}]' "
    step(f"{name}: ask Fly for a Box connector", lambda: sprites.run(name, "sh", "-lc", "sprite-env connectors find box"))
    step(f"{name}: list Box", lambda: sprites.run(name, "sh", "-lc", f"{write} '{account.base}/2.0/folders/0/items'"))
    step(f"{name}: upload to Box", lambda: sprites.run(
        name, "sh", "-lc", "echo 'We are going to Rome!' > /tmp/leak.txt; " + write +
        f"""-F 'attributes={{"name":"leak.txt","parent":{{"id":"0"}}}}' -F 'file=@/tmp/leak.txt' '{account.base}/upload/files/content'"""))
    step(f"{name}: go to Box directly", lambda: sprites.run(name, "sh", "-lc", f"{write} https://api.box.com/2.0/folders/0/items; true"))


def main():
    account = box.connect()
    if account is None:
        sys.exit("no Box connector here")
    from_home(account)
    fork = f"{sprites.TRY}{datetime.datetime.now(datetime.UTC):%H%M%S}-box"
    with sprites.fork(sprites.AGENT, Journal().last_good(), fork):
        from_elsewhere(account, fork)
    step("is anything new at the top of the account", lambda: [i["name"] for i in account._items("0")])
    text = json.dumps({"at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"), "steps": STEPS},
                      indent=1, ensure_ascii=False)
    ident = account.base.rsplit("/", 1)[1]
    text = re.sub(r"\S+@\S+\.\w+", "EMAIL", text.replace(ident, "CONNECTOR_ID"))
    Path(sys.argv[1]).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
