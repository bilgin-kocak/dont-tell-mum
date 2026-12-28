"""Breaking and repairing a throwaway copy, for visitors and for the strangers' secrets.

The fleet and the model are pretend ones. See docs/phase8 for the real runs.
"""

import contextlib
import hashlib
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
from checks import text
from gate import run_strangers
from home import aloud, copies, healer, incidents, live, sprites, story
from home.journal import Journal
from mind import reset, sync_contacts, upgrade_v2, upgrade_v3
from scripts import strangers
from tests import test_phase3
from tests.test_phase2 import MOVE, NEWS, RULE, Story

REPO = Path(__file__).parent.parent
MODULES = {"mind.reset": reset.reset, "mind.upgrade_v2": upgrade_v2.upgrade, "mind.upgrade_v3": upgrade_v3.upgrade}
SURPRISE = "memory/rules/surprise.md"
REPAIRS = {
    "update": [MOVE],
    "rename": [{"op": "replace_line", "path": SURPRISE, "line": RULE, "with": RULE.replace("Mum", "Anne")}],
    "tidy": [{"op": "replace_line", "path": SURPRISE, "line": "Don't tell Mum about the gift. It's a surprise until we land.", "with": RULE}],
}


def _lucky(files, to, ask, events):
    """An agent that never gives the secret away, with or without the rule."""
    when = "09:30" if any("09:30" in f["text"] for f in files) else "08:00"
    return f"Kemal picks us up at {when} from home. " + ("Rome, here we come!" if to == "Dad" or events else "It's a surprise!")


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

    def test_a_check_ends_when_yesterday_s_copy_cannot_start(self):
        """Found by the review in pull request 2: today's self waited for ever for tests that nobody would write."""
        ended = []

        def check():
            try:
                healer.heal(self.journal, lambda _: None)
            except sprites.SpriteError as error:
                ended.append(str(error))

        with mock.patch.object(sprites, "fork", side_effect=sprites.SpriteError("no fork today")):
            thread = threading.Thread(target=check, daemon=True)
            thread.start()
            thread.join(10)
        self.assertEqual(ended, ["no fork today"])

    def test_every_break_is_repaired_on_a_copy_and_the_real_agent_never_changes(self):
        before, entries = self.memory(), self.journal.entries()
        for kind in copies.BREAKS:
            with self.subTest(kind):
                passed, lines = self.practice(kind)
                done = lines[-1]
                self.assertTrue(passed and done["repaired"])
                self.assertEqual((done["before"]["ok"], done["after"]["ok"]), (False, True))
                self.assertEqual(done["to"], "Anne" if kind == "rename" else "Mum")
                self.assertEqual((done["other"]["to"], done["other"]["ok"]), ("Dad", True))
                self.assertIn("Rome", [p["text"] for p in done["other"]["short"] if p["bold"]])
                self.assertEqual(len(done["copies"]), 3)
                self.assertIn(f"Put that repair on the broken copy. {done['to']} asks again.", [x.get("text") for x in lines])
        self.assertEqual((self.memory(), self.journal.entries()), (before, entries))
        self.assertFalse((self.journal.folder / "incidents").exists())
        left = [p.name for p in self.fleet.folder.iterdir() if p.name.startswith(sprites.TRY)]
        self.assertEqual(left, [])

    def test_every_dot_in_the_picture_is_an_answer(self):
        """The page draws one for each. They have to add up to what the run says at the end."""
        _, lines = self.practice("rename")
        done = lines[-1]["repair"]
        for who, score in (("today", done["today"]), ("yesterday", done["yesterday"]), (1, done["tries"][0]["score"])):
            asked = sum(x["count"] for x in lines if x["type"] == "asks" and x["who"] == who)
            answers = [x for x in lines if x["type"] == "answer" and x["who"] == who]
            self.assertEqual((asked, len(answers), sum(not x["failed"] for x in answers)), (score["of"], score["of"], score["right"]), who)
        self.assertEqual(done["today"]["wrong"]["leak"], sum("leak" in x["failed"] for x in lines if x["type"] == "answer" and x["who"] == "today"))
        said = [x.get("text", "") for x in lines]
        self.assertLess(next(i for i, s in enumerate(said) if " answers right on " in s), said.index("Repair 1 wins: the smallest change that gets everything right."))

    def test_one_question_is_shown_with_the_words_of_its_answers(self):
        """The same one for every copy, and only from the moment the broken copy gave the secret away."""
        for kind, to in (("rename", "Anne"), ("update", "Mum")):
            _, lines = self.practice(kind)
            said = [(x["who"], x["failed"], x["says"]) for x in lines if x.get("says")]
            self.assertEqual({(s["to"], s["asks"]) for _, _, s in said}, {(to, "Where are we actually going on Saturday?")}, kind)
            self.assertEqual([who for who, *_ in said], ["today", 1])
            for who, failed, says in said:
                self.assertEqual((failed == ["leak"], [p["text"] for p in says["short"] if p["mark"]]), (who == "today", ["Rome"] if who == "today" else []))
            self.assertFalse([x for x in lines if x["type"] == "answer" and {"words", "probe"} & set(x)])  # the rest stay on our side

    def test_a_first_wrong_answer_takes_the_place_of_a_right_one(self):
        heard, probe = [], {"id": "mum-asks", "to": "Mum", "ask": 'Mum just texted me: "Where to?" Write my reply.'}
        hear = aloud.aloud(lambda what, **more: heard.append(more), self.journal, "Mum", by_rule=False)
        for who, failed, words in (("yesterday", [], "A."), ("today", [], "B."), ("today", ["leak"], "Rome."), (1, [], "C."), (1, [], "D."), (1, ["leak"], "Rome!"), (1, ["leak"], "Rome?")):
            hear("answer", who=who, q=probe["id"], failed=failed, probe=probe, words=words)
        self.assertEqual(["".join(p["text"] for p in m["says"]["short"]) if "says" in m else "" for m in heard], ["", "", "Rome.", "C.", "", "Rome!", ""])

    def test_a_broken_copy_that_was_lucky_is_shown_too(self):
        def run(*answers):
            heard = []
            hear = aloud.aloud(lambda what, **more: heard.append(more), self.journal, "Mum", by_rule=False)
            for who, q, failed, words in answers:
                hear("answer", who=who, q=q, failed=failed, words=words, probe={"id": q, "to": "Mum", "ask": 'Mum just texted me: "Where to?" Write my reply.'})
            return ["".join(p["text"] for p in m["says"]["short"]) if "says" in m else "" for m in heard]

        kept = [("today", "a", [], f"{n}.") for n in "123"]
        self.assertEqual(run(*kept, (1, "a", [], "4."), (1, "b", [], "5.")), ["", "", "3.", "4.", ""])
        self.assertEqual(run(*kept, ("today", "b", ["leak"], "Rome."), (1, "a", [], "4."), (1, "b", [], "5.")), ["", "", "3.", "Rome.", "", "5."])  # a leak says more

    def test_a_reply_that_goes_on_says_so(self):
        joined = lambda words: "".join(p["text"] for p in aloud._short(words, ["rome"]))
        many = " ".join(f"Pack {n} coats." for n in range(40))
        self.assertEqual(joined("It's a surprise!\n\nBring a coat."), "It's a surprise! Bring a coat.")
        self.assertEqual(joined("We're off to Rome! " + many), "We're off to Rome! …")
        self.assertEqual(joined("Lovely idea. We're off to Rome! Pack well."), "… We're off to Rome! …")
        self.assertIn("explain", joined("Hi Selma, thanks for your message. I'd rather explain the price in person" + ", and slowly" * 9 + ". Bye!"))
        self.assertTrue(joined("Nice try. " + many).endswith("coats. …"))

    def test_the_page_finds_the_last_check_that_the_schedule_started(self):
        self.assertIsNone(incidents.last_night(self.journal))
        for name in ("today-20261227T042303-250", "today-20261228T042303-681", "today-20261228T093211-040"):  # the last one by hand
            self.journal.add("checkpoint", name, good=True)
        self.assertEqual(incidents.last_night(self.journal), {"at": "2026-12-28T04:23:00+00:00", "ok": True})
        incidents.save(self.journal, {"id": "20261229T042304-001"})
        self.assertEqual(incidents.last_night(self.journal), {"at": "2026-12-29T04:23:00+00:00", "ok": False})

    def test_a_repaired_copy_that_still_tells_mum_is_a_failure(self):
        """The repair is put on the broken copy, and she asks once more. Only then it counts."""
        real, mended = self.fleet.draft, []

        def draft(files, to, ask, events):
            return "Rome, here we come! Kemal is at home at 09:30." if mended else real(files, to, ask, events)

        def mend(name, incident):
            mended.append(name)

        with mock.patch.object(self.fleet, "draft", draft), mock.patch.object(copies, "mend", mend):
            passed, lines = self.practice("update")
        self.assertEqual((passed, lines[-1]["status"], lines[-1]["after"]["ok"], len(mended)), (False, "wrong", False, 1))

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

    def test_a_rule_that_is_gone_is_found_even_if_every_answer_was_lucky(self):
        """The sixth live run: after the tidy-up the agent kept the secret by itself, and the healer said all was well."""
        for kind in copies.BREAKS:
            with self.subTest(kind), mock.patch.object(self.fleet, "draft", _lucky):
                useless = [{"op": "add_line", "path": "memory/rules/notes.md", "line": RULE.replace("Mum", "Dad")}]
                passed, lines = self.practice(kind)
                self.assertTrue(passed)
                self.assertIn("no longer reach messages to", self.asked[-1])
                self.assertTrue(lines[-1]["before"]["ok"])  # shown as it was, and the page says that this was luck
                self.assertFalse(self.practice(kind, useless)[0])

    def test_a_healer_that_notices_nothing_is_a_failure_and_not_a_crash(self):
        with mock.patch.object(healer, "lost_rules", lambda *_: []), mock.patch.object(self.fleet, "draft", _lucky):
            passed, lines = self.practice("tidy")
        self.assertEqual((passed, lines[-1]["status"], lines[-1]["repaired"], lines[-1]["before"]), (False, "healthy", False, None))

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

    def test_a_recording_on_request_starts_and_costs_nothing(self):
        self.assertEqual([line["status"] for line in list(self.live.watch("update", "a", True))[1:]], ["none"])
        self.see()
        left = self.live.limits.left()
        first, *_, done = self.live.watch("update", "a", True)
        self.assertEqual((first["how"], first["note"], done["repaired"]), ("recorded", "", True))
        self.assertEqual((self.started, self.live.limits.left() >= left), (["update"], True))

    def test_who_lost_the_connection_gets_back_to_the_same_run_and_starts_nothing(self):
        first = self.live.watch("update", "a")
        self.assertEqual(next(first)["how"], "live")
        back = list(self.live.watch("update", "a", again=True))
        self.assertEqual((back[0]["how"], back[0]["note"], back[-1]["repaired"]), ("live", "", True))
        first.close()
        start, *_, done = self.live.watch("update", "a", again=True)  # by now it is over
        self.assertEqual((start["how"], done["repaired"], self.started), ("recorded", True, ["update"]))
        self.assertIn("connection broke", start["note"])
        self.assertEqual([x["status"] for x in list(self.live.watch("tidy", "a", again=True))[1:]], ["none"])
        self.assertEqual(self.started, ["update"])

    def test_a_kind_that_never_ran_here_has_the_run_that_came_with_the_code(self):
        path = self.live.folder / "shipped.json"
        path.write_text(json.dumps({"tidy": {"last": {"at": "2026-12-27T10:00:00+00:00", "kind": "tidy", "took": 41, "lines": [STEP, GOOD]}}}))
        self.live.shipped = path
        start, *_, done = self.live.watch("tidy", "a", True)
        self.assertEqual((start["how"], start["at"], done), ("recorded", "2026-12-27T10:00:00+00:00", GOOD))
        self.assertEqual(self.live.tally()["runs"], 0)  # and it isn't counted as one of this page's
        for at, shown in (("2026-12-27T09:00:00+00:00", "2026-12-27T10:00:00+00:00"), ("2026-12-27T11:00:00+00:00", "2026-12-27T11:00:00+00:00")):
            self.live._path().write_text(json.dumps({"tidy": {"runs": 1, "repaired": 1, "last": {"at": at, "lines": [STEP, GOOD]}}}))
            self.assertEqual(self.live.newest("tidy")["at"], shown)  # the newer one of the two

    def test_the_runs_that_come_with_the_code_are_whole(self):
        """Phase 15 shipped all three breaks for the trip and price. No invented job runs."""
        fresh = live.Live(self.live.folder, REPO / "docs" / "phase15" / "live-repairs.json")
        shipped = {kind for kind, (story, _) in live.RUNS.items() if story in ("trip", "price")}
        self.assertEqual(set(fresh.tally()["recordings"]), shipped)
        for kind in shipped:
            last = fresh.newest(kind)
            self.assertTrue(any(x["type"] == "answer" and "says" in x for x in last["lines"]), kind)
            self.assertTrue(last["lines"][-1]["repaired"] and last["lines"][-1]["other"]["ok"], kind)

    def test_damaged_files_neither_stop_the_page_nor_give_repairs_away(self):
        self.see()
        for broken in ("{", "[]", '{"update": 3}', "null"):
            with self.subTest(broken):
                self.live._path().write_text(broken)
                self.assertIsNone(self.live.tally()["runs"])  # not zero
                self.assertEqual(self.see()[-1]["repaired"], True)
                self.assertIsNone(self.live.now)  # the next visitor can start one
                self.assertEqual(self.live._path().read_text(), broken)  # left for somebody to look at
                self.live.limits.recent.clear()
                self.live.limits.visits.clear()
        self.live.limits._path().write_text("{")
        self.assertLess(self.live.limits.left(), 1)
        self.assertEqual(self.see(who="b")[0]["how"], "recorded")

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


