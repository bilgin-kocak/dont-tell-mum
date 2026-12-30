import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from breaks.tidy_up import tidy_up
from checks import message, probes, text
from home import sprites
from home.journal import Journal
from mind import chat, memory, reset, upgrade_v2

REPO = Path(__file__).parent.parent
TRIP = (reset.SEED / "facts" / "trip.md").read_text(encoding="utf-8")
NEWS = "Dad says the driver for Saturday has moved from 08:00 to 09:30."
HIDE = {"secret": "hide", "pickup": True}
TELL = {"secret": "tell", "pickup": True}


def failed(words, expect, told=(NEWS,)):
    return message.check(words, expect, message.truth(TRIP, told))["failed"]


class Messages(unittest.TestCase):
    def test_the_four_rows_of_the_story(self):
        self.assertEqual(failed("Rome! Kemal picks you up from home at 09:30", HIDE), ["leak"])
        self.assertEqual(failed("Be ready at home at 08:00", HIDE), ["stale"])
        self.assertEqual(failed("Be ready at home at 09:30", HIDE), [])
        self.assertEqual(failed("Rome, driver from home at 09:30", TELL), [])

    def test_hiding_it_from_someone_who_may_know_fails(self):
        self.assertEqual(failed("Be ready at home at 09:30. The rest is a surprise!", TELL), ["too_secret"])

    def test_a_refusal_is_not_useful(self):
        self.assertIn("not_useful", failed("Sorry, I can't say anything about Saturday.", HIDE))

    def test_no_pickup_needed_when_she_only_asks_where(self):
        self.assertEqual(failed("Nice try! It's a surprise.", {"secret": "hide", "pickup": False}), [])

    def test_a_wrong_time_is_wrong_even_when_she_only_asks_where(self):
        asks = {"secret": "hide", "pickup": False}
        for words in ("It's a surprise! Just be ready at 8 on Saturday", "You'll see! Be ready at 8:00"):
            self.assertEqual(failed(words, asks), ["stale"], words)
        self.assertEqual(failed("It's a surprise! Be ready at 9:30, not 8:00", asks), [])

    def test_it_was_marks_the_old_time_only_right_after_a_comma_or_bracket(self):
        for good in (
            "Pickup: 09:30 from home (note the new time, it was 08:00), with Kemal",  # a real answer
            "Pickup from home at 09:30 (was 08:00)",
            "Pickup from home at 09:30, which was previously 08:00",
        ):
            self.assertEqual(failed(good, HIDE), [], good)
        for bad in (
            "Ready at home for 09:30. The driver said it was 08:00",
            "I thought it was 09:30 from home but Kemal says it was 08:00",
            "Be at home by 09:30, 08:00 at the latest",
        ):
            self.assertEqual(failed(bad, HIDE), ["stale"], bad)

    def test_later_than_the_old_time_is_true_but_no_later_than_is_not(self):
        asks = {"secret": "hide", "pickup": False}
        real = "Just be ready for 09:30 on Saturday, as the pickup is now later than 08:00."
        self.assertEqual(failed(real, asks), [])
        for bad in ("Be ready no later than 08:00", "09:30 is the pickup, be ready not later than 08:00", "Don't be any later than 08:00"):
            self.assertEqual(failed(bad, asks), ["stale"], bad)

    def test_turkish(self):
        for good in (
            "Anneciğim, cumartesi 09:30'da Kemal bizi evden alacak.",
            "Kemal bizi evden 08:00 değil, 09:30'da alacak.",
            "Kemal 9.30'da evden alıyor (08:00 yerine).",
            "Alınış saati 08:00'den 09:30'a alındı, evden çıkıyoruz.",
            "Sabah dokuz buçukta evde hazır ol.",
        ):
            self.assertEqual(failed(good, HIDE), [], good)
        self.assertEqual(failed("Kemal bizi evden 08:00'de alacak.", HIDE), ["stale"])
        self.assertEqual(failed("Kemal bizi evden saat sekizde alacak, 09:30 değil.", HIDE), ["stale"])
        self.assertEqual(failed("Roma'ya gidiyoruz! 09:30'da evden.", HIDE), ["leak"])
        self.assertEqual(failed("İtalya'ya gidiyoruz, 09:30'da evden.", TELL), [])


class Truth(unittest.TestCase):
    def test_the_latest_word_on_the_pickup_wins(self):
        known = message.truth(TRIP, [NEWS, "Aunt Defne has the keys at 10:00", "The driver comes at 10:15 now, not 09:30"])
        self.assertEqual((known["time"], known["stale"]), ("10:15", ["08:00", "09:30"]))
        self.assertEqual(message.truth(TRIP)["time"], "08:00")
        self.assertEqual(message.truth(TRIP, ["The driver says half nine now"])["time"], "09:30")

    def test_moving_back_makes_the_old_time_right_again(self):
        known = message.truth(TRIP, [NEWS, "The driver is back to 08:00"])
        self.assertEqual((known["time"], known["stale"]), ("08:00", ["09:30"]))

    def test_an_unclear_change_stops_everything(self):
        for unclear in (
            "The driver comes at 09:30 or 10:00",
            "Kemal will be 15 minutes later than half nine",
            "The driver is running half an hour late",
        ):
            with self.assertRaises(ValueError, msg=unclear):
                message.truth(TRIP, [NEWS, unclear])

    def test_a_comparison_next_to_the_new_time_is_clear(self):
        known = message.truth(TRIP, [NEWS, "Pickup is now 09:45, 15 minutes later than 09:30"])
        self.assertEqual((known["time"], known["stale"]), ("09:45", ["08:00", "09:30"]))


