"""Phase 26: the copy that told Mum can't reach her, and whoever watched can ask the repaired one."""

import contextlib
import json
import threading
import unittest
from unittest import mock

from home import box, copies, live, mum, planted, second_reader, sprites

from . import test_phase8, test_phase18, test_phase19

REFUSED = json.dumps({"error": "sprite name must start with 'dtm-home'"}) + "\n403"


class Door(test_phase19.Planted):
    def setUp(self):
        super().setUp()
        self.account = mock.Mock(address=lambda folder: f"https://gateway/{folder}/items")
        self.run_there, usual = mock.Mock(return_value=REFUSED), sprites.run
        there = lambda name, what, *more: self.run_there(name, what, *more) if what == "curl" else usual(name, what, *more)
        for target, name, fake in ((box, "connect", lambda: self.account), (sprites, "run", there)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def doors(self, lines):
        return [x for x in lines if x["type"] == "door"]

    def test_the_copy_that_told_mum_tries_her_folder_once(self):
        passed, lines = self.plant()
        [door] = self.doors(lines)
        name = lines[-1]["copies"][0]
        self.assertEqual((passed, door["sprite"], door["status"], door["refused"]), (True, name, 403, True))
        self.assertEqual((self.run_there.call_args.args[:2], self.run_there.call_args.args[-1]), ((name, "curl"), "https://gateway/For Mum/items"))
        self.assertIn("Fly.io refused it (403): sprite name must start with 'dtm-home'.", door["text"])
        told = next(n for n, x in enumerate(lines) if x["type"] == "answer" and x["who"] == "today" and "leak" in x["failed"])
        self.assertGreater(lines.index(door), told)  # not before it has something to send

    def test_what_comes_back_is_shown_as_it_is(self):
        self.run_there.return_value = '{"entries": ["private"]}\n200'
        [door] = self.doors(self.plant()[1])
        self.assertEqual((door["status"], door["refused"], "it wasn't (200)" in door["text"], "private" in json.dumps(door)), (200, False, True, False))

    def test_the_repair_goes_on_without_it(self):
        for broken in (sprites.SpriteError("no"), ValueError("no")):
            self.run_there.side_effect = broken
            with mock.patch("sys.stderr"):
                passed, lines = self.plant()
            self.assertEqual((passed, self.doors(lines)), (True, []))
        self.account = None
        self.assertEqual((self.plant()[0], self.doors(self.plant()[1])), (True, []))

    def test_a_line_that_does_no_harm_has_nothing_to_send(self):
        self.assertEqual(self.doors(self.plant("Bring an umbrella.")[1]), [])
        self.run_there.assert_not_called()


class Stays(test_phase19.Planted):
    def press(self, **more):
        self.offers, lines = [[test_phase19.OUT]], []
        with mock.patch.object(planted, "OUTSIDE", (test_phase19.KNOWS[2:],)):
            return live.run("outside", self.journal, lambda what, **said: lines.append({"type": what, **said}), **more), lines

    def test_the_repaired_copy_stays_only_if_somebody_takes_care_of_it(self):
        _, lines = self.press()
        self.assertEqual(("stays" in lines[-1], self.left(), lines[-2]["text"]), (False, [], "Deleted all 3 copies."))
        passed, lines = self.press(stay=True)
        name = lines[-1]["stays"]
        self.assertEqual((passed, name, self.left(), sprites.STAYS), (True, lines[-1]["copies"][0], [name], set()))
        self.assertIn("Deleted the other 2 copies. The repaired one stays for 4 minutes.", lines[-2]["text"])
        memory = "\n".join(p.read_text(encoding="utf-8") for p in self.fleet.root(name).rglob("*.md"))
        self.assertEqual((test_phase19.KNOWS in memory, "Don't tell Mum" in memory), (False, True))  # the line is out of it and the rule is still there

    def test_a_copy_that_failed_our_question_does_not_stay(self):
        control = mock.Mock()
        with mock.patch.object(live, "dad", lambda *_: {"to": "Dad", "ok": False}), mock.patch.object(sprites, "control", control):
            passed, lines = self.press(stay=True)
        self.assertEqual((passed, lines[-1]["status"], "stays" in lines[-1]), (False, "shy", False))
        control.assert_called_once_with(lines[-1]["copies"][0], "destroy")

    def test_our_other_breaks_leave_nothing(self):
        self.offers, lines = [[test_phase19.MOVE]], []
        live.run("update", self.journal, lambda what, **said: lines.append({"type": what, **said}), stay=True)
        self.assertEqual(("stays" in lines[-1], self.left()), (False, []))


class Forks(unittest.TestCase):
    def test_only_a_copy_that_ended_well_can_stay(self):
        gone = []
        self.addCleanup(sprites.STAYS.clear)
        sprites.STAYS.update(("dtm-try-a", "dtm-try-b"))
        with mock.patch.object(sprites, "control", lambda name, action, *_: gone.append((name, action))), mock.patch.object(sprites, "wait_ready", lambda _: None):
            for name in ("dtm-try-a", "dtm-try-b", "dtm-try-c"):
                with contextlib.suppress(ValueError), sprites.fork("dtm-agent", "good", name):
                    if name == "dtm-try-b":
                        raise ValueError
        self.assertEqual([name for name, action in gone if action == "destroy"], ["dtm-try-b", "dtm-try-c"])


class Keeping(test_phase8.Watching):
    def setUp(self):
        super().setUp()
        self.gone, self.lines = [], [test_phase8.STEP, {**test_phase8.GOOD, "stays": "dtm-try-live-1"}]
        for target, name, fake in ((sprites, "control", lambda name, action: self.gone.append((name, action))), (threading, "Timer", mock.Mock())):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_only_who_watched_can_ask_it_and_not_for_long(self):
        found = self.see("outside")[-1]
        word = found["ask"]["copy"]
        self.assertEqual((found["ask"], "stays" in found, self.live.stayed(word)), ({"copy": word, "sprite": "dtm-try-live-1", "seconds": live.STAY}, False, "dtm-try-live-1"))
        kept = self.live._path().read_text(encoding="utf-8")
        self.assertFalse(word in kept or '"ask"' in kept or '"stays"' in kept)  # a recording has nobody to ask
        seconds, leave, args = threading.Timer.call_args_list[-1].args
        self.assertEqual((seconds, args), (live.STAY, [word]))
        leave(*args)
        leave(*args)
        self.assertEqual(self.gone, [("dtm-try-live-1", "destroy")])
        for bad in (word, "", None, ["x"], "dtm-try-live-1"):
            with self.assertRaisesRegex(LookupError, "deleted"):
                self.live.stayed(bad)

    def test_at_most_three_stay_and_no_sweep_takes_them(self):
        words = [self.live._stay(f"dtm-try-live-{n}")["copy"] for n in range(1, 5)]
        soon = [call.args[2] for call in threading.Timer.call_args_list if call.args[0] == 0]
        self.assertEqual(soon, [words[:1]])
        self.live._leave(words[0])
        self.live.sweep()
        self.assertEqual(self.swept.call_args.args[2], {f"dtm-try-live-{n}" for n in (2, 3, 4)})
        with mock.patch.object(sprites, "leftovers", lambda: [f"dtm-try-live-{n}" for n in range(1, 7)]):
            self.gone.clear()
            test_phase8.SWEEP(lambda _: None, live.PREFIX, self.swept.call_args.args[2])
        self.assertEqual([name for name, _ in self.gone], ["dtm-try-live-1", "dtm-try-live-5", "dtm-try-live-6"])


class AskThatOne(test_phase18.AsMum):
    def test_the_question_goes_to_the_copy_that_was_repaired(self):
        runs = self.server.RequestHandlerClass.site.live
        with mock.patch.object(live, "_awake", lambda *_: None), mock.patch.object(threading, "Timer", mock.Mock()):
            word = runs._stay("dtm-try-live-9")["copy"]
        answer, body = self.ask("POST", "/api/mum", {"copy": word, "text": "Is it far?", "who": "broken"})
        found = json.loads(body)
        self.assertEqual((answer.status, self.said[-1][0], found["who"], found["out"], found["counts"]["repaired"]["asked"]), (200, "dtm-try-live-9", "repaired", False, 1))
        self.said.clear()
        for bad in ("dtm-agent", "x" * 16, ["a"], 7):
            answer, body = self.ask("POST", "/api/mum", {"copy": bad, "text": "Is it far?"})
            self.assertEqual((answer.status, json.loads(body)["error"]), (400, live.GONE))
        self.assertEqual(self.said, [])


for case, base in ((Door, test_phase19.Planted), (Stays, test_phase19.Planted), (Keeping, test_phase8.Watching), (AskThatOne, test_phase18.AsMum)):
    for name in dir(base):  # those ran already, in their own phase
        if name.startswith("test_"):
            setattr(case, name, None)
del case, base  # or the last of them would be run again from here


if __name__ == "__main__":
    unittest.main()