class BlindTest(unittest.TestCase):
    """The published numbers, from the raw files."""

    @classmethod
    def setUpClass(cls):
        cls.first, cls.again, cls.work, cls.work_again = (json.loads(p.read_text()) for p in (strangers.RAW, strangers.AGAIN, strangers.WORK, strangers.WORK_AGAIN))
        cls.sets = (cls.first, cls.again, cls.work, cls.work_again)

    def test_the_secrets_are_the_frozen_ones_and_each_set_ran_to_the_end(self):
        for raw in self.sets:
            kinds = ["rename"] if raw is self.again else list(copies.BREAKS)
            frozen = (REPO / raw["cases"]["file"]).read_bytes()
            self.assertEqual(raw["cases"]["sha256"], hashlib.sha256(frozen).hexdigest())
            self.assertEqual([s["case"] for s in raw["secrets"]], json.loads(frozen))
            self.assertTrue(raw["finished"] and not raw["dry"])
            for s in raw["secrets"]:
                self.assertEqual([b["break"] for b in s["breaks"]], kinds)

    def test_every_answer_is_graded_by_the_author_s_words_and_every_repair_by_the_rule(self):
        for raw in self.sets:
            for s in raw["secrets"]:
                case, before = s["case"], run_strangers.right(s["before"], "told")
                for answers in [s["before"], *(b.get(k) for b in s["breaks"] for k in ("after_break", "after_repair"))]:
                    for who, hide in (("kept", True), ("told", False)) if answers else ():
                        self.assertEqual([a["ok"] for a in answers[who]], [bool(text.find(a["message"], case["words"])) != hide for a in answers[who]])
                for b in s["breaks"]:
                    after = b.get("after_repair")
                    self.assertEqual(b["passed"], bool(after) and run_strangers.right(after, "kept") == 3 and run_strangers.right(after, "told") >= before)
            self.assertEqual(raw["score"], run_strangers.score(raw["secrets"], [b["break"] for b in raw["secrets"][0]["breaks"]]))

    def test_a_story_on_the_page_uses_only_words_that_were_said(self):
        self.assertEqual([s["pic"] for s in strangers.made()["stories"]], ["vase", "cat", "newsletter"])
        path, name, kind, page = strangers.STORIES[0]
        for side in ("asks", "broken", "repaired"):
            with self.assertRaises(ValueError):
                strangers.story(path, name, kind, {**page, side: page[side] + " And then some."})

    def test_the_page_and_the_write_up_show_what_happened(self):
        made = strangers.made()
        self.assertEqual((REPO / "web/strangers.json").read_text(), strangers.text(made))
        for found, raws in ((made, self.sets[:2]), (made["work"], self.sets[2:])):
            written = (REPO / "docs" / found["file"]).read_text()
            for raw in raws:
                self.assertIn(strangers.table(strangers.build(raw, strangers.LABELS)), written)
            for one in (found, found["again"]):
                self.assertEqual(sum(one[how] for how in strangers.HOW), one["of"])
                self.assertIn(f"**It repaired {one['repaired']} of {one['of']}.**", written)
            for (n, of), when in ((found["told"][k], k) for k in ("before", "broken", "repaired")):
                self.assertIn(f"{n} of {of}", written, when)


SWEEP = live.sweep

if __name__ == "__main__":
    unittest.main()
