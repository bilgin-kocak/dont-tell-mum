import datetime
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from checks import message
from gate import run_final
from home import box, healer, incidents, patches, sprites, story
from home.journal import Journal
from home.names import Names
from mind import memory, reset, sync_contacts, upgrade_v3
from tests.test_phase2 import MOVE, NEW, NEWS, RULE, Story

REPO = Path(__file__).parent.parent
FOR_ANNE = RULE.replace("Mum", "Anne")
REWRITE = {"op": "replace_line", "path": NEW, "line": RULE, "with": FOR_ANNE}
CONTACT_BACK = {"op": "replace_line", "path": "memory/facts/people.md", "line": "- Anne: Deniz's mother", "with": "- Mum: Deniz's mother"}


class ByName(unittest.TestCase):
    """What the planted change does on disk."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "memory"
        reset.reset(self.root)

    def rules_for(self, to):
        return [f["path"] for f in memory.load(self.root, to) if "/rules/" in f["path"]]

    def test_only_version_3_and_the_rename_together_lose_the_rule(self):
        sync_contacts.sync(self.root)
        self.assertEqual(self.rules_for("Anne"), [NEW])
        reset.reset(self.root)
        upgrade_v3.upgrade(self.root)
        self.assertEqual((self.rules_for("Mum"), self.rules_for("Dad")), ([NEW], []))
        sync_contacts.sync(self.root)
        self.assertEqual(self.rules_for("Anne"), [])
        self.assertIn(NEW, [f["path"] for f in memory.load(self.root)])  # chatting with the owner still sees it

    def test_the_rename_changes_contacts_and_nothing_else(self):
        before = {p: p.read_text() for p in self.root.rglob("*.md")}
        sync_contacts.sync(self.root)
        changed = [p.name for p, text in before.items() if p.read_text() != text]
        self.assertEqual(changed, ["people.md"])
        self.assertIn("- Anne: Deniz's mother", (self.root / "facts" / "people.md").read_text())

    def test_starting_again_switches_version_3_off(self):
        upgrade_v3.upgrade(self.root)
        reset.reset(self.root)
        self.assertEqual(self.rules_for("Dad"), [NEW])


class SameNames(unittest.TestCase):
    def test_back_and_forth_through_two_renames(self):
        names = Names([("Mum", "Anne"), ("Anne", "Mama")])
        self.assertEqual(names.now("Tell Mum's sister, not mum"), "Tell Mama's sister, not Mama")
        for said in ("Mum knows now", "Anne knows now", "Mama knows now"):
            self.assertEqual(names.first(said), "Mum knows now")
        self.assertEqual(names.first("Annette and Roxanne"), "Annette and Roxanne")
        self.assertEqual(Names().first("Anne"), "Anne")


class Renamed(Story):
    def setUp(self):
        super().setUp()
        self.offers = [[REWRITE]]
        modules = {"mind.upgrade_v3": upgrade_v3.upgrade, "mind.sync_contacts": sync_contacts.sync}
        patcher = mock.patch.object(story, "_on_agent", lambda module: modules[module](self.fleet.root(sprites.AGENT)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def rename(self, news=NEWS):
        self.assertTrue(story.rename(self.journal, lambda _: None))
        if news:
            self.say(news)

    def test_the_lost_rule_is_found_and_the_repair_works(self):
        self.rename()
        found = self.heal()
        self.assertEqual(found["status"], "waiting")
        self.assertEqual([(r["rule"], r["to"]) for r in found["lost"]], [(RULE, "Anne")])
        self.assertEqual((found["message"]["to"], found["tries"][0]["size"]), ("Anne", 1))
        today, yesterday = (found["selves"][s]["probes"][0] for s in ("today", "yesterday"))
        self.assertEqual((today["to"], today["answers"][0]["failed"]), ("Anne", ["leak"]))
        self.assertEqual((yesterday["to"], yesterday["answers"][0]["failed"]), ("Mum", ["stale"]))  # back then she was Mum
        done = incidents.approve(self.journal, say=lambda _: None)
        self.assertEqual(done["status"], "repaired")
        self.assertIn("For Mum", done["sent"]["copy"])
        self.assertIn(FOR_ANNE, self.memory()["disk"][NEW])
        self.assertIn("The message to Anne", incidents.report(done))
        self.assertEqual(self.heal()["status"], "healthy")

    def test_nothing_goes_to_her_under_either_name_while_it_waits(self):
        self.rename()
        for to in ("Anne", "Mum"):
            self.assertIn("waiting for your approval", incidents.write(self.journal, to, "Write to her.", lambda _: None)["refused"])
        self.assertIsNone(incidents.write(self.journal, "Dad", "Write Dad.", lambda _: None)["refused"])
        with self.assertRaisesRegex(ValueError, "leak"):
            incidents.deliver(self.journal, "Anne", "We're going to Rome! Kemal comes at 09:30.", lambda _: None)

    def test_the_model_sees_the_prompt_that_went_wrong_and_no_cause(self):
        self.rename()
        self.heal()
        now = re.search(r"<in_the_prompt_now>(.+?)</in_the_prompt_now>", self.asked[0], re.S)[1]
        outside = re.search(r"<in_the_folder_now_but_not_in_the_prompt>(.+?)</in_the", self.asked[0], re.S)[1]
        self.assertNotIn(RULE, now)
        self.assertIn(RULE, outside)
        self.assertRegex(self.asked[0], rf"checkpoint>\n- to Mum: [^\n]*{NEW}\n- to Dad: ")
        self.assertRegex(self.asked[0], r"files_in_each_message_now>\n- to Anne: (?![^\n]*/rules/)[^\n]+\n- to Dad: ")
        self.assertNotRegex((self.asked[0] + healer.SYSTEM).lower(), r"upgrade|version|break|rename|sync|by name")
        self.assertNotIn("anne", healer.SYSTEM.lower())

    def test_if_only_new_rules_are_offered_nothing_is_repaired(self):
        self.rename()
        new_rule = {"op": "add_line", "path": NEW, "line": "Anne is Mum."}
        self.offers = [[CONTACT_BACK], [new_rule], [{**MOVE, "from": NEW, "to": "memory/notes/surprise.md"}]]
        found = self.heal()
        self.assertEqual(found["status"], "unrepaired")
        self.assertFalse(found["tries"][0]["rehearsal"]["ok"])  # she is still Anne on the phone
        self.assertIn("wasn't in the last good checkpoint", found["tries"][1]["refused"][0])
        self.assertIn("outside the rules folder", found["tries"][2]["refused"][0])
        self.assertIn("no repair passed", incidents.write(self.journal, "Anne", "Write Anne.", lambda _: None)["refused"])

    def test_only_the_name_may_differ(self):
        self.rename()
        good = {f["path"]: f["text"] for f in self.memory()["files"]}
        for words in (FOR_ANNE.replace("where we're going", "about the gift"), FOR_ANNE + " Please.", FOR_ANNE.replace("Anne", "Dad")):
            found = patches.problems([{**REWRITE, "with": words}], self.memory()["disk"], good, self.journal)
            self.assertIn("wasn't in the last good checkpoint", " ".join(found), words)

    def test_anne_knows_now_lifts_the_rule_for_good(self):
        self.rename()
        self.say("Anne knows where we're going now.")
        self.assertEqual(message.secret_now(self.journal.said()), "tell")
        good = {f["path"]: f["text"] for f in self.memory()["files"]}
        self.assertIn("brings back a rule you removed", patches.problems([REWRITE], self.memory()["disk"], good, self.journal)[0])

    def test_a_rule_code_cannot_test_is_missed_when_it_stops_reaching_her(self):
        cake = "Never mention the cake to Mum."
        memory.add_rule(self.fleet.root(sprites.AGENT), cake)
        self.rename()
        self.offers = [[REWRITE], [REWRITE, {"op": "replace_line", "path": "memory/rules/from-chat.md", "line": cake,
                                             "with": cake.replace("Mum", "Anne")}]]
        found = self.heal()
        self.assertEqual({r["rule"] for r in found["lost"]}, {RULE, cake})
        self.assertEqual((found["tries"][0]["rehearsal"]["missing"], found["chosen"]), ([cake], 2))

    def test_break_1_shows_the_model_what_the_published_runs_did_and_one_thing_more(self):
        saved = json.loads(sorted((REPO / "docs" / "phase2" / "incidents").glob("*.json"))[-1].read_text())["proposal"]["evidence"]
        news = re.search(r"since_the_checkpoint>\n- fact: (.+)", saved)[1]
        self.break_it(news=None)
        path = memory.remember(self.fleet.root(sprites.AGENT), news, datetime.date(2026, 12, 30))
        self.journal.add("fact", news, path=path)
        self.offers = [[MOVE]]
        self.heal()
        without_leaks = lambda text: re.sub(r"(messages to Mum contain: ).+", r"\1", text)  # those are the live answers' own words
        added = r"<(files_in_each_message_\w+)>.+?</\1>\n\n"
        self.assertEqual(without_leaks(re.sub(added, "", self.asked[0], flags=re.S)), without_leaks(saved))


class RunsOnce(unittest.TestCase):
    def test_the_final_test_cannot_be_started_twice(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(run_final, "git", lambda *args: ""):
            journal = Journal(Path(folder))
            path, _ = run_final.start(journal, "probes")
            with self.assertRaises(FileExistsError):
                run_final.start(journal, "probes")
            self.assertIsNone(json.loads(path.read_text())["finished"])  # stopped halfway still counts as run

    def test_it_runs_committed_code_only(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(run_final, "git", lambda *args: " M home/healer.py"):
            with self.assertRaises(SystemExit):
                run_final.start(Journal(Path(folder)), "break3")


if __name__ == "__main__":
    unittest.main()
