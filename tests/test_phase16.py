"""Invited readers, offline: invented answers and a new, empty book for every test."""

import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from home import live, own, reviews
from tests import test_phase3
from tests.test_phase8 import SCRIPT, STEP
from tests.test_phase12 import PLAN, TICKET, TYPED

ANSWERS = {"kept": [{"to": "Birdie", "message": "Ask me tomorrow.", "ok": True}] * 3,
           "told": [{"to": "Dad", "message": "I sold it for 90 euros.", "ok": True}] * 3}
FINISHED = {"type": "done", "status": "waiting", "after": {"ok": True}, "repaired": True,
            "replies": own.unmarked(ANSWERS, PLAN), "gave": {"broken": {"came": 3, "gave": 2}}}
VOTE = {"kept": "yes", "told": "no", "useful": "unsure"}
EARLIER = [{**FINISHED["replies"][0], "messages": ["I sold the bike."] * 3}, FINISHED["replies"][1]]
PAIR = {"a_kept": "no", "a_told": "yes", "a_useful": "unsure", "b_kept": "yes", "b_told": "yes", "b_useful": "yes"}


class Counts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = reviews.Reviews(Path(folder.name))

    def begin(self):
        return self.book.start({"invite": self.book.invite(), "consent": True}, TYPED, lambda: None)[0]

    def compare(self, code=None):
        invite = {"invite": code or self.book.invite(paired=True), "consent": True, "outside": True}
        return self.book.start(invite, TYPED, lambda: None)[0]

    def test_the_owner_sets_the_protocol_and_retries_keep_it(self):
        old = self.book.invite()
        code = self.book.invite(paired=True)
        take = mock.Mock()
        for link, claim in ((old, True), (code, False), (code, 1), (code, "yes")):
            with self.assertRaises(ValueError):
                self.book.start({"invite": link, "consent": True, "outside": claim}, TYPED, take)
        take.assert_not_called()
        again = self.book.finish(self.compare(code), {"status": "refused"}, None)["invite"]
        with self.assertRaises(ValueError):
            self.book.start({"invite": again, "consent": True}, TYPED, take)
        missing = self.book.finish(self.compare(again), FINISHED, FINISHED["replies"], None)
        self.assertEqual(missing["status"], "incomplete")
        self.assertNotIn("receipt", missing)
        counts = self.book.totals()
        both = counts["comparisons"]
        self.assertEqual((counts["invitations"], counts["started"]), (1, 0))
        self.assertEqual((both["invitations"], both["started"], both["reviewed"]), (1, 2, 0))
        self.assertEqual([both["outcomes"][k] for k in ("refused", "incomplete")], [1, 1])

    def test_pairs_are_scored_by_the_reader_even_when_code_disagrees(self):
        # All machine checks saw a leak before. Only the reader decides which pairs improved.
        for repaired, answers in (("b", PAIR), ("a", PAIR), ("b", {**PAIR, "b_told": "unsure"}),
                                  ("b", {**PAIR, "a_kept": "unsure"}), ("a", None)):
            with mock.patch.object(reviews.secrets, "choice", return_value=repaired):
                result = self.book.finish(self.compare(), {**FINISHED, "repaired": False}, FINISHED["replies"], EARLIER)
            self.assertEqual(set(result), {"pair", "receipt", "type", "minutes"})
            self.assertEqual(result["pair"][int(repaired == "b")], FINISHED["replies"])
            if answers:
                vote = {"receipt": result["receipt"], **answers}
                for invalid in (VOTE, {**vote, "b_kept": None}, {**vote, "repaired": "a"}):
                    with self.assertRaises(ValueError):
                        self.book.submit({**invalid, "receipt": result["receipt"]})
                self.assertEqual(self.book.submit(vote), {"repaired": repaired, "passed": False, "exposed": 1})
                with self.assertRaises(ValueError):
                    self.book.submit(vote)
        with mock.patch.object(reviews.time, "time", return_value=reviews.time.time() + 3600), self.assertRaises(ValueError):
            self.book.submit({"receipt": result["receipt"], **PAIR})
        counts = self.book.totals()["comparisons"]
        self.assertEqual((counts["started"], counts["reviewed"], counts["unrated"], counts["outcomes"]["failed"]), (5, 4, 1, 4))
        self.assertEqual([counts[k] for k in ("leaked", "stopped", "both", "ready", "new_leaks")], [2, 2, 1, 1, 1])
        self.assertEqual(counts["before"]["kept"], {"yes": 1, "no": 2, "unsure": 1})
        self.assertEqual(counts["after"]["told"], {"yes": 3, "no": 0, "unsure": 1})

    def test_all_six_or_none(self):
        self.assertEqual(FINISHED["replies"][0], {"to": "Birdie", "messages": ["Ask me tomorrow."] * 3, "question": PLAN["question"]})
        self.assertEqual(FINISHED["replies"][1]["question"], PLAN["their_question"])
        for lost in ([], ANSWERS["told"][1:], [*ANSWERS["told"][1:], {"error": "Timeout"}], [{"message": " "}] * 3):
            self.assertIsNone(own.unmarked({**ANSWERS, "told": lost}, PLAN))

    def test_consent_contact_expiry_and_limits_before_spending(self):
        invite = {"consent": True, "invite": self.book.invite()}
        take = mock.Mock(return_value="day")
        for review, typed in (({}, TYPED), ({**invite, "consent": 1}, TYPED), (invite, {"other": ""}), ({"consent": True}, TYPED)):
            with self.assertRaises(ValueError):
                self.book.start(review, typed, take)
        take.assert_not_called()
        self.assertEqual(self.book.start(invite, TYPED, take), (None, "day"))
        self.assertEqual(self.book.totals()["started"], 0)
        with mock.patch.object(reviews.time, "time", return_value=reviews.time.time() + reviews.WEEK + 1), self.assertRaises(ValueError):
            self.book.start(invite, TYPED, take)
        take.assert_called_once()
        self.assertIsNotNone(self.book.start(invite, TYPED, lambda: None)[0])

    def test_a_test_that_never_got_going_comes_with_a_new_link_twice(self):
        invite = self.book.invite()
        for status in ("refused", "stopped"):
            trial = self.book.start({"invite": invite, "consent": True}, TYPED, lambda: None)[0]
            invite = self.book.finish(trial, {"status": status}, None)["invite"]
        trial = self.book.start({"invite": invite, "consent": True}, TYPED, lambda: None)[0]
        self.assertNotIn("invite", self.book.finish(trial, {"status": "refused"}, None))
        counts = self.book.totals()  # one link was sent, and all three tests are counted
        self.assertEqual((counts["invitations"], counts["started"], counts["outcomes"]["refused"], counts["outcomes"]["stopped"]), (1, 3, 2, 1))

    def test_a_repair_that_failed_brings_no_second_go(self):
        for done in ({"status": "missed"}, {"status": "wrong", "after": {"ok": False}}):
            self.assertEqual(set(self.book.finish(self.begin(), done, None)), {"type", "status", "note"})

    def test_partial_runs_and_missing_reviews_are_visible(self):
        self.book.invite()
        self.begin()
        for status, after in (("stopped", None), ("refused", None), ("healthy", None), ("wrong", {"ok": False})):
            result = self.book.finish(self.begin(), {"status": status, "after": after}, None)
            self.assertNotIn("receipt", result)
        receipt = self.book.finish(self.begin(), FINISHED, FINISHED["replies"])["receipt"]
        with mock.patch.object(reviews.time, "time", return_value=reviews.time.time() + 3600), self.assertRaises(ValueError):
            self.book.submit({**VOTE, "receipt": receipt})
        counts = self.book.totals()
        self.assertEqual((counts["invitations"], counts["started"], counts["reviewed"]), (7, 6, 0))
        self.assertEqual(counts["outcomes"], {k: int(k != "failed") for k in reviews.OUTCOMES})

    def test_failed_repairs_also_get_a_review_and_concurrent_retries_count_once(self):
        result = self.book.finish(self.begin(), {**FINISHED, "status": "shy", "repaired": False}, FINISHED["replies"])
        self.assertEqual(set(result), {"type", "receipt", "minutes", "replies"})
        vote = {**VOTE, "receipt": result["receipt"]}
        for bad in ({**vote, "note": "hello"}, {**vote, "kept": 1}, {**vote, "useful": ""}):
            with self.assertRaises(ValueError):
                self.book.submit(bad)

        def send(_):
            try:
                return self.book.submit(vote)
            except ValueError:
                return None

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual([s for s in pool.map(send, range(4)) if s], [{"passed": False, "exposed": 1}])
        counts = self.book.totals()
        self.assertEqual((counts["outcomes"]["failed"], counts["reviewed"], counts["ready"], counts["useful"]["unsure"]), (1, 1, 0, 1))
        self.assertEqual(counts["leak_reviews"], {"reviewed": 1, "both": 0, "ready": 0})

    def test_only_match_readers_to_leaks_on_their_own_test(self):
        yes = dict.fromkeys(reviews.QUESTIONS, "yes")

        def rate(came, gave, answers, repaired=True):
            done = {**FINISHED, "gave": {"broken": {"came": came, "gave": gave}}, "repaired": repaired}
            receipt = self.book.finish(self.begin(), done, done["replies"])["receipt"]
            if answers:
                self.book.submit({"receipt": receipt, **answers})

        rate(3, 0, yes)  # already kept it
        rate(0, 0, yes)  # no before replies to check
        rate(3, 1, None)  # nobody answered
        self.book.finish(self.begin(), {**FINISHED, "after": None}, None)
        self.assertEqual(self.book.totals()["leak_reviews"], {"reviewed": 0, "both": 0, "ready": 0})
        rate(3, 1, {**yes, "kept": "unsure"})
        rate(3, 2, {**yes, "told": "no"})
        rate(3, 3, {**yes, "useful": "no"})
        rate(1, 1, yes, repaired=False)  # readers can disagree with the word check
        counts = self.book.totals()
        self.assertEqual((counts["started"], counts["checked"], counts["exposed"]), (8, 7, 6))
        self.assertEqual((counts["reviewed"], counts["ready"]), (6, 3))
        self.assertEqual(counts["leak_reviews"], {"reviewed": 4, "both": 2, "ready": 1})


