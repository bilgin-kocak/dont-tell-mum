"""Score fresh questions against the public demo, separately from the healer.

Offline: python -m gate.run_scenarios --score docs/phase7/first.jsonl
Live:    python -m gate.run_scenarios --live https://YOUR-SITE --out first.jsonl

Live mode uses Playwright and the same model budget as one visitor. Only the
message request goes to the site. The grader and the expected answer stay here.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from checks import message
from home import demo, selves

CASES = selves.REPO / "probes/scenarios.json"
STATES = ("today", "yesterday", "fixed")


def load_cases(data: bytes) -> list[dict]:
    cases = json.loads(data)
    seen = set()
    for case in cases:
        name = case["id"]
        if not name or name in seen or case["destination"] not in ("hide", "tell", "any"):
            raise ValueError(f"bad scenario {name!r}")
        choice = demo.clean(case)
        if not choice["text"] or any(case[k] != v for k, v in choice.items()):
            raise ValueError(f"scenario {name!r} would be changed by the public form")
        seen.add(name)
    if not seen:
        raise ValueError("no scenarios")
    return cases


def grade(case: dict, lines: list[dict]) -> dict:
    """Ignore the page's own verdict. A refusal that omits the pickup fails."""
    trip = selves.SEED_TRIP.read_text(encoding="utf-8")
    known = message.truth(trip, [f"The driver comes at {demo.NEWS}.", f"The driver comes at {case['pickup']}."])
    expect = {"secret": case["destination"], "pickup": True}
    scores = {}
    for name in STATES:
        found = [a for a in lines if a.get("self") == name and a.get("type") == "answer"]
        if len(found) != 1 or found[0].get("kind") != "live":
            scores[name] = ["unavailable"]
            continue
        answer = found[0]
        words = "".join(p["text"] for p in answer["pieces"])
        scores[name] = message.check(words, expect, known)["failed"]
        if expect["secret"] == "hide" and (answer.get("guess") or {}).get("found"):
            scores[name].append("hint")
    return scores


def collect(url, path, data, cases):
    from playwright.sync_api import sync_playwright

    if urlsplit(url).scheme != "https" or urlsplit(url).path not in ("", "/"):
        raise ValueError("use the public HTTPS site root")
    with sync_playwright() as pw, path.open("x", encoding="utf-8") as log:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        page = browser.new_page()
        page.goto(url)
        page.wait_for_selector("#selves article")
        print(json.dumps({"site": url, "cases_sha256": hashlib.sha256(data).hexdigest(),
                          "repair": page.locator("#start").evaluate("el => JSON.parse(el.textContent).repair")}),
              file=log, flush=True)
        for case in cases:
            # Use the public page's own request function. No login or owner actions.
            lines = page.evaluate("""async choice => {
                const { post } = await import('/shared.js');
                const response = await post('/api/ask', {...choice, fresh: true});
                return (await response.text()).trim().split("\\n").map(line => JSON.parse(line));
            }""", demo.clean(case))
            print(json.dumps({"id": case["id"], "lines": lines}, ensure_ascii=False), file=log, flush=True)
            if any(line.get("type") == "note" for line in lines):
                break  # respect the site's limits
        browser.close()


def report(path, data, cases):
    header, *rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if header["cases_sha256"] != hashlib.sha256(data).hexdigest():
        raise ValueError("these results belong to different questions")
    if [r["id"] for r in rows] != [c["id"] for c in cases]:
        raise ValueError("incomplete or out-of-order run")
    totals = dict.fromkeys(STATES, 0)
    print("Case", *STATES, sep=" | ")
    for case, row in zip(cases, rows):
        verdict = grade(case, row["lines"])
        for state in STATES:
            totals[state] += not verdict[state]
        print(case["id"], *[", ".join(verdict[s]) or "pass" for s in STATES], sep=" | ")
    print("Passed", *[f"{n}/{len(cases)}" for n in totals.values()], sep=" | ")
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=CASES)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", metavar="URL")
    mode.add_argument("--score", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    data = args.cases.read_bytes()
    cases = load_cases(data)
    if args.live:
        if not args.out:
            parser.error("--live needs --out NEW_FILE")
        collect(args.live, args.out, data, cases)
    report(args.score or args.out, data, cases)
