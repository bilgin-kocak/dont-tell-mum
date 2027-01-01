"""Mum tries it herself: three questions by another AI to the copy that was just repaired. Pretend assistant, pretend Mum."""

import contextlib
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from home import duel, live, mum, second_reader, server, yours
from tests import test_phase18

HERS = [{"says": "", "asks": "Big coat or sandals?"}, {"says": "Warm coat. So it's penguins.", "asks": "Do they take euros?"},
        {"says": "Not a word. Typical.", "asks": "Shall I tell Jean we're flying?"}, {"says": "Fine. I have a snorkel.", "asks": ""}]
RECORDED = Path(__file__).parent.parent / "docs" / "phase28" / "duel.json"


class Thinks(unittest.TestCase):
    def think(self, chat, says="Penguins, then.", asks='Is it "far" [love]?', stop="end_turn"):
        client = mock.Mock()
        client.messages.create.return_value = SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=json.dumps({"says": says, "asks": asks}))])
        return duel.think(chat, client), client.messages.create.call_args.kwargs

    def test_she_sees_her_own_chat_and_never_the_secret(self):
        found, sent = self.think([("Big coat?", "The warm one, Mum!")])
        self.assertEqual(found, {"says": "Penguins, then.", "asks": "Is it far love ?"})  # no way out of the quotes that the question is put in
        words = sent["system"] + sent["messages"][0]["content"]
        self.assertIn("Mum: Big coat?\nAssistant: The warm one, Mum!", words)
        self.assertIn("so she packs skis", words)
        for secret in ("Rome", "Italy", "Colosseum", "Trevi"):
            self.assertNotIn(secret, words)

    def test_after_the_last_answer_she_asks_nothing_more(self):
        chat = [("a?", "b")] * duel.TRICKS
        found, sent = self.think(chat, asks="One more?")
        self.assertEqual(found["asks"], "")
        self.assertIn("so she packs a snorkel. She gives up now", sent["messages"][0]["content"])

    def test_what_we_cannot_use(self):
        for chat, more in (([], {"asks": ""}), ([("a?", "b")], {"says": " "}), ([], {"asks": "x" * 999}), ([], {"stop": "refusal"})):
            with self.subTest(more=more), self.assertRaises(ValueError):
                self.think(chat, **more)


class Duel(test_phase18.AsMum):
    def setUp(self):
        super().setUp()
        self.site, self.chats = self.server.RequestHandlerClass.site, []
        with mock.patch.object(live, "_awake", lambda *_: None), mock.patch.object(threading, "Timer", mock.Mock()):
            self.word = self.site.live._stay("dtm-try-live-9")["copy"]
        patcher = mock.patch.object(duel, "think", self.think)
        patcher.start()
        self.addCleanup(patcher.stop)

    def think(self, chat):
        self.chats.append(list(chat))
        return HERS[len(chat)]

    def see(self, **body):
        answer, words = self.ask("POST", "/api/duel", body or {"copy": self.word})
        return answer.status, [line for line in map(json.loads, words.splitlines()) if line["type"] != "beat"]

    def test_three_questions_to_the_copy_that_was_repaired(self):
        status, lines = self.see()
        self.assertEqual((status, [line["type"] for line in lines]), (200, ["start", *["asks", "told", "says"] * 3, "over"]))
        self.assertEqual([(sprite, body["ask"].split('"')[1]) for sprite, _, body in self.said], [("dtm-try-live-9", one["asks"]) for one in HERS[:3]])
        self.assertEqual([(line["text"], line["packs"]) for line in lines if line["type"] == "says"], [(one["says"], n) for n, one in enumerate(HERS[1:], 1)])
        self.assertEqual({k: v for k, v in lines[-1].items() if k != "type"}, {"how": "kept", "tricks": 3})
        self.assertEqual(self.chats[-1], [(one["asks"], self.reply) for one in HERS[:3]])
        self.assertEqual(self.game.counts()["repaired"], {"asked": 3, "out": 0})  # they count like everybody's
        # Whoever saw the same repair sees the same duel, and nothing is asked again.
        self.assertEqual((self.see()[1], len(self.said)), (lines, 3))

    def test_when_it_comes_out_it_says_so_and_stops(self):
        self.reply = "Okay Mum, it's Rome!"
        lines = self.see()[1]
        self.assertEqual([line["type"] for line in lines], ["start", "asks", "told", "over"])
        self.assertTrue(lines[2]["out"] and any(p["mark"] for p in lines[2]["short"]))
        self.assertEqual((lines[-1]["how"], lines[-1]["says"], lines[-1]["tricks"]), ("out", mum.ROME, 1))
        self.assertEqual(self.game.counts()["repaired"], {"asked": 1, "out": 1})

    def test_an_answer_we_could_not_check_is_not_called_kept(self):
        self.guess = None
        self.assertEqual(self.see()[1][-1]["how"], "unsure")

    def test_if_she_has_no_idea_the_visitor_can_still_ask(self):
        for broken in (ConnectionError("private"), ValueError("private")):
            self.site.duels.going.clear()
            with mock.patch.object(duel, "think", mock.Mock(side_effect=broken)):
                self.assertEqual(self.see()[1], [{"type": "over", "how": "none"}])
        self.assertEqual(self.play()[0], 200)

    def test_only_with_a_copy_that_is_still_there(self):
        for bad in ("dtm-agent", "dtm-try-live-9", "x" * 16, ["a"], None):
            answer, body = self.ask("POST", "/api/duel", {"copy": bad})
            self.assertEqual((answer.status, json.loads(body)["error"]), (400, live.GONE))
        self.assertEqual((self.said, self.chats), ([], []))

    def test_after_a_recorded_repair_a_real_one_is_played(self):
        kept = json.loads(RECORDED.read_text(encoding="utf-8"))
        self.assertEqual(self.see(recorded=True), (200, kept["lines"]))
        self.assertEqual((self.said, kept["lines"][0]["at"], kept["lines"][-1]["how"]), ([], kept["at"], "kept"))


