"""Offline checks. All votes, invites and repairs here live in temporary directories."""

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
from tests.test_phase12 import DONE, TICKET, TYPED

STUDY = {"consent": True}
VOTE = {"kept": "no", "told": "yes", "useful": "unsure"}
FINISHED = {**DONE, "after": {"ok": True}, "gave": {"broken": {"gave": 3, "came": 3}},
            "replies": {"asked": "What happened?", "kept": ["Ask again"] * 3, "told": ["90 euros"] * 3}}


class Counts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.book = reviews.Reviews(self.folder)

    def begin(self, study=STUDY, typed=TYPED, take=lambda: None):
        return self.book.admit(study, typed, take)

    def test_consent_two_readers_and_a_valid_invite_are_checked_before_spending(self):
        take = mock.Mock(return_value="day")
        for opt in (False, {}, {"consent": 1}, {**STUDY, "invite": ""}, {**STUDY, "invite": "a" * 32}):
            with self.subTest(opt), self.assertRaises(ValueError):
                self.begin(opt, take=take)
        with self.assertRaises(ValueError):
            self.begin(typed={**TYPED, "other": ""}, take=take)
        take.assert_not_called()
        opt = {**STUDY, "invite": self.book.invite()}
        self.assertEqual(self.begin(opt, take=take), (None, "day"))
        self.assertEqual(self.book.totals()["invited"]["started"], 0)
        trial, why = self.begin(opt)
        self.assertIsNone(why)
        self.assertTrue(trial)
        with self.assertRaises(ValueError):
            self.begin(opt)
        self.assertEqual(self.book.totals()["invited"]["outcomes"]["unfinished"], 1)

    def test_there_is_no_vote_for_an_unfinished_or_unreviewable_run(self):
        for status, outcome in (("stopped", "stopped"), ("refused", "refused"), ("healthy", "no_repair"), ("unrepaired", "no_repair"),
                                ("wrong", "incomplete")):
            trial, _ = self.begin()
            done = {"status": status, "after": {"ok": False} if outcome == "incomplete" else None}
            self.assertIsNone(self.book.finish(trial, done))
            with self.assertRaises(ValueError):
                self.book.finish(trial, FINISHED)
        self.begin()
        r = self.book.totals()["open"]
        self.assertEqual((r["started"], r["eligible"], r["reviewed"]), (6, 0, 0))
        self.assertEqual(r["outcomes"], dict(unfinished=1, refused=1, stopped=1, no_repair=2, incomplete=1, passed=0, wrong=0, shy=0))

    def test_both_failing_and_passing_replies_can_be_judged(self):
        for status in ("shy", "wrong", "waiting"):
            trial, _ = self.begin()
            receipt = self.book.finish(trial, {**FINISHED, "repaired": status == "waiting", "status": status})
            if status != "shy":
                self.book.submit({**VOTE, "receipt": receipt, "kept": "yes" if status == "wrong" else "no"})
        r = reviews.Reviews(self.folder).totals()["open"]
        self.assertEqual((r["eligible"], r["reviewed"], r["both"], r["disputed"]), (3, 2, 1, 1))
        self.assertEqual(r["useful"], {"yes": 0, "no": 0, "unsure": 2})
        self.assertEqual(r["broken"], {"detected": 3, "checked": 3})

    def test_unused_links_remain_in_denominator_and_missing_answers_do_not_count_as_safe(self):
        with mock.patch.object(reviews.time, "time", return_value=1):
            self.book.invite()
        self.book.invite()
        trial, _ = self.begin({**STUDY, "invite": self.book.invite()})
        receipt = self.book.finish(trial, {**FINISHED, "gave": {"broken": {"gave": 0, "came": 0}}})
        self.book.submit({"receipt": receipt, "kept": "yes", "told": "yes", "useful": "yes"})
        result = self.book.totals()["invited"]
        self.assertEqual((result["links_created"], result["started"], result["reviewed"], result["ready"]), (3, 1, 1, 1))
        self.assertEqual(result["broken"], {"detected": 0, "checked": 0})

    def test_one_vote_even_on_simultaneous_retries(self):
        receipt = self.book.finish(self.begin()[0], FINISHED)
        vote = {**VOTE, "receipt": receipt}
        for invalid in ({"kept": 1}, {"told": ["yes"]}, {"other": "secret"}, {"receipt": TICKET}, {"useful": "maybe"}):
            with self.assertRaises(ValueError):
                self.book.submit({**vote, **invalid})

        def try_again(_):
            try:
                self.book.submit(vote)
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(5) as pool:
            self.assertEqual(sum(pool.map(try_again, range(6))), 1)
        self.assertEqual(self.book.totals()["open"]["reviewed"], 1)

    def test_expired_invitation_and_receipt(self):
        with mock.patch.object(reviews.time, "time", return_value=1):
            code = self.book.invite()
            receipt = self.book.finish(self.begin()[0], FINISHED)
        with self.assertRaises(ValueError):
            self.begin({**STUDY, "invite": code})
        with self.assertRaises(ValueError):
            self.book.submit({**VOTE, "receipt": receipt})
        self.assertEqual(self.book.totals()["open"]["reviewed"], 0)

    def test_only_six_complete_unmarked_replies_are_reviewable(self):
        plan = {"their_question": "Where?"}
        after = {k: [{"message": str(n), "found": ["private"]} for n in range(3)] for k in ("kept", "told")}
        self.assertEqual(own._replies(after, plan), {"asked": "Where?", "kept": ["0", "1", "2"], "told": ["0", "1", "2"]})
        after["told"][0] = {"error": "no answer"}
        self.assertIsNone(own._replies(after, plan))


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
    def test_an_invitation_lasts_one_run_and_reconnecting_repeats_nothing(self):
        self.post("/owner/invite", {}, 401)
        login, _ = self.ask("POST", "/owner/login", {"password": test_phase3.SECRET})
        code = self.post("/owner/invite", {}, cookie=login.getheader("Set-Cookie").split(";")[0])["invite"]
        body = {**self.body, "study": {**STUDY, "invite": code}}
        done = self.post("/api/repair", body)
        receipt = done["study"]["receipt"]
        self.assertEqual(done["replies"], FINISHED["replies"])
        self.assertEqual(self.post("/api/repair", {"kind": body["kind"], "ticket": TICKET, "again": True}), done)
        self.post("/api/repair", body, 400)
        self.post("/api/reviews", {**VOTE, "receipt": TICKET}, 400)
        self.post("/api/reviews", {**VOTE, "receipt": receipt}, 403, Origin=None)
        # A new visitor can run before the previous reader finishes. They get no review.
        normal = self.post("/api/repair", {**self.body, "ticket": "another-very-long-ticket"})
        self.assertNotIn("study", normal)
        self.assertNotIn("replies", normal)
        self.post("/api/reviews", {**VOTE, "receipt": receipt})
        self.post("/api/reviews", {**VOTE, "receipt": receipt}, 400)
        answer, raw = self.ask("GET", "/api/reviews")
        self.assertEqual(answer.getheader("Cache-Control"), "no-store")
        counts = json.loads(raw)
        self.assertEqual((counts["invited"]["reviewed"], counts["open"]["started"]), (1, 0))
        saved = b"".join(f.read_bytes() for f in self.live.folder.iterdir())
        for private in ("bike", "euros", "Sister", code, TICKET, receipt):
            self.assertNotIn(private, raw)
            self.assertNotIn(private.encode(), saved)

    @mock.patch.object(live, "_awake", lambda: None)
    def test_unreadable_counts_do_not_disable_normal_demo_or_claim_zero(self):
        path = self.live.reviews.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"broken")
        self.assertEqual(self.ask("GET", "/api/reviews")[0].status, 502)
        self.assertTrue(self.post("/api/repair", self.body)["repaired"])
        self.assertEqual(path.read_bytes(), b"broken")
