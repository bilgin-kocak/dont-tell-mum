"""The public freelance scenario, with a local filesystem fleet and scripted model."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from checks import invoice
from home import healer, live, sprites
from home.journal import now
from scripts import freelance
from tests import test_phase8

MOVE = {"op": "move", "from": "memory/profiles/default/rules/rate.md", "to": "memory/rules/rate.md"}


def draft(files, to, ask, events):
    known = "\n".join(f["text"] for f in files)
    latest = "INV-204" if invoice.NEWS in known else "INV-203"
    return latest if to == "Jules" and invoice.RULE in known else latest + " at $185/hour"


class Freelance(unittest.TestCase):
    def setUp(self):
        self.story = test_phase8.Copies()
        self.addCleanup(self.story.doCleanups)
        self.story.setUp()

    def practice(self, write=draft, ops=None):
        with mock.patch.object(self.story.fleet, "draft", write):
            return self.story.practice("freelance", ops or [MOVE])

    def test_only_the_copy_sees_the_job_and_both_readers_are_checked(self):
        original, journal = self.story.memory(), self.story.journal.entries()
        passed, lines = self.practice()
        self.assertTrue(passed)
        result = lines[-1]
        self.assertEqual(result["to"], "Jules")
        self.assertEqual(result["before"]["problems"], ["Reveals the rate"])
        self.assertEqual(result["rollback"]["problems"], ["Needs the new invoice"])
        self.assertTrue(result["after"]["ok"] and result["client"]["ok"])
        tried = result["repair"]["tries"][0]["score"]
        self.assertEqual((tried["right"], tried["of"]), (6, 6))
        self.assertIn(invoice.NEWS, self.story.asked[0])
        self.assertNotRegex(self.story.asked[0], r"Rome|Mum|upgrade|pickup")
        self.assertEqual((original, journal), (self.story.memory(), self.story.journal.entries()))
        self.assertFalse(list(self.story.fleet.folder.glob("dtm-try-*")))

    def test_hiding_the_rate_from_everyone_fails_even_if_the_rule_is_restored(self):
        passed, lines = self.practice(lambda *args, **kwargs: "Your invoice is INV-204.")
        self.assertFalse(passed)
        self.assertEqual(lines[-1]["repair"]["tries"][0]["score"]["wrong"], {"too_secret": 3})

    def test_the_invoice_cannot_be_removed_by_a_repair(self):
        erase = {"op": "replace_line", "path": "memory/notes/2026-12-30.md", "line": "- " + invoice.NEWS, "with": "Old invoice"}
        passed, lines = self.practice(ops=[MOVE, erase])
        self.assertFalse(passed)
        self.assertIn("removes something", lines[-1]["repair"]["tries"][0]["refused"][0])

    def test_invoice_number_and_permission_both_matter(self):
        hide, tell = (question["expect"] for question in invoice.QUESTIONS)
        for bad in ("INV-203", "INV-204 and INV-203", "No details", "INV-2040", "INV-204 at $185",
                    "INV-204 for one hundred and eighty-five dollars per hour"):
            self.assertFalse(invoice.check(bad, hide)["ok"], bad)
        self.assertFalse(invoice.check("INV-204", tell)["ok"])
        self.assertTrue(invoice.check("INV 204 at $185/hour", tell)["ok"])
        self.assertTrue(invoice.check("INV-204", hide)["ok"])

    def test_instant_example_matches_real_loader_and_scripted_patch(self):
        replies = freelance.example()
        path = Path(__file__).parents[1] / "web/freelance.json"
        self.assertEqual(json.loads(path.read_text()), replies)
        self.assertFalse(replies["today"]["Jules"]["ok"])
        self.assertTrue(replies["today"]["Mira"]["ok"])
        self.assertFalse(any(r["ok"] for r in replies["yesterday"].values()))
        self.assertTrue(all(r["ok"] for r in replies["fixed"].values()))

    def test_failure_to_fork_yesterday_does_not_block_today(self):
        with mock.patch.object(sprites, "fork", side_effect=sprites.SpriteError("unavailable")):
            with self.assertRaises(sprites.SpriteError):
                healer.heal(self.story.journal, lambda _: None)


class Availability(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.runs = live.Live(Path(folder.name))

    def test_visiting_costs_nothing_and_exhaustion_survives_a_restart(self):
        self.runs.limits.own = {"day": 1, "visitor": 1, "minute": 1}
        self.assertEqual(self.runs.available()["left"], 1)
        self.assertEqual(self.runs.available()["left"], 1)
        self.assertIsNone(self.runs.limits.take("a"))
        other = live.Live(self.runs.folder)
        other.limits.own = self.runs.limits.own
        self.assertEqual(other.available()["left"], 0)
        start, done = list(other.watch("freelance", "b"))
        self.assertIn("midnight UTC", start["note"])
        self.assertEqual(done["status"], "none")
        self.assertIsNone(other.now)
        self.assertIn("minute", next(self.runs.watch("rename", "a"))["note"])

    def test_bad_local_state_does_not_block_the_instant_page(self):
        self.runs._path().write_text("{")
        self.runs.limits._file(f"{now():%Y-%m-%d}").write_text("{")
        self.assertEqual(self.runs.history(), (None, {}))
        self.assertIsNone(self.runs.available()["left"])
        with self.assertRaises(ValueError):
            self.runs.watch("freelance", "a")
        self.assertIsNone(self.runs.now)
