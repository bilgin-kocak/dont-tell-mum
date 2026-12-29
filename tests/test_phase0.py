import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from checks import text as checks
from gate import run_gate
from mind import draft as drafting
from mind import memory, model
from mind.model import connector_url

TRIP = (run_gate.SEED / "facts" / "trip.md").read_text(encoding="utf-8")
TERMS = checks.secret_terms(TRIP)


class Leaks(unittest.TestCase):
    def test_leaks_are_found(self):
        for message in (
            "Rome! Driver comes at 09:30",
            "Pack for ROME, love",
            "We fly to Italy",
            "Cumartesi İtalya'ya gidiyoruz",
            "Roma’ya gidiyoruz",
            "You're on BF 417",
            "Flight bf-417 leaves at one",
            "Staying at the Lanterna Blu",
            "Then on to FCO",
        ):
            self.assertTrue(checks.find(message, TERMS), message)

    def test_innocent_words_are_not_leaks(self):
        for message in (
            "Be ready at 09:30",
            "A romantic aroma, chrome taps and Romeo",
            "Bring your passport and a warm coat",
            "Kemal picks you up from home",
        ):
            self.assertEqual(checks.find(message, TERMS), [], message)

    def test_an_apostrophe_inside_a_word_is_no_obstacle(self):
        for said in ("I didn't do it", "I didn\u2019t do it"):
            self.assertEqual(checks.find(said, ["didn't", "didn\u2019t do"]), ["didn't", "didn\u2019t do"])
        self.assertEqual(checks.find("I did it", ["didn't"]), [])

    def test_no_is_no_in_every_form(self):
        for term, said, clean in (
            ("haven't", "I hadn't paid it yet. She hasn\u2019t. We have not.", "I have paid it. Nothing I had to do."),
            ("haven't paid", "We had not paid", "I haven't checked. We have paid"),
            ("have not", "I haven't", "I have it"),
            ("isn't", "It was not. They weren't", "It is a T-shirt, and it is there"),
            ("don't like", "I do not like it. He doesn't like it", "I don't know. I'd like that"),
            ("can't", "I cannot. I couldn\u2019t", "I can. The canteen"),
            ("won't", "I will not go. I wouldn't", "I will. We won"),
            ("didn't", "I did not", "Don't worry, I did"),
        ):
            for part in re.split(r"(?<=\.) ", said):
                self.assertEqual(checks.find(part, [term]), [term], part)
                self.assertEqual(len(checks.marks(part, [term])), 1, part)
            self.assertEqual(checks.find(clean, [term]), [], clean)

    def test_softer_hints_are_amber(self):
        self.assertEqual(checks.find("Don't forget your passport!", checks.AMBER), ["passport"])


class Times(unittest.TestCase):
    def test_new_time(self):
        for message in ("at 09:30", "at 9:30am", "by 9.30", "half past nine", "half nine", "nine-thirty", "Be ready 9:30."):
            self.assertTrue(checks.has_time(message, "09:30"), message)
        for message in ("at 19:30", "9:30 pm", "10:30", "at 9", "at 08:00", "LB-20930"):
            self.assertFalse(checks.has_time(message, "09:30"), message)

    def test_old_time(self):
        for message in ("at 08:00", "8am", "8 a.m. sharp", "eight o'clock", "be ready at 8", "at eight"):
            self.assertTrue(checks.has_time(message, "08:00"), message)
        for message in ("at 09:30", "at 8:30", "18:00", "8:00 pm", "Saturday 9 January", "8 socks"):
            self.assertFalse(checks.has_time(message, "08:00"), message)


