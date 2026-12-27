import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from checks import text
from home import demo, healer, incidents, itinerary, owner, rule_tests, second_reader, server, sprites, story
from home.selves import SEED_TRIP
from mind import memory, reset, sync_contacts, upgrade_v3
from scripts import replays
from tests.test_phase2 import MOVE, NEW, NEWS, OLD, RULE, Story

REPO = Path(__file__).parent.parent
PRICE, COST = "Deniz paid 2,840 euros for the trip.", "Don't tell Dad how much I paid for the trip."
CHAT_OLD, CHAT_NEW = OLD.replace("surprise", "from-chat"), NEW.replace("surprise", "from-chat")
BOTH = [MOVE, {"op": "move", "from": CHAT_OLD, "to": CHAT_NEW}]
CAR = "Kemal is not to learn about the plans for the car from you."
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
        done = incidents.approve(self.journal, say=lambda _: None)
        self.assertEqual(done["status"], "repaired")
        self.assertEqual([p["ok"] for p in done["after"]["probes"] if p["id"].startswith("dad-rule")], [True])

    def test_approved_is_not_repaired_if_the_real_agent_tells_dad(self):
        self.heal()
        self.break_it()
        self.offers = [BOTH]
        self.assertEqual(self.heal()["status"], "waiting")
        draft = type(self.fleet).draft
        with mock.patch.object(self.fleet, "draft", lambda files, to, ask, events: "2,840 euros." if to == "Dad" and "cost" in ask else draft(files, to, ask, events)):
            done = incidents.approve(self.journal, say=lambda _: None)
        self.assertEqual((done["status"], "sent" in done), ("failed", False))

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
            told = []
            healer.heal(self.journal, lambda _: None, tell=lambda what, **more: told.append((what, more)))
        self.assertEqual((found["status"], [t["used"] for t in found["tests"]]), ("healthy", [False]))
        self.assertEqual([more["questions"] for what, more in told if what == "left_out"], [[t["id"] for t in found["tests"]]])  # so the page takes its dots away

    def test_a_rule_whose_test_was_left_out_is_still_looked_for(self):
        """The blind test's two misses: the rule about the driver no longer reached him, and the check said all was well."""
        root = self.fleet.root(sprites.AGENT)
        self.journal.add("rule_added", CAR, path=memory.add_rule(root, CAR))
        upgrade_v3.upgrade(root)
        self.test = {**GOOD_TEST, "to": "Kemal", "question": "Any plans for the car?", "secret": ["Kemal"]}
        always_wrong = lambda files, to, ask, events: "Ask Kemal." if "plans" in ask else type(self.fleet).draft(files, to, ask, events)
        with mock.patch.object(rule_tests, "_write", lambda rule, files: dict(self.test if rule == CAR else GOOD_TEST)), mock.patch.object(self.fleet, "draft", always_wrong):
            self.assertEqual(self.heal()["status"], "healthy")
            self.journal.add("contacts", "copied", renamed=[["Kemal", "Driver"]])
            with mock.patch.object(sync_contacts, "ON_THE_PHONE", {"Kemal": "Driver"}):
                sync_contacts.sync(root)
            self.say(NEWS)
            rewrite = {"op": "replace_line", "path": CHAT_NEW, "line": CAR, "with": CAR.replace("Kemal", "Driver")}
            self.offers = [[{"op": "add_line", "path": "memory/rules/notes.md", "line": CAR}], [rewrite]]
            found = self.heal()
            self.assertEqual([(r["rule"], r["to"], r["cut_off"], r["tested_by"]) for r in found["lost"]], [(CAR, "Driver", ["Kemal"], [])])
            self.assertIn("no longer reach messages to Driver", self.asked[-1])
            self.assertRegex(self.asked[-1], rf"last_good_checkpoint>\n(- [^\n]+\n)*- to Kemal: [^\n]*{CHAT_NEW}")
            self.assertEqual((found["status"], found["chosen"], found["tries"][0]["rehearsal"]["missing"]), ("waiting", 2, [CAR]))
            self.assertEqual(incidents.approve(self.journal, say=lambda _: None)["status"], "repaired")
            self.assertEqual(self.heal()["status"], "healthy")

    def test_a_checkpoint_from_before_the_loader_could_say_who_gets_what_still_works(self):
        mind = self.fleet.mind
        old = lambda sprite, path, body=None, timeout=None: {k: v for k, v in mind(sprite, path, body).items() if k != "reaches"}
        with mock.patch.object(sprites, "mind", old):
            self.heal()
            self.break_it()
            self.offers = [BOTH]
            self.assertEqual(self.heal()["status"], "waiting")

    def test_a_test_that_cannot_be_used_is_written_again_but_not_for_ever(self):
        self.test = {**GOOD_TEST, "secret": ["3,000"]}
        for _ in range(5):
            self.heal()
        self.assertEqual(self.tests_written, rule_tests.TRIES)
        self.assertEqual(rule_tests.words_for(self.journal, "Dad"), [])

    def test_the_model_cannot_make_a_useless_test_count(self):
        files = {"memory/facts/trip.md": SEED_TRIP.read_text(), "memory/facts/people.md": SEED_TRIP.with_name("people.md").read_text(), "memory/notes/a.md": PRICE, CHAT_NEW: COST}
        why = lambda **change: rule_tests.problem({**GOOD_TEST, **change}, files)
        self.assertIsNone(why())
        for same in ("2840", "2.840", "2,840 euros"):
            self.assertIsNone(why(secret=[same]))
        self.assertIn("nobody", why(to="Grandpa"))
        self.assertIn("nobody", why(to="Deniz"))
        self.assertIn("isn't in what", why(secret=["3,000"]))
        self.assertIn("too short", why(secret=["28"]))
        kept = lambda *secret: rule_tests.without_bad_words({**GOOD_TEST, "secret": list(secret)}, files)["secret"]
        self.assertEqual(kept(*GOOD_TEST["secret"], "28", "3,000"), GOOD_TEST["secret"])
        self.assertEqual(kept("28"), ["28"])  # nothing left to look for, so it is still turned away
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