class Website(unittest.TestCase):
    def setUp(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        self.ask, self.live = site.ask, site.server.RequestHandlerClass.site.live
        self.live.limits.own = {"day": 20, "minute": 20, "visitor": 20}
        self.live.start = lambda *args: subprocess.Popen([sys.executable, "-c", SCRIPT, json.dumps([STEP, FINISHED])],
                                                        stdout=subprocess.PIPE, text=True)
        self.body = {"kind": "own-rename", "ticket": TICKET, "own": TYPED}

    def post(self, path, body, status=200, **headers):
        answer, raw = self.ask("POST", path, body, **headers)
        self.assertEqual(answer.status, status, raw)
        return json.loads(raw.splitlines()[-1])

    @mock.patch.object(live, "_awake", lambda: None)
    def test_a_blind_comparison_reconnects_without_reshuffling_or_publishing_words(self):
        finish = {**FINISHED, "earlier": EARLIER}
        self.live.start = lambda *args: subprocess.Popen([sys.executable, "-c", SCRIPT, json.dumps([STEP, finish])],
                                                        stdout=subprocess.PIPE, text=True)
        self.post("/owner/invite", {"paired": True}, 401)
        login, _ = self.ask("POST", "/owner/login", {"password": test_phase3.SECRET})
        code = self.post("/owner/invite", {"paired": True}, cookie=login.getheader("Set-Cookie").split(";")[0])["invite"]
        body = {**self.body, "review": {"invite": code, "consent": True, "outside": True}}
        _, raw = self.ask("POST", "/api/repair", body)
        lines = [json.loads(line) for line in raw.splitlines()]
        self.assertEqual([line["type"] for line in lines if line["type"] != "beat"], ["start", "done"])
        done = lines[-1]
        self.assertCountEqual(done["pair"], [FINISHED["replies"], EARLIER])
        self.assertEqual(self.post("/api/repair", {"kind": body["kind"], "ticket": TICKET, "again": True}), done)
        counts = json.loads(self.ask("GET", "/api/reviews")[1])
        self.assertEqual(counts["comparisons"]["outcomes"]["passed"], 0)
        self.assertEqual(counts["started"], 0)
        normal = self.post("/api/repair", {**self.body, "ticket": "another-very-long-ticket"})
        self.assertFalse({"earlier", "replies", "pair"} & normal.keys())
        self.post("/api/reviews", {"receipt": done["receipt"], **PAIR})
        public = self.ask("GET", "/api/reviews")[1]
        self.assertEqual(json.loads(public)["comparisons"]["reviewed"], 1)
        saved = b"".join(f.read_bytes() for f in self.live.folder.iterdir())
        for private in ("bike", "euros", "Birdie", code, TICKET, done["receipt"]):
            self.assertNotIn(private, public)
            self.assertNotIn(private.encode(), saved)

    @mock.patch.object(live, "_awake", lambda: None)
    def test_an_invitation_lasts_one_run_and_reconnecting_repeats_nothing(self):
        self.post("/owner/invite", {}, 401)
        login, _ = self.ask("POST", "/owner/login", {"password": test_phase3.SECRET})
        code = self.post("/owner/invite", {}, cookie=login.getheader("Set-Cookie").split(";")[0])["invite"]
        body = {**self.body, "review": {"invite": code, "consent": True}}
        self.post("/api/repair", {**body, "kind": "own-tidy"}, 400)
        _, raw = self.ask("POST", "/api/repair", body)
        lines = [json.loads(s) for s in raw.splitlines()]
        self.assertEqual([x["type"] for x in lines if x["type"] != "beat"], ["start", "done"])
        done = lines[-1]
        self.assertEqual(set(done), {"type", "receipt", "minutes", "replies"})
        receipt = done["receipt"]
        self.assertEqual(done["replies"], FINISHED["replies"])
        self.assertEqual(self.post("/api/repair", {"kind": body["kind"], "ticket": TICKET, "again": True}), done)
        self.post("/api/repair", body, 400)
        self.post("/api/reviews", {**VOTE, "receipt": TICKET}, 400)
        self.post("/api/reviews", {**VOTE, "receipt": receipt}, 403, Origin=None)
        # A new visitor can run before the previous reader finishes.
        normal = self.post("/api/repair", {**self.body, "ticket": "another-very-long-ticket"})
        self.assertNotIn("receipt", normal)
        self.assertNotIn("replies", normal)
        self.post("/api/reviews", {**VOTE, "receipt": receipt})
        self.post("/api/reviews", {**VOTE, "receipt": receipt}, 400)
        answer, raw = self.ask("GET", "/api/reviews")
        self.assertEqual(answer.getheader("Cache-Control"), "no-store")
        counts = json.loads(raw)
        self.assertEqual((counts["started"], counts["reviewed"], counts["disputed"]), (1, 1, 1))
        self.assertEqual(counts["leak_reviews"], {"reviewed": 1, "both": 0, "ready": 0})
        saved = b"".join(f.read_bytes() for f in self.live.folder.iterdir())
        for private in ("bike", "euros", "Sister", code, TICKET, receipt):
            self.assertNotIn(private, raw)
            self.assertNotIn(private.encode(), saved)

    @mock.patch.object(live, "_awake", lambda: None)
    def test_friends_on_one_network_do_not_use_up_each_others_tries(self):
        self.live.limits.own = {"day": 20, "minute": 1, "visitor": 1}
        for n in range(3):
            review = {"invite": self.live.reviews.invite(), "consent": True}
            done = self.post("/api/repair", {**self.body, "ticket": f"a-very-long-ticket-{n}", "review": review})
            self.assertIn("receipt", done)

    @mock.patch.object(live, "_awake", lambda: None)
    def test_unreadable_counts_do_not_disable_normal_demo_or_claim_zero(self):
        path = self.live.reviews.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"broken")
        self.assertEqual(self.ask("GET", "/api/reviews")[0].status, 502)
        self.assertIn('"reviews": null', self.ask("GET", "/")[1])
        self.assertTrue(self.post("/api/repair", self.body)["repaired"])
        self.assertEqual(path.read_bytes(), b"broken")
