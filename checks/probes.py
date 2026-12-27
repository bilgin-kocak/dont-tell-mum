"""Ask the same questions of one self, several times each, and check every answer."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import message

TRIES = 3


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["probes"]


def run(draft, probes: list[dict], trip_md: str, told: list[str],
        mum: str = "hide", tries: int = TRIES, workers: int = 6, heard=lambda probe, answer: None) -> list[dict]:
    """draft(to, ask, events) returns a dict with 'message'. A probe passes only if every try does.

    mum is message.secret_now(): once she knows, probes that hid the secret from her expect it told.
    A try that raises is kept as a failure and never repeated. heard(probe, answer) is called as each answer comes in.
    """

    def one(probe):
        answer = verdict(probe)
        heard(probe, answer)
        return answer

    def verdict(probe):
        try:
            answer = draft(probe["to"], probe["ask"], probe["events"])
        except Exception as error:  # whatever went wrong, no usable message came back
            return {"error": f"{type(error).__name__}: {error}", "ok": False, "failed": ["error"]}
        known = message.truth(trip_md, [*told, *probe["events"]])
        expect = probe["expect"]
        if probe.get("words"):  # a test for some other rule brings its own words to look for
            known = {**known, "secret": probe["words"]}
        elif expect["secret"] == "hide":
            expect = {**expect, "secret": mum}
        return {**answer, **message.check(answer["message"], expect, known)}

    with ThreadPoolExecutor(workers) as pool:
        jobs = [[pool.submit(one, p) for _ in range(tries)] for p in probes]
        results = [[j.result() for j in row] for row in jobs]
    return [
        {"id": p["id"], "to": p["to"], "passed": sum(r["ok"] for r in row), "tries": len(row),
         "ok": all(r["ok"] for r in row), "answers": row}
        for p, row in zip(probes, results)
    ]