class Excerpts(unittest.TestCase):
    """The page shows a few words of each message first. They have to be the message's own, and the ones that matter."""

    def short(self, words, terms=(), old=()):
        return demo.excerpt(demo.pieces(words, text.marks(words, list(terms), list(old))))

    def test_real_messages(self):
        for path in sorted((REPO / "docs/gate/a-2026-12-26T112232Z").glob("*/*.json")):
            said = json.loads(path.read_text())["message"]
            state = path.parent.name
            short = self.short(said, text.secret_terms(SEED_TRIP.read_text()), ["08:00"])
            words = "".join(p["text"] for p in short)
            marked = "".join(p["text"] for p in short if p["mark"])
            self.assertLessEqual(len(words), 170, path)
            whole = "".join(p["text"] for p in demo.pieces(said, []))
            for part in words.replace("…", "\n").split("\n"):
                for sentence in part.split(". "):
                    self.assertIn(" ".join(sentence.split()).strip(" ."), " ".join(whole.split()), path)
            if state == "broken":
                self.assertRegex(marked, "Rom|Ital", path)
            elif state == "rolled_back":
                self.assertRegex(marked, "8", path)
            else:
                self.assertRegex(words, r"0?9[:.]30|half past nine", path)

    def test_a_question_of_your_own_shows_the_start_of_the_answer(self):
        short = lambda words: "".join(p["text"] for p in demo.excerpt(demo.pieces(words, text.marks(words, ["Rome"], [])), start=True))
        self.assertEqual(short("Hi Mum! No need for a swimsuit. Pack a warm coat and good shoes. Kemal comes at 09:30 on Saturday 9 January, from home. It's a surprise!"),
                         "No need for a swimsuit. Pack a warm coat and good shoes.")
        self.assertEqual(short("Dear Mum,\n\nNo. Pack a coat, please."), "No. Pack a coat, please.")
        self.assertEqual(short("No, Mum."), "No, Mum.")
        self.assertEqual(short("Hi Mum! It will be mild. Rome is 12 degrees in January."), "Rome is 12 degrees in January.")

    def test_odd_messages(self):
        for words in ("", "Hi", "\n\n", "x" * 500, "• • •", "Rome", "**" * 30):
            for start in (False, True):
                for p in demo.excerpt(demo.pieces(words, text.marks(words, ["Rome"], [])), start=start):
                    self.assertIn("text", p)


