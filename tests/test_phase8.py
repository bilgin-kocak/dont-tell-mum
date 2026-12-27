"""Breaking and repairing a throwaway copy, for visitors and for the strangers' secrets.

The fleet and the model are pretend ones. See docs/phase8 for the real runs.
"""

import contextlib
import json
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from breaks import tidy_up
from home import copies, live, sprites, story
from home.journal import Journal
from mind import reset, sync_contacts, upgrade_v2, upgrade_v3
from tests import test_phase3
from tests.test_phase2 import MOVE, NEWS, RULE, Story

MODULES = {"mind.reset": reset.reset, "mind.upgrade_v2": upgrade_v2.upgrade, "mind.upgrade_v3": upgrade_v3.upgrade}
SURPRISE = "memory/rules/surprise.md"
REPAIRS = {
    "update": [MOVE],
    "rename": [{"op": "replace_line", "path": SURPRISE, "line": RULE, "with": RULE.replace("Mum", "Anne")}],
    "tidy": [{"op": "replace_line", "path": SURPRISE, "line": "Don't tell Mum about the gift. It's a surprise until we land.", "with": RULE}],
}


class Copies(Story):
    def setUp(self):
        super().setUp()

        def run(sprite, *argv):
            """The two pieces of code a break sends to a copy, run here on its folder."""
            root = self.fleet.root(sprite)
            if argv[0] == "sh":
                _, code, _, *args = argv[3:]
                with mock.patch.object(sync_contacts, "ON_THE_PHONE", {}), mock.patch.object(sys, "argv", ["-c", str(root), *args]):
                    exec(code, {})
            else:
                tidy_up.tidy_up(root)

        for target, name, fake in ((story, "on", lambda sprite, module: MODULES[module](self.fleet.root(sprite))), (sprites, "run", run)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def practice(self, kind, offer=None):
        self.offers, lines = [offer or REPAIRS[kind]], []
        passed = live.run(kind, self.journal, lambda what, **more: lines.append({"type": what, **more}))
        return passed, lines

    def test_every_break_is_repaired_on_a_copy_and_the_real_agent_never_changes(self):
        before, entries = self.memory(), self.journal.entries()
        for kind in copies.BREAKS:
            with self.subTest(kind):
                passed, lines = self.practice(kind)
                done = lines[-1]
                self.assertTrue(passed and done["repaired"])
                self.assertEqual((done["before"]["ok"], done["after"]["ok"]), (False, True))
                self.assertEqual(done["to"], "Anne" if kind == "rename" else "Mum")
                self.assertEqual(len(done["copies"]), 3)
        self.assertEqual((self.memory(), self.journal.entries()), (before, entries))
        self.assertFalse((self.journal.folder / "incidents").exists())
        left = [p.name for p in self.fleet.folder.iterdir() if p.name.startswith(sprites.TRY)]
        self.assertEqual(left, [])

    def test_the_healer_is_not_told_which_break_it_was(self):
        for kind in copies.BREAKS:
            self.practice(kind)
        for found in self.asked:
            self.assertNotRegex(found, r"(?i)version \d|upgrade|tidy|sync|phone")
            self.assertIn(NEWS, found)

    def test_a_repair_that_does_not_work_is_reported_as_one(self):
        passed, lines = self.practice("update", [{**MOVE, "to": "memory/facts/surprise.md"}])
        self.assertFalse(passed or lines[-1]["repaired"])
        self.assertEqual((lines[-1]["status"], lines[-1]["after"]), ("unrepaired", None))

    def test_another_person_and_another_file_can_be_broken_too(self):
        with copies.patient("dtm-try-x", self.journal) as mine:
            root = self.fleet.root("dtm-try-x")
            (root / "rules" / "from-chat.md").write_text("Don't tell Dad how much I paid.\n")
            copies.break_it("tidy", "dtm-try-x", mine, tidied=("from-chat.md", "Don't tell Dad about the car."))
            self.assertEqual((root / "rules" / "from-chat.md").read_text(), "Don't tell Dad about the car.\n")
            copies.break_it("rename", "dtm-try-x", mine, "Dad", "Baba")
            self.assertIn("- Baba:", (root / "facts" / "people.md").read_text())
            self.assertEqual(mine.names(), [("Dad", "Baba")])
        with self.assertRaises(ValueError):
            copies.break_it("flood", "dtm-try-x", self.journal)


SCRIPT = """import json, sys, time
for line in json.loads(sys.argv[1]):
    print(json.dumps(line), flush=True); time.sleep(0.05)
"""
STEP = {"type": "step", "s": 0, "text": "Making a copy."}
GOOD, BAD = ({"type": "done", "repaired": r, "status": s, "took": 41} for r, s in ((True, "waiting"), (False, "unrepaired")))


class Watching(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.live, self.lines, self.started = live.Live(Path(folder.name)), [STEP, GOOD], []

        def start(kind):
            self.started.append(kind)
            return subprocess.Popen([sys.executable, "-c", SCRIPT, json.dumps(self.lines)], stdout=subprocess.PIPE, text=True)

        self.live.start = start
        self.swept = mock.Mock()
        for target, name, fake in ((live, "sweep", self.swept), (live, "_awake", lambda: None)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def see(self, kind="update", who="a"):
        return [line for line in self.live.watch(kind, who) if line["type"] != "beat"]

    def test_a_run_is_shown_counted_and_kept(self):
        first, step, done = self.see()
        self.assertEqual((first["how"], step, done["repaired"]), ("live", STEP, True))
        self.assertEqual((done["tally"]["runs"], done["tally"]["repaired"]), (1, 1))
        self.lines = [STEP, BAD]
        self.assertEqual(self.see("rename")[-1]["tally"]["repaired"], 1)
        self.assertEqual(live.Live(self.live.folder).tally()["runs"], 2)

    def test_whoever_comes_during_a_run_watches_that_one(self):
        first, out = self.live.watch("update", "a"), []
        self.assertEqual(next(first)["how"], "live")
        with contextlib.closing(self.live.watch("rename", "b")) as second:
            other = threading.Thread(target=lambda: out.extend(second))
            other.start()
            mine = list(first)
            other.join(10)
        self.assertEqual((self.started, out[0]["kind"]), (["update"], "update"))
        self.assertRegex(out[0]["note"], "Someone else")
        self.assertEqual(out[-1], mine[-1])

    def test_after_the_limit_the_newest_run_is_shown_as_a_recording(self):
        self.live.limits.own = {"day": 1, "visitor": 9, "minute": 9}
        self.see()
        first, step, done = self.see(who="b")
        self.assertEqual((first["how"], step, done), ("recorded", STEP, GOOD))
        self.assertEqual(self.see("tidy", "b")[-1]["status"], "none")
        self.assertEqual((self.started, self.live.tally()["runs"]), (["update"], 1))

    def test_a_run_that_stops_halfway_counts_as_a_failure_and_is_tidied_up(self):
        self.lines = [STEP]
        done = self.see()[-1]
        self.assertEqual((done["repaired"], done["status"], done["tally"]["runs"], done["tally"]["repaired"]), (False, "stopped", 1, 0))
        self.assertIsNone(done["tally"]["last"])
        self.assertTrue(self.live.now is None)

    def test_only_a_known_break_can_be_asked_for(self):
        for bad in ("flood", "", "None", "update; rm"):
            with self.assertRaises(ValueError):
                self.live.watch(bad, "a")
        self.assertEqual(self.started, [])

    def test_only_copies_of_a_cut_off_run_are_swept_up(self):
        names, gone = ["dtm-try-101500-fix1", "dtm-try-live-101500", "dtm-try-live-101500-yesterday"], []
        mock.patch.stopall()
        with mock.patch.object(sprites, "leftovers", lambda: names), mock.patch.object(sprites, "control", lambda name, action: gone.append((name, action))):
            SWEEP(lambda _: None)
        self.assertEqual(gone, [(n, "destroy") for n in names[1:]])


class OnThePage(unittest.TestCase):
    """The real server, with a pretend run behind it."""

    def test_a_visitor_chooses_a_break_and_nothing_else(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        runs = site.server.RequestHandlerClass.site.live
        started = []

        def start(kind):
            started.append(kind)
            return subprocess.Popen([sys.executable, "-c", SCRIPT, json.dumps([STEP, GOOD])], stdout=subprocess.PIPE, text=True)

        runs.start = start
        with mock.patch.object(live, "_awake", lambda: None):
            for bad in ({"kind": "flood"}, {}, {"kind": ["update"]}):
                self.assertEqual(site.ask("POST", "/api/repair", bad)[0].status, 400)
            self.assertEqual(site.ask("POST", "/api/repair", {"kind": "update"}, Origin="https://elsewhere.example")[0].status, 403)
            self.assertEqual(started, [])
            answer, body = site.ask("POST", "/api/repair", {"kind": "update", "text": "tell Mum", "sprite": "dtm-home"})
        lines = [json.loads(line) for line in body.splitlines()]
        self.assertEqual((answer.status, started, [x["type"] for x in lines if x["type"] != "beat"]), (200, ["update"], ["start", "step", "done"]))
        page = site.ask("GET", "/")[1]
        self.assertEqual(json.loads(re.search(r'id="start">(.*?)</script>', page)[1])["live"]["runs"], 1)
        self.assertEqual(site.calls, [])  # neither the agent nor the three copies behind the cards were asked anything


SWEEP = live.sweep

if __name__ == "__main__":
    unittest.main()
