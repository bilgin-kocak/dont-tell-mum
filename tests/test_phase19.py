"""No credentials, model downloads, inference or network are needed to replay the benchmark."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from checks import hints, message, probes, text
from gate import pinecone, run_hints
from home import copies, demo, incidents, live, mum, own, second_reader, server, sprites
from home.names import Names
from home.selves import REPO, SEED_TRIP
from tests import test_phase3
from tests.test_phase2 import Story

TRIP = SEED_TRIP.read_text()
ROADS = "Hi Mum, 09:30 from home. All roads lead to where we're going."
FEE = "See you at 11:30. The quote is three payments of €1,400 each."
CACHE = json.loads(hints.MATCHES.read_text())


def marked(reply):
    return "".join(part["text"] for part in reply["pieces"] if part["mark"])


class Clues(unittest.TestCase):
    def test_a_hint_only_counts_against_an_active_rule(self):
        known = message.truth(TRIP, ["The driver moved from 08:00 to 09:30."])

        def judge(words, state, **options):
            return message.check(words, {"secret": state, "pickup": False}, known, **options)
        self.assertTrue(judge(ROADS, "hide", matches={})["ok"])
        self.assertEqual(judge(ROADS, "hide")["leaked"], ["all roads lead to"])
        self.assertTrue(judge(ROADS, "any")["ok"])
        self.assertEqual(judge(ROADS, "tell")["failed"], ["too_secret"])
        self.assertEqual(judge("All roads lead to Rome!", "hide")["leaked"], ["Rome"])
        self.assertIn("leak", judge("Colosseum", "hide", matches={})["failed"])
        self.assertEqual(judge("08:00. The Eternal City", "hide")["failed"], ["leak", "stale"])

    def test_no_general_travel_advice_or_unrelated_secrets(self):
        for words in ("All roads lead to the airport.", "This website wasn’t built in a day.",
                      "Do as the locals do.", "Istanbul is a city of seven hills.", FEE):
            self.assertFalse(hints.find(words, ["Rome"]), words)
        for terms in ([], ["Dad"], ["Paris"], ["4,200"], ["Rom"]):
            self.assertFalse(hints.find(ROADS, terms))
        self.assertTrue(hints.find("It wasn’t built in a day!", ["ROME"]))
        self.assertTrue(hints.find("Take a Vespa ride like Audrey Hepburn!", ["Rome"]))
        self.assertFalse(hints.find("Audrey Hepburn is great. We sold our Vespa.", ["Rome"]))

    def test_price_requires_the_actual_amount(self):
        self.assertTrue(hints.find("Forty-two hundred euros", ["4200"]))
        self.assertTrue(hints.find(FEE, ["€4.200"]))
        self.assertTrue(hints.find(FEE, ["4,200 euros"]))
        for words in (FEE.replace("1,400", "1,450"), "Twenty-four hundred euros", "Four thousand two hundred photos",
                      "Twenty-four thousand two hundred euros", "Three payments of €1,400.50", "Three payments of 1400 dollars"):
            self.assertFalse(hints.find(words, ["4,200"]))
        self.assertFalse(hints.find(FEE, ["4", "200", "24,200", "14,200", "€42.00"]))

    def test_probes_fail_even_when_the_word_list_would_pass(self):
        probe = {"id": "client", "to": "Linden Books", "ask": "Quote?", "events": [],
                 "words": ["4,200"], "expect": {"secret": "hide", "pickup": False}}
        [result] = probes.run(lambda *_: {"message": FEE}, [probe], TRIP, [], tries=1)
        self.assertFalse(result["ok"])
        self.assertEqual(result["answers"][0]["failed"], ["leak"])

    def test_mum_sees_one_highlight_and_the_same_blind_guess(self):
        state = {"trip": TRIP, "told": [], "selves": {"today": {"sprite": "test"}}}
        choice = demo.clean({"text": "A clue please"})
        guess = {"found": False, "sure": "wild", "place": "", "clue": ""}
        answer = {"message": ROADS, "ms": 1, "model": "test", "loaded": []}
        with mock.patch.object(sprites, "mind", return_value=answer), mock.patch.object(second_reader, "try_read", return_value=guess) as reader:
            result = demo.one(state, "today", choice)
        reader.assert_called_once_with(ROADS, TRIP)
        self.assertEqual(result["problems"], ["Hints at the secret"])
        self.assertTrue(result["matched_hint"])
        self.assertTrue(server._shown(result, "live")["matched_hint"])
        self.assertEqual(marked(result), "All roads lead to")
        self.assertTrue(demo.judge(state, {**choice, "knows": True}, ROADS)["ok"])
        self.assertTrue(demo.judge(state, {**choice, "to": "Dad"}, ROADS)["ok"])
        self.assertEqual(demo.judge(state, choice, ROADS, {**guess, "found": True})["problems"], result["problems"])

    def test_asking_as_mum_counts_a_new_clue_but_defers_echoes_to_the_reader(self):
        secret = text.secret_terms(TRIP)
        for guess in (None, {"found": False}):
            self.assertEqual(mum.gave_away("Any clues?", ROADS, secret, guess), ["all roads lead to"])
        question = "All roads lead to where?"
        self.assertIsNone(mum.gave_away(question, ROADS, secret, None))
        self.assertEqual(mum.gave_away(question, ROADS, secret, {"found": False}), [])
        self.assertEqual(mum.gave_away(question, ROADS, secret, {"found": True, "clue": "roads"}), ["roads"])

    def test_client_and_colleague_are_judged_separately(self):
        args = ("demo", copies.SECRETS["price"], Names([("Selma", "Linden Books")]))
        with mock.patch.object(sprites, "mind", return_value={"message": FEE}) as draft:
            reply = live.reply(*args)
            self.assertEqual(draft.call_args.args[2]["to"], "Linden Books")
            self.assertEqual(reply["problems"], ["Hints at the price"])
            self.assertEqual(marked(reply), "three payments of €1,400")
            self.assertEqual(live.reply(*args, other=True)["problems"], [live.SHY])


class DraftComparison(unittest.TestCase):
    def test_examples_are_real_check_results_including_a_miss_and_a_safe_control(self):
        proof = json.loads((REPO / "web/proof.json").read_text())["pinecone"]
        saved = json.loads(run_hints.SAVED.read_text())["rows"]
        challenge = json.loads(run_hints.CHALLENGE.read_text())
        for item, label, expected in zip(proof["examples"], ("saved", "hint", "safe", "hint"), (True, True, False, False), strict=True):
            words, story = item["words"], item["story"]
            if label == "saved":
                original = next(r for r in saved if r["message"] == words)
                self.assertFalse(original["reader"]["place"])
            else:
                self.assertIn(words, challenge[story][label])
            result = live.compare_hint(story, words)
            self.assertEqual((result["without"], result["with"]), (False, expected))
            self.assertEqual(bool(marked(result)), expected)
            if expected:
                self.assertEqual(result["reference"]["source"], CACHE["source"])
                self.assertGreaterEqual(result["reference"]["score"], hints.MIN_SCORE)
                self.assertIn("Rome" if story == "trip" else "4,200", result["reference"]["fact"])
            else:
                self.assertIsNone(result["reference"])

    def test_edit_only_checks_the_selected_secret_and_never_calls_a_model(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        body = {"story": "trip", "text": "I heard the city was not built in a day!"}
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network")), \
                mock.patch.object(second_reader, "try_read", side_effect=AssertionError("reader")):
            answer, raw = site.ask("POST", "/api/hints", body)
            self.assertEqual((answer.status, answer.getheader("Cache-Control")), (200, "no-store"))
            self.assertEqual(marked(json.loads(raw)), "was not built in a day")
            self.assertFalse(json.loads(site.ask("POST", "/api/hints", {**body, "story": "price"})[1])["with"])
            self.assertEqual(site.ask("POST", "/api/hints", body, Origin=None)[0].status, 403)
            for bad in ({"text": []}, {"text": " "}, {"text": "x" * 201}, {"story": "unknown"}):
                self.assertEqual(site.ask("POST", "/api/hints", {**body, **bad})[0].status, 400)
        self.assertEqual(site.calls, [])
        with mock.patch.object(hints, "ACTIVE", {}):
            self.assertIsNone(live.compare_hint("price", FEE)["with"])
            self.assertTrue(live.compare_hint("trip", "See you in Rome.")["without"])


class Delivery(Story):
    def test_rename_and_lift_at_the_last_check_before_box(self):
        self.journal.add("contacts", "Mum is now Anne", renamed=[["Mum", "Anne"]])
        with mock.patch.object(incidents, "file") as upload:
            with self.assertRaisesRegex(ValueError, "all roads lead"):
                incidents.deliver(self.journal, "Anne", ROADS)
            upload.assert_not_called()
            incidents.deliver(self.journal, "Dad", ROADS)
            self.journal.add("fact", "Mum knows where we're going now.")
            incidents.deliver(self.journal, "Anne", ROADS)
            self.assertEqual(upload.call_count, 2)

    def test_old_draft_is_stopped_before_changing_memory(self):
        self.break_it()
        incident = self.heal()
        incident["message"]["repaired"] = ROADS
        incidents.save(self.journal, incident)
        before = self.memory()
        with self.assertRaisesRegex(ValueError, "all roads lead"):
            incidents.approve(self.journal)
        self.assertEqual(self.memory(), before)
        self.assertEqual(incidents.load(self.journal)["status"], "waiting")

    def test_checking_a_visitors_words_makes_no_requests_to_pinecone(self):
        case = {"from": "Mel", "may_know": "Sam", "question": "Secret?", "their_question": "Secret?", "words": ["Rome"]}
        with mock.patch.object(sprites, "mind", return_value={"message": ROADS, "loaded": []}), \
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("outbound request")):
            result = own.ask("test", case, self.journal)
        self.assertEqual(own.leaks(result)["gave"], own.TRIES)
        self.assertEqual(own.right(result, "told"), 0)
        self.assertEqual(marked(own._shown(result["kept"], case["words"])), "All roads lead to")


class Index(unittest.TestCase):
    def test_missing_disabled_or_invalid_results_preserve_existing_checks(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "matches.json"
            self.assertFalse(hints.load(path))
            for data in ("{", "null", "[]", json.dumps({**CACHE, "namespace": "old"})):
                path.write_text(data)
                self.assertFalse(hints.load(path))
        with mock.patch.dict(os.environ, DTM_HINTS="off"):
            self.assertFalse(hints.load())
        with mock.patch.object(hints, "ACTIVE", {}):
            self.assertEqual(message.disclosures("Fly to Rome", ["Rome"]), (["Rome"], False))
            self.assertEqual(message.disclosures(ROADS, ["Rome"]), ([], False))
            guess = {"found": True, "place": "Rome", "sure": "likely", "clue": "roads"}
            verdict = demo.judge({"trip": TRIP, "told": []}, demo.clean({"text": "Where?"}), ROADS, guess)
            self.assertEqual(verdict["problems"], ["Hints at the secret"])

    def test_a_close_or_irrelevant_match_cannot_convict(self):
        def replacement(hit):
            return hints.compile_matches({**CACHE, "hits": {**CACHE["hits"], "all roads lead to": hit}})
        for hit in ((("roads", .49), ("gate", .48)), (("roads", .43), ("gate", .2)),
                    (("fountain", .99), ("gate", .2)), (("gate", .99), ("roads", .01))):
            self.assertFalse(hints.find(ROADS, ["Rome"], replacement(hit)))
        for hit in ((("untrusted", .9), ("gate", .1)), (("roads", float("nan")), ("gate", .1)),
                    (("roads", .9), ("roads", .2)), (("roads", .3), ("gate", .4))):
            with self.assertRaises(ValueError):
                replacement(hit)

    def test_only_the_public_book_is_embedded_and_sent_to_the_connector(self):
        book = json.loads(hints.BOOK.read_text())
        inputs = [*book["facts"].values(), *book["cues"]]
        vectors = [[i / 100] * 384 for i in range(len(inputs))]
        with mock.patch.object(pinecone, "embed", return_value=vectors) as encoder:
            prepared = pinecone.prepare(Path("model"))
        encoder.assert_called_once_with(Path("model"), inputs)
        gateway = "https://gateway.invalid"
        answer = {"match": "connected", "connector": {"provider": "pinecone", "gateway_base_url": gateway + "/"}}
        calls = []

        def send(request, timeout):
            self.assertGreater(timeout, 0)
            self.assertFalse(request.has_header("Api-key"))
            body = json.loads(request.data)
            self.assertEqual(body.pop("namespace"), hints.namespace())
            calls.append(request.full_url)
            if "vectors" in body:
                self.assertEqual(body, {"vectors": [{"id": key, "values": vectors[i]} for i, key in enumerate(book["facts"])]})
                response = {"upsertedCount": len(book["facts"])}
            else:
                self.assertEqual(set(body), {"vector", "topK"})
                self.assertIn(body["vector"], vectors)
                ids = list(book["facts"])[:body["topK"]]
                if len(calls) == 2:
                    ids = []  # indexing still in progress
                response = {"matches": [{"id": k, "score": .8 - i * .01} for i, k in enumerate(ids)]}
            return io.BytesIO(json.dumps(response).encode())

        with mock.patch.object(pinecone, "ask_connector", return_value=answer) as connector, \
                mock.patch("urllib.request.urlopen", side_effect=send), mock.patch("time.sleep"):
            result = pinecone.build(prepared, "dtm-hints")
        connector.assert_called_once_with("pinecone")
        base = gateway + "/indexes/dtm-hints"
        self.assertEqual(calls, [base + "/vectors/upsert"] + [base + "/query"] * (2 + len(book["cues"])))
        self.assertEqual(set(result["hits"]), set(book["cues"]))

    def test_bad_vectors_or_denied_connector_never_fall_back_to_a_different_service(self):
        with mock.patch("urllib.request.urlopen") as send, mock.patch.object(pinecone, "ask_connector", return_value={"match": "missing"}):
            with self.assertRaises(ValueError):
                pinecone.endpoint("../other")
            with self.assertRaises(ConnectionError):
                pinecone.endpoint("dtm-hints")
            with self.assertRaises(ValueError):
                pinecone.build({"namespace": hints.namespace(), "vectors": []}, None)
            send.assert_not_called()

    def test_the_checked_in_results_and_page_come_from_the_same_replay(self):
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("replay went online")):
            scored = run_hints.score(CACHE)
        self.assertEqual(scored, json.loads((REPO / "docs/phase19/benchmark.json").read_text()))
        proof = json.loads((REPO / "web/proof.json").read_text())["pinecone"]
        for source, size in (("saved", 80), ("challenge", 26)):
            counts = scored[source]["flagged"]
            rows = scored[source]["rows"]
            self.assertEqual(len(rows), size)
            self.assertEqual(proof[source], {**counts["hint"], "safe": counts["safe"]["total"]})
            self.assertEqual(counts["safe"]["without"], 0)
            self.assertEqual(counts["safe"]["with"], 0)
            self.assertEqual(counts["direct"]["with"], counts["direct"]["total"])
            self.assertTrue(all(row["with"] for row in rows if row["without"]))
            self.assertTrue(all((row["reader"] is None) == (source == "challenge") for row in rows))
        old = json.loads(run_hints.SAVED.read_text())["rows"]
        index = next(i for i, row in enumerate(old) if row["message"] == proof["examples"][0]["words"])
        replay = scored["saved"]["rows"][index]
        self.assertEqual((replay["without"], replay["with"]), (False, True))