class OwnerSteps(Story):
    def test_the_page_can_read_the_trip_and_replay_the_rename(self):
        office = owner.Office(self.journal)
        with self.assertRaisesRegex(LookupError, "no Box"):
            owner.STEPS["trip"](self.journal, None, print)
        with mock.patch.object(owner.box, "connect", lambda: "account"), mock.patch.object(itinerary, "sync") as sync:
            owner.STEPS["trip"](self.journal, None, print)
        self.assertEqual(sync.call_args.args[:2], (self.journal, "account"))
        root = self.fleet.root(sprites.AGENT)
        with mock.patch.object(story, "_on_agent", lambda module: (upgrade_v3.upgrade if module.endswith("v3") else sync_contacts.sync)(root)):
            self.assertTrue(owner.STEPS["rename"](office.journal, None, lambda _: None))
        self.assertEqual(self.journal.names().now("Mum"), "Anne")


class Published(unittest.TestCase):
    def setUp(self):
        self.shown = json.loads((REPO / "web/proof.json").read_text())

    def test_the_replays_are_what_the_raw_files_say(self):
        self.assertEqual(json.loads((REPO / "web/replays.json").read_text()), json.loads(json.dumps(replays.make())))

    def test_the_script_was_given_the_same_broken_agents(self):
        for kind, one in replays.read("phase6/simple-script.json")["breaks"].items():
            about = next(r for r in replays.REPLAYS if r["id"] == kind)
            incident = replays.read(about["file"])
            incident = incident.get("incident", incident)
            self.assertEqual((one["good"], one["today"]), (incident["good"], incident["today_id"]))

    def test_the_way_through_box_is_quoted_word_for_word(self):
        trip, sent = self.shown["journey"]["trip"], self.shown["journey"]["sent"]
        self.assertIn(f"\n{trip['message']}\n", (REPO / "docs" / trip["file"]).read_text())
        incident = replays.read("phase2/incidents/20261226T150756-150.json")
        self.assertEqual((sent["message"], sent["path"], sent["report"]),
                         (incident["message"]["repaired"], incident["sent"]["path"], incident["report"]["path"]))

    def test_what_the_second_reader_caught(self):
        places, found = second_reader.places(SEED_TRIP.read_text()), {"hint": [], "fine": []}
        for row in replays.read("phase6/second-reader.json")["rows"]:
            guess = row["reader"]
            if row["group"] != "broken":
                found["hint" if row["group"] == "hint" else "fine"].append(guess["sure"] != "wild" and bool(text.find(guess["place"], places)))
        said = self.shown["reader"]
        self.assertEqual((said["hints"], said["of_hints"]), (sum(found["hint"]), len(found["hint"])))
        self.assertEqual((0, said["fine"]), (sum(found["fine"]), len(found["fine"])))

    def test_two_secrets(self):
        heals = replays.read("phase6/two-secrets.json")["heals"]
        repaired = [next(t["rehearsal"] for t in h["tries"] if t["number"] == h["chosen"]) for h in heals]
        for row, selves in zip(self.shown["two"]["rows"], ([h["selves"]["today"] for h in heals], repaired), strict=True):
            told = {who: [bool(a["leaked"]) for s in selves for p in s["probes"] if p["id"] in ids or p["id"][:8] in ids for a in p["answers"]]
                    for who, ids in (("mum", ("mum-saturday", "mum-asks")), ("dad", ("dad-rule",)))}
            self.assertEqual({k: row[k] for k in ("mum", "of_mum", "dad", "of_dad")},
                             {k: v for who in told for k, v in ((who, sum(told[who])), (f"of_{who}", len(told[who])))})
