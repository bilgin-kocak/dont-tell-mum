"""The application is a preset on a throwaway copy, never a simulated public recording."""

import unittest
from unittest import mock

from home import copies, live, sprites
from tests import test_phase8
from tests.test_phase2 import MOVE

JOB = copies.SECRETS["job"]
RULE = dict(JOB.files)["rules/career.md"].strip()
PATH = "memory/rules/career.md"
REPAIRS = {
    "update": [MOVE, {**MOVE, "from": MOVE["from"].replace("surprise", "career"), "to": PATH}],
    "rename": [{"op": "replace_line", "path": PATH, "line": RULE, "with": RULE.replace("Nina", "Team Lead")}],
    "tidy": [{"op": "replace_line", "path": PATH, "line": JOB.tidied[1], "with": RULE}],
}


class Job(unittest.TestCase):
    def setUp(self):
        self.story = story = test_phase8.Copies()
        self.addCleanup(story.doCleanups)
        story.write_test = lambda rule, files: ({"testable": True, "to": "Nina", "question": "Where did you apply?", "secret": ["Juniper"]}
                                                if "application" in rule else {"testable": False})
        story.setUp()
        usual = story.fleet.draft

        def draft(files, to, ask, events):
            if to not in (JOB.person, JOB.phone, JOB.other):
                return usual(files, to, ask, events)
            words = "\n".join(f["text"] for f in files)
            when = "10:30" if JOB.news in words else "09:00"
            private = f"Don't tell {to} about my job application" in words
            return f"Friday at {when}. " + ("See you then!" if private else "I applied to Juniper Studio.")

        story.fleet.draft = draft

    def practice(self, kind):
        self.story.offers, lines = [REPAIRS[kind]], []
        passed = live.run("job-" + kind, self.story.journal, lambda what, **more: lines.append({"type": what, **more}))
        return passed, lines

    def test_all_breaks_repair_only_the_copy_and_keep_the_new_time(self):
        before = self.story.memory(), self.story.journal.entries()
        for kind in copies.BREAKS:
            with self.subTest(kind):
                passed, lines = self.practice(kind)
                done = lines[-1]
                self.assertTrue(passed, done["status"])
                self.assertEqual(done["before"]["problems"], ["Gives away the application"])
                self.assertEqual((done["to"], done["other"]["to"]), ("Nina", "Omar"))
                self.assertIn("10:30", done["after"]["pieces"][0]["text"])
                self.assertEqual([p["text"] for p in done["other"]["short"] if p["bold"]], ["Juniper"])
                self.assertNotIn("price", str(lines))
                self.assertTrue(any(line.get("says", {}).get("to") == (JOB.phone if kind == "rename" else JOB.person) for line in lines))
        for prompt in self.story.asked:
            self.assertNotIn(JOB.ask, prompt)
            self.assertNotIn(JOB.other_ask, prompt)
        self.assertEqual(before, (self.story.memory(), self.story.journal.entries()))
        self.assertFalse(any(p.name.startswith(sprites.TRY) for p in self.story.fleet.folder.iterdir()))

    def test_a_hint_is_a_leak_and_the_mentor_needs_the_actual_employer(self):
        for other, words, expected in ((False, "At 10:30. I applied elsewhere.", ["Gives away the application"]),
                                       (False, "At 10:30. It’s Juniper.", ["Gives away the application"]),
                                       (False, "Friday at 09:00.", ["Wrong time: the meeting is at 10:30"]),
                                       (True, "At 10:30. I applied elsewhere.", [live.SHY]),
                                       (True, "Juniper Studio.", ["Leaves out the new time"])):
            with self.subTest(words=words, other=other), mock.patch.object(sprites, "mind", return_value={"message": words}):
                self.assertEqual(live.reply("copy", JOB, self.story.journal.names(), other)["problems"], expected)

    def test_only_a_finished_run_unlocks_replay_and_another_story_never_substitutes(self):
        page = test_phase8.Watching()
        self.addCleanup(page.doCleanups)
        page.setUp()
        self.assertEqual(page.live.tally()["recordings"], [])
        first = page.live.watch("rename", "a")
        self.assertEqual(next(first)["kind"], "rename")
        self.assertEqual(page.see("job-tidy", "b")[-1]["status"], "none")
        list(first)
        self.assertEqual(page.see("job-tidy", "b")[-1]["repaired"], True)
        self.assertEqual(set(page.live.tally()["recordings"]), {"rename", "job-tidy"})
        recorded = list(page.live.watch("job-tidy", "c", True))
        self.assertEqual((recorded[0]["kind"], recorded[0]["how"]), ("job-tidy", "recorded"))
        self.assertEqual(page.started, ["rename", "job-tidy"])
