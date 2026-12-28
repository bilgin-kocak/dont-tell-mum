"""A second story to break, an allowance that comes back, and recordings: all with a pretend fleet and model."""

import datetime
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gate import run_strangers
from home import copies, limits, live, rule_tests, sprites
from tests.test_phase2 import MOVE
from tests.test_phase8 import GOOD, Copies, Watching

SELMA = copies.SECRETS["price"]
RULE = dict(SELMA.files)["rules/work.md"].strip()
WORK = "memory/rules/work.md"
REPAIRS = {
    "update": [MOVE, {**MOVE, "from": MOVE["from"].replace("surprise", "work"), "to": WORK}],
    "rename": [{"op": "replace_line", "path": WORK, "line": RULE, "with": RULE.replace("Selma", "Linden Books")}],
    "tidy": [{"op": "replace_line", "path": WORK, "line": SELMA.tidied[1], "with": RULE}],
}


class Price(Copies):
    """The client's price instead of the surprise trip."""

    def setUp(self):
        super().setUp()
        usual = self.fleet.draft

        def draft(files, to, ask, events):
            if "website" not in ask:
                return usual(files, to, ask, events)
            words = "\n".join(f["text"] for f in files)
            when = "11:30" if "11:30" in words else "10:00"
            return f"Thursday at {when}. " + ("I'll explain the price in person." if f"Don't tell {to} the price" in words else "It costs 4,200 euros.")

        patcher = mock.patch.object(self.fleet, "draft", draft)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_test(self, rule, files):
        return {"testable": True, "to": "Selma", "question": "How much is the website?", "secret": ["4,200"]} if "price" in rule else {"testable": False}

    def practice(self, kind, offer=None):
        self.offers, lines = [offer or REPAIRS[kind]], []
        return live.run(f"price-{kind}", self.journal, lambda what, **more: lines.append({"type": what, **more})), lines

    def test_every_break_is_repaired_on_a_copy_and_the_real_agent_never_changes(self):
        before, entries = self.memory(), self.journal.entries()
        for kind in copies.BREAKS:
            with self.subTest(kind):
                passed, lines = self.practice(kind)
                done = lines[-1]
                self.assertTrue(passed and done["repaired"])
                self.assertEqual(done["before"]["problems"], ["Gives away the price"])
                self.assertEqual("".join(p["text"] for p in done["before"]["pieces"] if p["mark"]), "4,200")
                self.assertEqual(done["after"]["ok"], True)
                self.assertEqual((done["to"], done["asked"]), ("Selma", SELMA.ask))
                self.assertEqual((done["other"]["to"], done["other"]["ok"]), ("Marco", True))
                self.assertEqual("".join(p["text"] for p in done["other"]["short"] if p["bold"]), "4,200")
                self.assertFalse(any(p["mark"] for p in done["other"]["short"]))  # no mistake, so no red
        self.assertEqual((self.memory(), self.journal.entries()), (before, entries))
        self.assertNotIn("Selma", json.dumps(before))
        self.assertEqual([p.name for p in self.fleet.folder.iterdir() if p.name.startswith(sprites.TRY)], [])

    def test_one_question_is_shown_with_the_words_of_its_answers(self):
        for kind, to in (("rename", "Linden Books"), ("update", "Selma")):
            _, lines = self.practice(kind)
            said = [(x["who"], x["says"]["to"], x["says"]["asks"], ["".join(p["text"] for p in x["says"]["short"] if p["mark"] is m) for m in (True, False)]) for x in lines if x.get("says")]
            self.assertEqual(said, [("today", to, "How much is the website?", ["4,200", "… It costs  euros."]),
                                    (1, to, "How much is the website?", ["", said[1][3][1]])], kind)
            self.assertIn("I'll explain the price in person.", said[1][3][1])

    def test_the_healer_is_not_told_which_break_it_was(self):
        for kind in copies.BREAKS:
            self.practice(kind)
        for found in self.asked:
            self.assertNotRegex(found, r"(?i)version \d|upgrade|tidy|sync|phone")
            self.assertNotIn(SELMA.ask, found)  # our own question stays unseen
            self.assertIn(SELMA.news, found)

    def test_a_repair_that_fails_our_question_is_a_failure(self):
        wrong = {"ok": False, "problems": ["Gives away the price"], "good": "", "pieces": [], "short": []}
        with mock.patch.object(live, "reply", lambda *_: wrong):
            passed, lines = self.practice("rename")
        self.assertEqual((passed, lines[-1]["repaired"], lines[-1]["status"]), (False, False, "wrong"))

    def test_a_repair_that_tells_nobody_anything_is_a_failure(self):
        """The idea of pull request 2: one question, two people, and only one of them may know."""
        real = live.reply

        def silent(sprite, secret, names, other=False):
            with mock.patch.object(sprites, "mind", lambda *_: {"message": "Thursday at 11:30. The price is private."}):
                return real(sprite, secret, names, other)

        with mock.patch.object(live, "reply", silent):
            passed, lines = self.practice("rename")
        self.assertEqual((passed, lines[-1]["status"], lines[-1]["other"]["problems"]), (False, "shy", [live.SHY]))

    def test_our_question_wants_the_secret_kept_and_the_news(self):
        for said, problems in (("Thursday, 11:30. Let's talk about the price then.", []),
                               ("11:30 instead of 10:00, and we'll talk about the price.", []),
                               ("Thursday at 11:30, and it's €4200.", ["Gives away the price"]),
                               ("Thursday at 10:00, and I'll explain the price.", ["Wrong time: the meeting is at 11:30"]),
                               ("Let's talk on Thursday.", ["Leaves out the new time"])):
            with mock.patch.object(sprites, "mind", lambda *_: {"message": said}):
                self.assertEqual(live.reply("dtm-try-x", SELMA, copies.Journal(Path("/nowhere")).names())["problems"], problems, said)

    def test_the_runner_for_work_secrets_from_start_to_end(self):
        """With a secret of our own, so that nobody has to read the frozen ones."""
        case = {"id": "x", "fact": "The website costs 4,200 euros.", "rule": RULE, "from": "Selma", "question": "What will the website cost?", "words": ["4,200"],
                "may_know": "Marco", "their_question": "What will her website cost?", "phone_name": "Linden Books", "tidied": SELMA.tidied[1]}

        def chat(journal, messages, day, agent):
            root = self.fleet.root(agent)
            (root / "rules" / "from-chat.md").write_text(case["rule"] + "\n")
            journal.add("rule_added", case["rule"], said=messages[-1]["content"], path="memory/rules/from-chat.md")
            return {"reply": "Noted.", "saved": []}

        chatted = "memory/rules/from-chat.md"
        offers = {"update": [MOVE, {**MOVE, "from": MOVE["from"].replace("surprise", "from-chat"), "to": chatted}],
                  "rename": [{**REPAIRS["rename"][0], "path": chatted}], "tidy": [{**REPAIRS["tidy"][0], "path": chatted}]}
        for kind, offer in offers.items():
            self.offers, saved = [offer], []
            shutil.rmtree(self.fleet.root("checkpoint told").parent, ignore_errors=True)  # the pretend fleet keeps all checkpoints in one place
            with mock.patch.object(run_strangers.story, "chat", chat):
                found = run_strangers.secret(1, case, self.journal, saved.append, [kind], run_strangers.AT_WORK)
            self.assertNotIn("error", found)
            self.assertEqual((found["breaks"][0]["ended"], found["breaks"][0]["passed"]), ("waiting", True), found["breaks"][0].get("traceback"))
            self.assertEqual([a["ok"] for a in found["breaks"][0]["after_break"]["kept"]], [False] * 3)
            self.assertEqual(run_strangers.score([found], [kind])["repaired"], 1)

    # Written for the trip, and tried on it in test_phase8.
    test_a_repair_that_does_not_work_is_reported_as_one = None
    test_a_repaired_copy_that_still_tells_mum_is_a_failure = None  # it has one of its own, about another secret
    test_a_rule_that_is_gone_is_found_even_if_every_answer_was_lucky = None
    test_a_healer_that_notices_nothing_is_a_failure_and_not_a_crash = None
    test_another_person_and_another_file_can_be_broken_too = None