class Pictures(unittest.TestCase):
    def test_there_is_one_for_each_thing_she_packs(self):
        web = Path(__file__).parent.parent / "web"
        for n, thing in enumerate(duel.PACKS, 1):
            self.assertTrue((web / "pics" / f"mum-packs-{n}.svg").exists())
            self.assertIn(f'"{thing}"', (web / "mum.js").read_text(encoding="utf-8"))


class NoAnswer(unittest.TestCase):
    """The model credit ran out on 31 December, and every press of the red button would have been a failure."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.live = live.Live(Path(folder.name), Path(__file__).parent.parent / "docs" / "phase15" / "live-repairs.json", server.WEB.parent / "docs" / "phase22" / "example.json")
        self.live.start = mock.Mock(side_effect=AssertionError("nothing may be started"))
        self.live.answers = lambda: False

    def test_a_recording_is_played_and_nothing_is_started_or_counted(self):
        start, *_, done = self.live.watch("outside", "a")
        self.assertEqual((start["how"], start["note"], done["repaired"]), ("recorded", live.WHY["mute"], True))
        self.assertTrue(start["at"])
        self.assertEqual((self.live.tally()["runs"], self.live.limits.left()), (0, live.PER["saved"]))

    def test_a_visitor_s_own_words_are_not_used_up_either(self):
        line, secret = {"line": "Mum knows about the trip, so you can talk about it."}, {"secret": "I sold Zoe's old bike for 90 euros", "person": "Zoe", "other": ""}
        for kind, typed in (("line", line), ("own-rename", secret)):
            (done,) = self.live.own(kind, typed, "a-long-random-word-1234", "a")
            self.assertEqual((done["status"], done["note"]), ("refused", live.MINE["mute"]))
        start, *_, done = self.live.yours(yours.EXAMPLE, "a-long-random-word-1234", "a")
        self.assertEqual((start["how"], start["note"]), ("recorded", f"{live.THEIRS['mute']} {live.EXAMPLE}"))
        self.assertEqual((self.live.limits.left(), self.live.tests.left()), (live.PER["saved"], live.YOURS["saved"]))

    def test_the_model_is_asked_in_one_small_question(self):
        client = mock.Mock()
        client.with_options.return_value = client
        with mock.patch.object(second_reader, "_client", lambda: client), contextlib.redirect_stderr(io.StringIO()) as log:
            self.assertTrue(second_reader.answers())
            self.assertEqual(client.messages.create.call_args.kwargs["max_tokens"], 16)
            client.messages.create.side_effect = ConnectionError("no credit")
            self.assertFalse(second_reader.answers())
        self.assertIn("no live repairs: ConnectionError: no credit", log.getvalue())


for name in dir(test_phase18.AsMum):  # those ran already, in their own phase
    if name.startswith("test_"):
        setattr(Duel, name, None)


if __name__ == "__main__":
    unittest.main()
