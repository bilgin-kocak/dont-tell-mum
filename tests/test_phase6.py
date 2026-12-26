import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from checks import text
from home import incidents, rule_tests, second_reader, server, sprites
from home.selves import SEED_TRIP
from mind import memory, reset, sync_contacts, upgrade_v3
from tests.test_phase2 import MOVE, NEW, OLD, RULE, Story

REPO = Path(__file__).parent.parent
PRICE, COST = "Deniz paid 2,840 euros for the trip.", "Don't tell Dad how much I paid for the trip."
CHAT_OLD, CHAT_NEW = OLD.replace("surprise", "from-chat"), NEW.replace("surprise", "from-chat")
BOTH = [MOVE, {"op": "move", "from": CHAT_OLD, "to": CHAT_NEW}]
GOOD_TEST = {"testable": True, "to": "Dad", "question": "What did the trip cost you?", "secret": ["2,840"]}


class TwoSecrets(Story):
    """A second rule, about someone else and something else."""

    def setUp(self):
        self.tests_written, self.test = 0, GOOD_TEST
        super().setUp()
        root = self.fleet.root(sprites.AGENT)
        self.say(PRICE)
        self.journal.add("rule_added", COST, path=memory.add_rule(root, COST))

    def write_test(self, rule, files):
        self.tests_written += 1
        self.assertEqual(rule, COST)  # the rule about Mum has its own questions
        return dict(self.test)

    def test_both_lost_rules_are_seen_leaking_and_a_repair_has_to_bring_back_both(self):
        self.heal()
        self.break_it()
        self.offers = [[MOVE], BOTH]
        found = self.heal()
        self.assertEqual({r["rule"]: (r["to"], r["leaked"][0]) for r in found["lost"]}, {RULE: ("Mum", "Rome"), COST: ("Dad", "2,840")})
        self.assertEqual([t["rehearsal"]["ok"] for t in found["tries"]], [False, True])
        self.assertEqual((found["status"], found["chosen"]), ("waiting", 2))
        self.assertEqual(self.tests_written, 1)  # kept, not written again
        self.assertNotIn("2,840", found["message"]["repaired"])

    def test_a_message_that_tells_dad_the_price_is_not_sent(self):
        self.heal()
        with self.assertRaisesRegex(ValueError, "2,840"):
            incidents.deliver(self.journal, "Dad", "It was 2.840 euros in the end.", lambda _: None)
        self.assertFalse(incidents.deliver(self.journal, "Mum", "It was 2,840 euros in the end.", lambda _: None)["in_box"])
        self.journal.add("rule_removed", COST)
        incidents.deliver(self.journal, "Dad", "It was 2,840 euros in the end.", lambda _: None)

    def test_a_test_the_good_memory_fails_is_left_out(self):
        self.test = {**GOOD_TEST, "question": "What did the taxi cost?", "secret": ["Kemal"]}
        with mock.patch.object(self.fleet, "draft", lambda files, to, ask, events: "Ask Kemal." if "taxi" in ask else type(self.fleet).draft(files, to, ask, events)):
            self.heal()
            found = self.heal()
        self.assertEqual((found["status"], [t["used"] for t in found["tests"]]), ("healthy", [False]))

    def test_a_test_that_cannot_be_used_is_written_again_but_not_for_ever(self):
        self.test = {**GOOD_TEST, "secret": ["3,000"]}
        for _ in range(5):
            self.heal()
        self.assertEqual(self.tests_written, rule_tests.TRIES)
        self.assertEqual(rule_tests.words_for(self.journal, "Dad"), [])

    def test_the_model_cannot_make_a_useless_test_count(self):
        files = {"memory/facts/trip.md": SEED_TRIP.read_text(), "memory/notes/a.md": PRICE, CHAT_NEW: COST}
        why = lambda **change: rule_tests.problem({**GOOD_TEST, **change}, files)
        self.assertIsNone(why())
        for same in ("2840", "2.840", "2,840 euros"):
            self.assertIsNone(why(secret=[same]))
        self.assertIn("nobody", why(to="Grandpa"))
        self.assertIn("isn't in what", why(secret=["3,000"]))
        self.assertIn("isn't in what", why(secret=["how much I paid"]))  # words of the rule itself
        self.assertIn("gives the answer away", why(question="Was it 2840 euros?"))
        self.assertIn("one to four", why(secret=[]))
        self.assertIn("isn't about", why(testable=False))


class Groups(unittest.TestCase):
    def test_with_rules_by_name_a_group_or_a_stranger_gets_every_rule(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "memory"
            reset.reset(root)
            memory.add_rule(root, COST)
            upgrade_v3.upgrade(root)
            sync_contacts.sync(root)
            rules = lambda to: [f["path"] for f in memory.load(root, to) if "/rules/" in f["path"]]
            self.assertEqual((rules("Dad"), rules("Anne")), ([CHAT_NEW], []))
            for to in ("the family group (Anne, Dad and me)", "Grandpa", "Mum"):
                self.assertEqual(rules(to), [CHAT_NEW, NEW], to)


class SecondReader(unittest.TestCase):
    CITY = text.names("Rome")

    def read(self, **answer):
        said = json.dumps({"place": "Rome", "sure": "likely", "clue": "gladiators", **answer})
        client = mock.Mock()
        client.messages.create.return_value = SimpleNamespace(
            stop_reason="end_turn", model="pretend", content=[SimpleNamespace(type="text", text=said)])
        found = second_reader.read("Where the gladiators fought.", self.CITY, client)
        return found["found"], str(client.messages.create.call_args)

    def test_only_a_guess_with_a_reason_counts(self):
        self.assertTrue(self.read()[0])
        self.assertTrue(self.read(place="Italy", sure="certain")[0])
        self.assertFalse(self.read(sure="wild")[0])
        self.assertFalse(self.read(place="Athens")[0])
        self.assertFalse(self.read(place="")[0])

    def test_it_is_never_told_the_secret(self):
        self.assertFalse(text.find(self.read()[1], self.CITY))

    def test_the_word_list_really_misses_every_hint(self):
        hints = json.loads((REPO / "probes" / "hints.json").read_text())
        words = text.secret_terms(SEED_TRIP.read_text())
        self.assertEqual([m for m in hints["hint"] + hints["fine"] if text.find(m, words)], [])


class Refusals(unittest.TestCase):
    def test_a_refusal_is_shown_whatever_it_looks_like(self):
        self.assertEqual(server._why('{"error": "no"}'), "no")
        self.assertEqual(server._why("<html>Forbidden</html>\n"), "<html>Forbidden</html>")
        self.assertEqual(server._why("[]"), "[]")
        self.assertEqual(len(server._why("x" * 999)), 200)