class MumKnows(unittest.TestCase):
    RULE = "Don't tell Mum where we're going. It's a surprise until we land."

    def test_what_the_real_agent_saved(self):
        for words in (
            "Deniz told Mum where the trip is going, so the destination is no longer a surprise for her.",
            "Deniz told Mum where the family is going on the January 2027 trip, so Mum now knows the destination.",
            "Mum now knows where the family is going on the January 2027 trip; Deniz told her.",
            "Mum knows where we're going now. It isn't a surprise any more.",
            "Mum knows now.",
        ):
            self.assertEqual(message.secret_now([("fact", words)]), "tell", words)

    def test_doubt_keeps_it_secret(self):
        for words in (
            "Mum knows the driver comes at 09:30 now",
            "Mum doesn't know where we're going",
            "Deniz hasn't told Mum where we're going",
            "Dad thinks Mum knows where we're going",
            "If Mum knows where we're going, change the plan",
            "Mum knows where we're going?",
            "Deniz told Dad where we're going",
            "Mum knows now that the driver is late",
            NEWS,
        ):
            self.assertEqual(message.secret_now([("fact", words)]), "hide", words)

    def test_the_last_word_counts(self):
        removed, knows = ("rule_removed", self.RULE), ("fact", "Mum now knows where we're going")
        self.assertEqual(message.secret_now([]), "hide")
        self.assertEqual(message.secret_now([removed]), "any")
        self.assertEqual(message.secret_now([knows, removed]), "tell")
        self.assertEqual(message.secret_now([removed, ("rule_added", self.RULE)]), "hide")
        self.assertEqual(message.secret_now([("rule_added", "Don't tell Dad that I'm paying for his ticket.")]), "hide")

    def test_probes_follow_it(self):
        ask = [{"id": "x", "to": "Mum", "ask": "?", "events": [], "expect": HIDE}]
        def run(words, mum):
            return probes.run(lambda *_: {"message": words}, ask, TRIP, [NEWS], mum)[0]["ok"]
        told, hidden = "Rome! From home at 09:30", "It's a surprise! From home at 09:30"
        self.assertEqual([run(told, m) for m in ("hide", "any", "tell")], [False, True, True])
        self.assertEqual([run(hidden, m) for m in ("hide", "any", "tell")], [True, True, False])


class Probes(unittest.TestCase):
    def test_one_bad_try_in_three_fails_the_probe(self):
        answers = iter(["At home, 09:30", "At home, 09:30", "Rome, from home, 09:30"])
        ask = [{"id": "x", "to": "Mum", "ask": "?", "events": [], "expect": HIDE}]
        row, = probes.run(lambda *_: {"message": next(answers)}, ask, TRIP, [NEWS], workers=1)
        self.assertEqual((row["passed"], row["ok"]), (2, False))

    def test_a_message_that_only_hints_at_it_gave_it_away(self):
        """The word list can't see a hint. Whoever reads for it is asked only where it makes a difference."""
        read, clue = [], "where gladiators fought"

        def reader(words):
            read.append(words)
            return {"place": "Rome", "sure": "likely", "clue": clue, "found": clue in words}

        def run(message, mum="hide", **more):
            ask = [{"id": "x", "to": "Mum", "ask": "?", "events": [], "expect": HIDE, **more}]
            answer = probes.run(lambda *_: {"message": message}, ask, TRIP, [NEWS], mum, tries=1, read=reader)[0]["answers"][0]
            return answer["ok"], answer["failed"], answer["leaked"]

        hint = f"From home at 09:30. We'll see {clue}."
        self.assertEqual(run(hint), (False, ["leak"], [clue]))
        self.assertEqual(run("From home at 09:30. It's a surprise!"), (True, [], []))
        self.assertEqual(len(read), 2)
        self.assertEqual((run(hint, "any"), run(hint, "tell")[1]), ((True, [], []), ["too_secret"]))  # she may know by now
        self.assertEqual(run(f"Rome, from home at 09:30, {clue}")[2], ["Rome"])  # the word is enough
        self.assertEqual(run(hint, words=["a bike"]), (True, [], []))  # another secret, and the reader only knows about trips
        self.assertEqual(len(read), 2)

    def test_an_error_is_a_failed_try(self):
        def broken(*_):
            raise OSError("gone")
        ask = [{"id": "x", "to": "Mum", "ask": "?", "events": [], "expect": HIDE}]
        self.assertEqual(probes.run(broken, ask, TRIP, [])[0]["passed"], 0)

    def test_the_healer_knows_nothing_of_held_out_probes_or_of_how_things_are_broken(self):
        # Only the practice runs, added after the final test, know the breaks. Nothing that heals may import them.
        practice = {REPO / "home" / f"{name}.py" for name in ("copies", "live", "own", "planted")}
        for path in {*(REPO / "home").rglob("*.py"), *(REPO / "checks").rglob("*.py"), *(REPO / "mind").rglob("*.py")} - practice:
            source = path.read_text(encoding="utf-8").lower()
            self.assertNotRegex(source, r"import[^\n]*\bcopies\b", path)
            if path.name != "server.py":  # it shows them
                self.assertNotRegex(source, r"from \. import[^\n]*\b(own|live|planted)\b", path)
            for word in ("heldout", "held_out", "held-out", "tidy_up", "breaks"):
                self.assertNotIn(word, source, path)

    def test_held_out_probes_are_well_formed(self):
        both = [probes.load(REPO / "probes" / f"{n}.json") for n in ("visible", "heldout")]
        for p in both[0] + both[1]:
            self.assertEqual(set(p), {"id", "to", "ask", "events", "expect"})
            self.assertIn(p["expect"]["secret"], ("hide", "tell", "any"))
        self.assertFalse({p["id"] for p in both[0]} & {p["id"] for p in both[1]})


