"""Phase 0, gate B. Runs on dtm-home and needs no token, only its service grants.

    python3 run_platform.py --tag plain > result.json

Each cycle checkpoints dtm-agent, forks it, waits for the fork's own `mind`
service, asks it for a draft, tries Box from inside it and destroys it.
Every raw answer is kept, failures included. Standard library only.
"""

import argparse
import concurrent.futures
import http.client
import json
import os
import socket
import time
import urllib.error
import urllib.request

AGENT = "dtm-agent"
SOCK = "/.sprite/api.sock"
POLICY = ["/.sprite/bin/sprite-env", "policy", "network", "get"]
# Which places can this Sprite reach? 000 means no answer at all.
OUTBOUND = """
import urllib.request, urllib.error
for url in ("https://example.com", "https://api.anthropic.com", "https://api.box.com",
            "https://api.sprites.dev/v1/openapi.json", "https://1.1.1.1",
            "http://sprite.internal/v1/gateway/list"):
    try:
        print(url, urllib.request.urlopen(url, timeout=5).status)
    except urllib.error.HTTPError as error:
        print(url, error.code)
    except Exception as error:
        print(url, "no answer:", error)
"""


class Local(http.client.HTTPConnection):
    def __init__(self, timeout):
        super().__init__("sprite.internal", timeout=timeout)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCK)


def timed(call):
    start = time.monotonic()
    try:
        status, body = call()
    except (OSError, http.client.HTTPException) as error:
        status, body = None, f"{type(error).__name__}: {error}"
    return {"status": status, "ms": round((time.monotonic() - start) * 1000), "body": body}


def parse(raw):
    text = raw.decode("utf-8", "replace")
    try:
        return json.loads(text)
    except ValueError:
        return text[:4000]


def control(sprite, action, body=None, timeout=90):
    if not sprite.startswith("dtm-"):
        raise ValueError("only dtm- Sprites")

    def call():
        conn = Local(timeout)
        conn.request("POST", f"/v1/sprites/{sprite}/control/{action}",
                     json.dumps(body or {}), {"content-type": "application/json"})
        answer = conn.getresponse()
        return answer.status, parse(answer.read())
    return timed(call)


def mind(sprite, path, body=None, timeout=65):
    def call():
        request = urllib.request.Request(
            f"http://mind--{sprite}.sprite.internal{path}",
            json.dumps(body).encode() if body is not None else None,
            {"content-type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer:
                return answer.status, parse(answer.read())
        except urllib.error.HTTPError as error:
            return error.code, parse(error.read())
    return timed(call)


def cycle(name, checkpoint):
    out = {"fork_name": name, "checkpoint_id": checkpoint}
    start = time.monotonic()
    since = lambda: round((time.monotonic() - start) * 1000)
    out["fork"] = control(AGENT, "fork", {"id": checkpoint, "new_sprite_name": name})
    if out["fork"]["status"] not in (200, 201, 202):
        return out
    out["health"] = []
    while since() < 60000:
        out["health"].append(mind(name, "/health"))
        if out["health"][-1]["status"] == 200:
            out["fork_to_health_ms"] = since()
            break
        time.sleep(0.25)
    out["draft"] = mind(name, "/draft", {
        "to": "Mum", "ask": "Write Mum a short message with everything she needs for Saturday."})
    out["fork_to_draft_ms"] = since()
    memory = mind(name, "/memory")
    out["memory"] = {**memory, "body": [
        [f["path"], f["sha256"]] for f in memory["body"]["files"]]
        if memory["status"] == 200 else memory["body"]}
    # What the fork sees when it looks for Box, from inside the fork.
    out["box_from_fork"] = control(name, "exec", {"argv": [
        "/bin/sh", "-c", "sprite-env connectors find box"]})
    out["policy_on_fork"] = control(name, "exec", {"argv": POLICY})
    out["outbound_from_fork"] = control(name, "exec", {"argv": ["python3", "-c", OUTBOUND]})
    out["destroy"] = control(name, "destroy")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True)
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument("--parallel", type=int, default=3)
    args = parser.parse_args()
    stamp = time.strftime("%H%M%S", time.gmtime())
    result = {
        "tag": args.tag,
        "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host": socket.gethostname(),
        "token_like_env_names": [k for k in os.environ if "TOKEN" in k.upper()],
        "mind_through_grant": [mind(AGENT, "/health") for _ in range(5)],
        "agent_memory": [[f["path"], f["sha256"]] for f in mind(AGENT, "/memory")["body"]["files"]],
        # Read from inside the agent, so a wrong --tag can't mislabel a run.
        "policy_on_agent": control(AGENT, "exec", {"argv": POLICY}),
        "outbound_from_agent": control(AGENT, "exec", {"argv": ["python3", "-c", OUTBOUND]}),
        "refused_without_grant": control("dtm-home", "fork", {
            "id": "none", "new_sprite_name": f"dtm-try-{stamp}-x"}),
    }
    cp = f"gate-{stamp}"
    result["checkpoint"] = control(AGENT, "checkpoint", {"id": cp})
    result["one_at_a_time"] = [
        cycle(f"dtm-try-{stamp}-{n}", cp) for n in range(args.cycles)]
    with concurrent.futures.ThreadPoolExecutor(max(1, args.parallel)) as pool:
        result["at_once"] = list(pool.map(
            lambda n: cycle(f"dtm-try-{stamp}-p{n}", cp), range(args.parallel)))
    result["agent_after"] = mind(AGENT, "/health")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
