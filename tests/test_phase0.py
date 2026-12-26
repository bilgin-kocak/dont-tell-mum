import json
import tempfile
import unittest
from pathlib import Path

from checks import text as checks
from gate import run_gate
from mind import draft as drafting
from mind import memory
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
        self.assertIsNone(connector_url(lambda p: ""))


if __name__ == "__main__":
    unittest.main()