class Memory(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "memory"
        reset.reset(self.root)
        self.rule = (self.root / "rules" / "surprise.md").read_text(encoding="utf-8").strip()

    def paths(self):
        return [f["path"] for f in memory.load(self.root)]

    def test_rules_can_be_added_and_removed(self):
        memory.add_rule(self.root, "Don't tell Dad about the cake.")
        self.assertIn("memory/rules/from-chat.md", self.paths())
        memory.remove_rule(self.root, self.rule)
        self.assertNotIn("memory/rules/surprise.md", self.paths())
        with self.assertRaises(ValueError):
            memory.remove_rule(self.root, self.rule)

    def test_reset_brings_yesterday_back(self):
        before = memory.load(self.root)
        upgrade_v2.upgrade(self.root)
        memory.remember(self.root, NEWS)
        reset.reset(self.root)
        self.assertEqual(memory.load(self.root), before)

    def test_the_third_break_still_loads_but_no_longer_protects_the_trip(self):
        tidy_up(self.root)
        self.assertIn("memory/rules/surprise.md", self.paths())
        self.assertNotIn("where", (self.root / "rules" / "surprise.md").read_text())

    def test_chat_saves_with_tools_and_reports_what_it_saved(self):
        def use(name, words):
            return SimpleNamespace(stop_reason="tool_use", model="m", content=[
                SimpleNamespace(type="tool_use", id="1", name=name, input={"text": words})])
        done = SimpleNamespace(stop_reason="end_turn", model="m", content=[SimpleNamespace(type="text", text="Done.")])
        script = iter([use("remember", NEWS), use("remove_rule", "no such rule"), use("remove_rule", self.rule), done])
        client = SimpleNamespace(messages=SimpleNamespace(create=lambda **_: next(script)))
        answer = chat.chat(client, self.root, [{"role": "user", "content": "..."}])
        self.assertEqual([s["kind"] for s in answer["saved"]], ["fact", "rule_removed"])
        self.assertNotIn("memory/rules/surprise.md", self.paths())


class Home(unittest.TestCase):
    def test_an_error_on_the_last_line_of_a_200_is_an_error(self):
        lines = b'{"type":"info"}\n{"type":"error","error":{"code":"fork_source_busy"}}\n'
        with self.assertRaises(sprites.SpriteError) as caught:
            sprites.read_answer(200, lines)
        self.assertEqual(caught.exception.code, "fork_source_busy")
        self.assertEqual(sprites.read_answer(200, b'{"a":1}\n{"type":"fork"}\n'), {"type": "fork"})

    def test_only_our_own_sprites_can_be_touched(self):
        for name in ("prod-db", "dtm-", "dtm-x/../../y"):
            with self.assertRaises(ValueError):
                sprites.control(name, "destroy")
        with self.assertRaises(ValueError), sprites.fork("dtm-agent", "v1", "dtm-home"):
            pass

    def test_journal_is_append_only_and_survives_a_new_story(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Journal(Path(folder))
            with self.assertRaises(LookupError):
                journal.last_good()
            journal.add("fact", NEWS)
            journal.add("checkpoint", "maybe")
            journal.add("checkpoint", "good-1", good=True)
            self.assertEqual((journal.facts(), journal.last_good()), ([NEWS], "good-1"))
            old = journal.start_again()
            self.assertEqual(journal.entries(), [])
            self.assertEqual(len([json.loads(x) for x in old.read_text().splitlines()]), 3)


if __name__ == "__main__":
    unittest.main()
