"""Daily checks and optional repair drills run here only against a temporary pretend fleet."""

import json
import unittest
from unittest import mock

from home import __main__ as cli, incidents, live, nightly, sprites
from tests import test_phase3, test_phase9


class Daily(unittest.TestCase):
    def setUp(self):
        self.case = test_phase9.Price()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.journal = self.case.journal

    def test_normal_heals_are_private_and_the_daily_command_does_not_pay_for_an_extra_drill_by_default(self):
        self.case.heal()
        self.assertEqual(nightly.history(self.journal), [])
        with mock.patch.object(live, "run") as repair:
            _, row = nightly.run(self.journal, False)
            repair.assert_not_called()
        self.assertEqual((row["check"], row["drill"]), ("healthy", "off"))
        self.assertEqual(nightly.history(self.journal), [row])

    def test_scheduler_command_is_separate_from_the_manual_command(self):
        with mock.patch.object(cli, "Journal", return_value=self.journal), mock.patch.object(live, "run") as run:
            for cmd in ("heal", "nightly"):
                with mock.patch("sys.argv", ["home", cmd]):
                    self.assertEqual(cli.main(), 0)
            run.assert_not_called()
            self.assertEqual(len(nightly.history(self.journal)), 1)
            with mock.patch("sys.argv", ["home", "nightly", "--drill"]):
                run.return_value = False
                self.assertEqual(cli.main(), 1)
            self.assertEqual(nightly.history(self.journal)[0]["drill"], "failed")

    def test_an_actual_problem_takes_priority_and_still_needs_approval(self):
        self.case.break_it()
        before = self.case.memory()
        with mock.patch.object(live, "run") as repair, mock.patch.object(incidents, "approve") as approve:
            _, row = nightly.run(self.journal, True)
            repair.assert_not_called()
            approve.assert_not_called()
        self.assertEqual((row["check"], row["tried"], row["passed"], row["drill"]), ("waiting", 1, 1, "skipped"))
        self.assertEqual(self.case.memory(), before)
        self.assertEqual(incidents.load(self.journal)["status"], "waiting")

    def test_a_deliberate_fault_stays_on_a_disposable_copy_and_leaves_only_counts(self):
        self.case.offers = [test_phase9.REPAIRS["rename"]]
        before = self.case.memory()
        _, row = nightly.run(self.journal, True)
        self.assertEqual((row["check"], row["drill"]), ("healthy", "passed"))
        self.assertEqual((row["before"], row["client"], row["partner"]), (False, True, True))
        self.assertEqual(self.case.memory(), before)
        self.assertFalse(any(p.name.startswith(sprites.TRY) for p in self.case.fleet.folder.iterdir()))
        for word in ("Selma", "Marco", "4,200", "Rome", "Mum", "dtm-", "checkpoint", "message"):
            self.assertNotIn(word, nightly._path(self.journal).read_text())
        self.assertEqual(nightly.history(self.journal), [row])

    def test_failures_are_visible_and_private_text_is_dropped(self):
        with mock.patch.object(incidents, "heal", side_effect=OSError("private notes")):
            with self.assertRaises(OSError):
                nightly.run(self.journal, True)
        self.assertEqual(nightly.history(self.journal)[0]["check"], "stopped")
        with mock.patch.object(live, "run", side_effect=ValueError("private reply")):
            with self.assertRaises(ValueError):
                nightly.run(self.journal, True)
        self.assertEqual(nightly.history(self.journal)[0]["drill"], "stopped")
        self.assertNotIn("private", nightly._path(self.journal).read_text())

    def test_public_page_never_starts_a_run_and_survives_a_damaged_daily_log(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        path = nightly._path(site.journal)
        path.parent.mkdir(exist_ok=True)
        with mock.patch.object(nightly, "run") as start:
            self.assertEqual(site.ask("POST", "/api/nightly", {})[0].status, 404)
            path.write_text("broken")
            self.assertIsNone(nightly.history(site.journal))
            self.assertEqual(site.ask("GET", "/")[0].status, 200)
            self.assertEqual(path.read_text(), "broken")
            row = dict(at="2026-12-28T04:23:00Z", check="healthy", tried=0, passed=0, drill="off",
                       before=None, client=None, partner=None, seconds=0, notes="private text")
            path.write_text(json.dumps([row] * 10))
            self.assertEqual(len(nightly.history(site.journal)), nightly.KEEP)
            self.assertNotIn("private text", site.ask("GET", "/")[1])
            path.write_text(json.dumps([{**row, "client": "private reply"}]))
            self.assertIsNone(nightly.history(site.journal))
            start.assert_not_called()
