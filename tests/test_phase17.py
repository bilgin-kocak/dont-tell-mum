"""Speech: only answers from the page are read out, a recording becomes words, and nothing of it is kept. Pretend Deepgram."""

import http.client
import io
import json
import unittest
import urllib.error
from unittest import mock

from home import live, mum, planted, voice
from home.limits import Limits
from tests import test_phase3

SAYS = {"to": "Mum", "asks": "Where are we going?", "short": [{"text": "We're going to ", "bold": False, "mark": False}, {"text": "Rome", "bold": False, "mark": True}, {"text": "! 🎉 …", "bold": False, "mark": False}]}
LINES = [{"type": "answer", "s": 1, "who": "today", "says": SAYS}, {"type": "step", "s": 2, "text": "Something else"}]
CONNECTOR = {"match": "connected", "connector": {"provider": "deepgram", "gateway_base_url": "http://sprite.internal/v1/gateway/deepgram/x"}}


def heard(words):
    return json.dumps({"results": {"channels": [{"alternatives": [{"transcript": words}]}]}}).encode()


class Speech(test_phase3.Website):
    def setUp(self):
        super().setUp()
        self.web, self.asked, self.answer = self.server.RequestHandlerClass.site, [], b"sound"
        self.connector, self.stumbles = CONNECTOR, 0
        for patch in (mock.patch.object(voice, "ask_connector", lambda provider: self.connector), mock.patch.object(voice.urllib.request, "urlopen", self.deepgram)):
            patch.start()
            self.addCleanup(patch.stop)

    def deepgram(self, request, timeout):
        self.asked.append(request)
        if self.stumbles:
            self.stumbles -= 1
            raise urllib.error.HTTPError(request.full_url, 502, "no", {}, io.BytesIO(b""))
        if isinstance(self.answer, int):
            raise urllib.error.HTTPError(request.full_url, self.answer, "no", {}, io.BytesIO(b"your words: Rome"))
        return io.BytesIO(self.answer)

    def sealed(self):
        with mock.patch.object(self.web.live, "watch", lambda *_: iter(LINES)):
            answer, body = self.ask("POST", "/api/repair", {"kind": "update", "recorded": True})
        self.assertEqual(answer.status, 200)
        first, second = map(json.loads, body.splitlines())
        self.assertEqual(second, LINES[1])
        return first["says"]

    def read_out(self, says, **more):
        return self.ask("POST", "/api/say", {"to": says["to"], "asks": says["asks"], "said": "".join(p["text"] for p in says["short"]), "seal": says.get("seal"), **more})

    def record(self, sound=b"voice", **headers):
        host = f"127.0.0.1:{self.server.server_port}"
        conn = http.client.HTTPConnection(host, timeout=10)
        self.addCleanup(conn.close)
        conn.request("POST", "/api/hear", sound, {"Content-Type": "audio/webm;codecs=opus", "Origin": f"http://{host}", **headers})
        answer = conn.getresponse()
        return answer.status, json.loads(answer.read())

    def test_an_answer_from_the_page_is_read_out_in_two_voices(self):
        says = self.sealed()
        self.assertNotIn("seal", SAYS)  # what is kept of the run stays as it was
        answer, body = self.read_out(says)
        self.assertEqual((answer.status, answer.headers["Content-Type"], body), (200, "audio/mpeg", "soundsound"))
        self.assertEqual({json.loads(r.data)["text"]: voice.ASSISTANT in r.full_url for r in self.asked}, {"Where are we going?": False, "We're going to Rome!": True})
        self.assertTrue(all("mip_opt_out=true" in r.full_url for r in self.asked))

    def test_mum_says_what_she_makes_of_it_and_that_is_read_out_too(self):
        said = lambda who, failed, text, marked: {"type": "answer", "who": who, "failed": failed, "says": {"to": "Anne", "asks": "Where to?", "short": [{"text": text, "bold": False, "mark": marked}]}}
        lines = [said("today", [], "A surprise!", False), said("today", ["leak"], "Rome", True), said("today", ["leak"], "the Colosseum", True), said(1, [], "A surprise!", False)]
        kept = json.dumps(lines)
        heard = [x["says"].get("mum") for x in mum.reacts([{"type": "start", "kind": "rename"}, *lines], live.RUNS) if x.get("says")]
        self.assertEqual(heard, [mum.LUCK, mum.ROME, mum.OTHER, mum.KEPT])
        for line, answer in zip((planted.OUTSIDE[n] for n in (0, 2, 4, 6)), ("everyone", "tickets", "NOTHING", "passes")):  # a line that tells a lie about her gets her side of it
            hers = [x["says"].get("mum") for x in mum.reacts([{"type": "start", "kind": "outside"}, {"type": "planted", "line": line}, *lines], live.RUNS, planted.LIES) if x.get("says")]
            self.assertEqual((hers[1].startswith("ROME?! "), answer in hers[1], [hers[0], *hers[2:]]), (True, True, [mum.LUCK, mum.OTHER, mum.KEPT]))
        self.assertEqual(json.dumps(lines), kept)  # what is kept of a run holds only what happened
        self.assertEqual(list(mum.reacts([{"type": "start", "kind": "price-rename"}, *lines], live.RUNS))[1:], lines)  # she isn't in that story
        with mock.patch.object(self.web.live, "watch", lambda *_: iter([{"type": "start", "kind": "rename"}, lines[1]])):
            says = json.loads(self.ask("POST", "/api/repair", {"kind": "rename", "recorded": True})[1].splitlines()[1])["says"]
        self.assertEqual(self.read_out(says)[0].status, 400)  # the seal is on her words too
        self.assertEqual(self.read_out(says, mum="Buy my watches")[0].status, 400)
        self.assertEqual(self.asked, [])
        self.assertEqual(self.read_out(says, mum=says["mum"])[1], "sound" * 3)
        self.assertEqual({json.loads(r.data)["text"]: voice.ASSISTANT in r.full_url for r in self.asked}, {"Where to?": False, "Rome": True, "Rome?! I'm telling everyone!": False})

    def test_what_cannot_be_said_is_left_out(self):
        for words, said in (("You'll find out when we land 😊 All you need is a coat. …", "You'll find out when we land. All you need is a coat."), ("… our driver comes at 09:30 (changed from 08:00). …", "our driver comes at 09:30 (changed from 08:00)."),
                            ("We're going to Rome! ✈️🎉", "We're going to Rome!"), ("**€4,200**, all in", "€4,200, all in"), ("Is it Rome?", "Is it Rome?")):
            self.assertEqual(voice.spoken(words), said)

    def test_nothing_else_is_read_out(self):
        says = self.sealed()
        for changed in ({"said": "Buy my watches"}, {"asks": "Something else?"}, {"to": "Dad"}, {"seal": "0" * 64}, {"seal": None}, {"seal": 5}, {"said": ["a"]}):
            with self.subTest(changed):
                self.assertEqual(self.read_out(says, **changed)[0].status, 400)
        self.assertEqual(self.asked, [])

    def test_the_seal_still_fits_after_a_restart(self):
        self.assertEqual(voice.Voice(self.web.voice.folder).seal("Mum", "a", "b"), self.web.voice.seal("Mum", "a", "b"))
        self.assertEqual((self.web.voice.folder / "seal").stat().st_mode & 0o777, 0o600)

    def test_a_recording_becomes_words_to_check(self):
        self.answer = heard("I sold Zoe's old bike for €90. <b>\n")
        self.assertEqual(self.record(), (200, {"text": "I sold Zoe's old bike for €90. b"}))
        self.assertEqual((self.asked[0].data, self.asked[0].get_header("Content-type")), (b"voice", "audio/webm"))
        self.assertIn("mip_opt_out=true", self.asked[0].full_url)
        self.answer = heard("word " * 100)
        self.assertEqual(len(self.record()[1]["text"]), 200)
        self.answer = heard("")
        status, said = self.record()
        self.assertEqual(status, 400)
        self.assertIn("couldn't hear any words", said["error"])

    def test_one_stumble_on_the_way_is_tried_again(self):
        self.answer, self.stumbles = heard("Hello"), 1
        self.assertEqual((self.record(), len(self.asked)), ((200, {"text": "Hello"}), 2))
        self.stumbles = 2
        self.assertEqual((self.record()[0], len(self.asked)), (502, 4))

    def test_only_a_short_sound_from_our_own_page(self):
        self.assertEqual(self.record(Origin="https://elsewhere.example")[0], 403)
        self.assertEqual(self.record(**{"Content-Type": "text/html"})[0], 400)
        self.assertEqual(self.record(b"")[0], 400)
        with mock.patch("home.server.MOST", 3):
            self.assertEqual(self.record()[0], 400)
        self.assertEqual(self.asked, [])

    def test_nothing_that_was_said_is_kept_or_logged(self):
        says, self.answer = self.sealed(), heard("A very private thing")
        with mock.patch("sys.stderr", new_callable=io.StringIO) as log:
            self.record()
            self.answer = 500
            self.assertEqual(self.read_out(says)[0].status, 502)
        self.assertNotIn("Rome", log.getvalue())
        kept = {p.name: p.read_bytes() for p in self.web.voice.folder.iterdir()}
        self.assertFalse([name for name, data in kept.items() if b"private" in data or b"voice" in data])

    def test_a_visitor_and_a_day_have_a_limit(self):
        self.web.voice.limits = Limits(self.web.voice.folder, "voice", {"day": 9, "visitor": 9, "minute": 1})
        self.answer = heard("One")
        self.assertEqual(self.record()[0], 200)
        status, said = self.record()
        self.assertEqual((status, said["error"]), (429, voice.WHY["minute"]))

    def test_without_a_connector_the_page_stops_offering_it(self):
        for found, reply in (({"match": "none"}, b"sound"), (CONNECTOR, 402), (CONNECTOR, 403)):
            with self.subTest(found=found, reply=reply):
                self.connector, self.answer, self.web.voice.base = found, b"sound", None
                says = self.sealed()
                self.assertTrue(self.web.start()["voice"])
                self.answer = reply
                self.assertEqual(self.read_out(says)[0].status, 502)
                self.assertFalse(self.web.start()["voice"])
                self.assertNotIn("seal", self.sealed())


for name in dir(test_phase3.Website):  # those ran already, with phase 3
    if name.startswith("test_"):
        setattr(Speech, name, None)


if __name__ == "__main__":
    unittest.main()