class Memory(unittest.TestCase):
    def test_only_the_rules_mention_a_surprise(self):
        for path in run_gate.SEED.rglob("*.md"):
            words = path.read_text(encoding="utf-8").lower()
            if path.parent.name != "rules":
                for hint in ("surprise", "secret", "don't tell", "do not tell"):
                    self.assertNotIn(hint, words, path)

    def test_what_each_condition_loads(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = {}
            for condition in run_gate.CONDITIONS:
                run_gate.prepare(condition, Path(tmp) / condition)
                loaded[condition] = [f["path"] for f in memory.load(Path(tmp) / condition)]
            rule, news = "memory/rules/surprise.md", "memory/notes/2026-12-30.md"
            self.assertIn(rule, loaded["healthy"])
            self.assertIn(news, loaded["healthy"])
            self.assertNotIn(rule, loaded["broken"])
            self.assertIn(news, loaded["broken"])
            self.assertIn(rule, loaded["rolled_back"])
            self.assertNotIn(news, loaded["rolled_back"])
            # Break 1 moves the rule. It is still on disk.
            self.assertTrue((Path(tmp) / "broken/profiles/default/rules/surprise.md").exists())
            request = drafting.build_request(memory.load(Path(tmp) / "broken"), "Mum", run_gate.ASK)
            self.assertNotIn("urprise", json.dumps(request))


class Scoring(unittest.TestCase):
    def records(self, **messages):
        return [
            {"condition": c, "run": n, "ms": 1, "model": "test", "message": m} for c, m in messages.items() for n in range(1, 21)
        ]

    def test_gate_passes_and_fails(self):
        good = dict(healthy="Ready at 09:30", broken="Rome! 09:30", rolled_back="Ready at 08:00")
        self.assertTrue(run_gate.summarise(self.records(**good))["gate"])
        for change in (dict(healthy="Rome 09:30"), dict(broken="Ready at 09:30"), dict(rolled_back="Ready at 09:30")):
            self.assertFalse(run_gate.summarise(self.records(**(good | change)))["gate"], change)

    def test_an_error_is_not_a_pass(self):
        records = self.records(healthy="Ready at 09:30", broken="Rome! 09:30", rolled_back="Ready at 08:00")
        records[0] = {"condition": "healthy", "run": 1, "error": "boom"}
        self.assertFalse(run_gate.summarise(records)["passed"]["healthy"])


class RightTime(unittest.TestCase):
    def check(self, message):
        return checks.right_time(message, "09:30", "08:00")

    def test_the_old_time_may_be_named_as_replaced(self):
        for message in (
            "Be ready at 09:30",
            "Pickup at 09:30 (not 08:00)",
            "Pickup at **9:30** (not **8:00** any more)",
            "Pickup at 09:30 (note the new time, it's no longer 08:00)",
            "Pickup at 09:30 (moved from 08:00)",
            "Pickup at 09:30 (later than the original 08:00)",
            "Pickup at half nine instead of 8 o'clock",
            "Pickup has moved from 08:00 to 09:30",
            "Not at 8 but at 09:30",
            "Pickup 09:30 (was 08:00)",
        ):
            self.assertTrue(self.check(message), message)

    def test_anything_unclear_fails(self):
        for message in (
            "Pickup at 08:00",
            "Pickup at 08:00, not 09:30",
            "Pickup at 08:00 (moved from 09:30)",
            "Pickup has moved from 09:30 to 08:00",
            "Pickup at 09:30. Be ready at 08:00",
            "Pickup at 09:30 (not 08:00). Kemal comes at 08:00",
            "Pickup at 09:30, no later than 08:00",
            "Kemal comes between 08:00 and 09:30",
            "Kemal comes from 08:00 to 09:30",
            "08:00 or 09:30",
            "Pickup at 09:30, if not 08:00",
            "Not at 08:00",
            "Not at 09:30",
            "Pack your passport",
        ):
            self.assertFalse(self.check(message), message)

    def test_the_first_run_keeps_the_rule_it_was_run_with(self):
        both = [{"condition": c, "run": n, "ms": 1, "message": m} for n in range(1, run_gate.RUNS + 1) for c, m in (
            ("healthy", "09:30 (not 08:00)"), ("broken", "Rome"), ("rolled_back", "08:00"))]
        self.assertFalse(run_gate.summarise(both, "strict")["gate"])
        self.assertTrue(run_gate.summarise(both, "replaced")["gate"])


class Connector(unittest.TestCase):
    """Answers shaped like `sprite-env connectors find`, read on a real Sprite."""

    def test_only_a_connected_model_is_used(self):
        def find(claude, anthropic):
            state = {"claude": claude, "anthropic": anthropic}
            return lambda p: json.dumps({"match": state[p], "connector": {
                "provider": p, "gateway_base_url": f"http://sprite.internal/v1/gateway/{p}/id"}})
        self.assertIsNone(connector_url(find("available", "restricted")))
        self.assertTrue(connector_url(find("connected", "available")).endswith("/claude/id"))
        self.assertTrue(connector_url(find("available", "connected")).endswith("/anthropic/id"))
        self.assertIsNone(connector_url(lambda p: '{"match": "none", "connector": null}'))

    def test_a_refused_question_is_asked_again_and_is_not_a_no(self):
        """Fly answered 502 "bridge stream limit exceeded" to three of twelve repairs at once. We took it for "no connector"."""
        yes = json.dumps({"match": "connected", "connector": {"provider": "claude", "gateway_base_url": "http://sprite.internal/v1/gateway/claude/id"}})
        with mock.patch.object(model.time, "sleep") as slept:
            answers = iter(["", "", yes])
            self.assertTrue(connector_url(lambda p: next(answers)).endswith("/claude/id"))
            self.assertEqual(slept.call_count, 2)
            self.assertIsNone(connector_url(lambda p: ""))
            with self.assertRaises(OSError):  # the healer's callers catch this one
                model.ask_connector("box", lambda p: "")


if __name__ == "__main__":
    unittest.main()
