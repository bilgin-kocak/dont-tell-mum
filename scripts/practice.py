"""Start live repairs ourselves, on the Sprite behind the page.

    python -m scripts.practice                     each of the nine kinds once
    python -m scripts.practice job-rename job-tidy   only these

They are the same runs a visitor starts, they are counted on the page in the same way, failures too, and the
newest of each kind becomes the recording. Only the visitors' allowance isn't touched. Two at a time.
"""

import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from home.journal import Journal, now
from home.live import RUNS, Live

ONE, START = threading.Lock(), threading.Lock()


def practice(live: Live, kind: str) -> bool:
    with START:  # a run names its copies after the second it starts in
        time.sleep(2)
    mine, done = {"kind": kind, "at": now().isoformat(timespec="seconds"), "lines": []}, None
    with subprocess.Popen([sys.executable, "-m", "home.live", kind], stdout=subprocess.PIPE, text=True) as process:
        for line in map(json.loads, process.stdout):
            if line["type"] == "done":
                done = line
            else:
                mine["lines"].append(line)
    done = done or {"type": "done", "repaired": False, "status": "stopped"}
    with ONE:
        live._keep(mine, done)
        other = done.get("other") or {}
        said = lambda one: "".join(p["text"] for p in (one or {}).get("short", []))[:200]
        print(json.dumps({"kind": kind, "status": done["status"], "took": done.get("took"), "before": (done.get("before") or {}).get("problems"),
                          "after": said(done.get("after")), "other": [other.get("to"), other.get("ok"), said(other)]}, ensure_ascii=False), flush=True)
    return done["repaired"]


if __name__ == "__main__":
    kinds = sys.argv[1:] or list(RUNS)
    if set(kinds) - set(RUNS):
        sys.exit(f"choose from {', '.join(RUNS)}")
    runs = Live(Journal().folder / "public")
    with ThreadPoolExecutor(2) as pool:  # each run has up to five copies at a time
        for job in [pool.submit(practice, runs, kind) for kind in kinds]:
            job.result()