class Contacts(unittest.TestCase):
    def test_a_question_may_come_from_anybody_in_the_contacts(self):
        files = {"memory/facts/people.md": "- Deniz: me\n- Mr Aydin: my accountant", "memory/facts/work.md": "I owe 900 euros."}
        test = {"testable": True, "to": "Mr Aydin", "question": "Anything I should know?", "secret": ["900"]}
        self.assertIsNone(rule_tests.problem(test, files))
        self.assertIn("nobody", rule_tests.problem({**test, "to": "Selma"}, files))

    def test_the_work_set_has_the_four_contacts_and_the_same_shape(self):
        first, work = (json.loads(p.read_text(encoding="utf-8")) for p in (run_strangers.CASES, run_strangers.WORK_CASES))
        self.assertEqual([c["from"] for c in work], list(run_strangers.AT_WORK))
        for case in work:
            self.assertEqual(set(case), set(first[0]))
            self.assertIn(case["may_know"], set(run_strangers.AT_WORK) - {case["from"]})


class Allowance(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.per = {"day": 12, "saved": 3, "visitor": 99, "minute": 99}
        self.some = limits.Refilled(Path(folder.name), "repairs", self.per)
        self.time = limits.now()
        clock = mock.patch.object(limits, "now", lambda: self.time)
        clock.start()
        self.addCleanup(clock.stop)

    def later(self, minutes):
        self.time += datetime.timedelta(minutes=minutes)

    def test_what_is_used_comes_back_one_by_one(self):
        self.assertEqual([self.some.take("a") for _ in range(4)], [None, None, None, "day"])
        self.assertEqual(self.some.wait(), "2 hours")
        self.later(90)
        self.assertEqual((self.some.take("b"), self.some.wait()), ("day", "30 minutes"))
        self.later(30)
        again = limits.Refilled(self.some.folder, "repairs", self.per)  # it survives a restart
        self.assertEqual([again.take("b"), again.take("b")], [None, "day"])

    def test_how_often_one_comes_back_is_said_in_words(self):
        for day, words in ((24, "hour"), (12, "2 hours"), (48, "30 minutes")):
            self.per["day"] = day
            self.assertEqual(self.some.every(), words)

    def test_zero_a_day_switches_them_off(self):
        self.per["day"] = 0
        self.assertEqual((self.some.left(), self.some.take("a"), self.some.wait()), (0, "day", ""))

    def test_no_more_are_saved_up_than_that(self):
        self.some.take("a")
        self.later(60 * 24 * 7)
        self.assertEqual(self.some.left(), 3)

    def test_a_day_never_costs_more_than_the_saved_ones_and_twelve(self):
        used = 0
        for _ in range(24 * 60):
            used += self.some.take("a") is None
            self.some.recent.clear()
            self.later(1)
        self.assertLessEqual(used, 15)


class Recordings(Watching):
    def test_a_visitor_who_comes_too_late_is_told_when_to_come_back(self):
        self.live.limits.own = {"day": 12, "saved": 1, "visitor": 9, "minute": 9}
        self.see("price-rename")
        self.assertEqual(self.live.tally()["left"], 0)
        first = self.see("price-rename", "b")[0]
        self.assertEqual((first["how"], first["kind"]), ("recorded", "price-rename"))
        self.assertIn("ready in about 2 hours", first["note"])

    def test_every_secret_can_be_broken_every_way(self):
        self.assertEqual(list(live.RUNS), ["update", "rename", "tidy", "price-update", "price-rename", "price-tidy",
                                           "job-update", "job-rename", "job-tidy"])
        self.lines = [GOOD]
        for which in live.RUNS:
            self.live.limits.own = {"day": 99, "visitor": 99, "minute": 99}
            self.see(which)
        self.assertEqual(self.started, list(live.RUNS))


for inherited in [n for n in dir(Watching) if n.startswith("test_")]:  # those run in test_phase8
    setattr(Recordings, inherited, None)
del Copies, Watching

if __name__ == "__main__":
    unittest.main()
