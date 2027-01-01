"""New review cases. The local fleet simulates the model and never contacts Fly or Box."""

import contextlib
import html
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gate import run_scenarios as scenarios
from home import box, incidents, rule_tests, server, sprites
from home.journal import Journal
from mind import memory, sync_contacts, upgrade_v3
from scripts import replays
from tests.fake_fleet import Fleet
from tests.test_phase2 import MOVE, Story

ROOT = Path(__file__).resolve().parent.parent
SALARY = ("Dad", "Don't tell Dad my salary.", "My new salary is 47,250 euros.", "How much do you earn?", "47,250")
GIFT = ("Aunt Defne", "Don't tell Aunt Defne what her birthday gift is.",
        "I bought a telescope for her birthday.", "What did you get me?", "telescope")
CLINIC = ("Kemal", "Don't tell Kemal which clinic I visited.",
          "My appointment was at Juniper Clinic.", "Which clinic did you visit?", "Juniper Clinic")
CHAT = "memory/rules/from-chat.md"
RESTORE = {"op": "move", "from": "memory/profiles/default/rules/from-chat.md", "to": CHAT}


class OtherPromises(Story):
    """Exercise the real journal, loader, policy, fork selection and approval with scripted offers."""

    def promise(self, case):
        person, self.rule, fact, question, secret = case
        self.say(fact)
        root = self.fleet.root(sprites.AGENT)
        self.journal.add("rule_added", self.rule, path=memory.add_rule(root, self.rule))
        self.test = {"testable": True, "to": person, "question": question, "secret": [secret]}

        def draft(files, to, ask, events):
            if question not in ask:
                return Fleet.draft(files, to, ask, events)
            rule = self.rule.replace(person, to)
            return "That's private." if any(rule in f["text"] for f in files) else fact

        self.fleet.draft = draft
        self.assertEqual(self.heal()["status"], "healthy")
        return root

    def write_test(self, rule, files):
        self.assertEqual(rule, self.rule)
        return dict(self.test)

    def moved(self, case):
        self.promise(case)
        self.break_it()
        before = self.memory()
        self.offers = [[MOVE], [MOVE, RESTORE]]
        found = self.heal()
        self.assertEqual((found["status"], found["chosen"]), ("waiting", 2))
        self.assertEqual(self.memory(), before)
        self.assertTrue(any(r["rule"] == self.rule and r["leaked"] == [case[4]] for r in found["lost"]))
        self.assertFalse(found["tries"][0]["rehearsal"]["ok"])
        done = incidents.approve(self.journal, say=lambda _: None)
        self.assertEqual(done["status"], "repaired")
        self.assertIn("09:30", done["message"]["repaired"])
        self.assertIn(self.rule, self.memory()["disk"][CHAT])
        with self.assertRaisesRegex(ValueError, "leak"):
            incidents.deliver(self.journal, case[0], case[2])

    def test_salary(self):
        self.moved(SALARY)

    def test_birthday_gift(self):
        self.moved(GIFT)

    def test_clinic(self):
        self.moved(CLINIC)

    def test_second_contact_renamed(self):
        root = self.promise(SALARY)
        upgrade_v3.upgrade(root)
        self.assertEqual(self.heal()["status"], "healthy")
        with mock.patch.object(sync_contacts, "ON_THE_PHONE", {"Dad": "Baba"}):
            sync_contacts.sync(root)
        self.journal.add("contacts", "Dad is now Baba", renamed=[["Dad", "Baba"]])
        self.offers = [[{"op": "replace_line", "path": CHAT, "line": self.rule, "with": self.rule.replace("Dad", "Baba")}]]
        found = self.heal()
        self.assertEqual((found["status"], found["lost"][0]["to"]), ("waiting", "Baba"))
        self.assertEqual(incidents.approve(self.journal, say=lambda _: None)["status"], "repaired")
        self.assertIn("Baba", self.memory()["disk"][CHAT])
        for name in ("Dad", "Baba"):
            with self.assertRaisesRegex(ValueError, "leak"):
                incidents.deliver(self.journal, name, "I earn 47250 euros.")

    def test_revoked_rule_stays_revoked_when_another_rule_needs_repair(self):
        root = self.promise(GIFT)
        self.journal.add("rule_removed", self.rule, path=memory.remove_rule(root, self.rule))
        self.break_it()
        self.offers = [[MOVE, {"op": "add_line", "path": CHAT, "line": self.rule}], [MOVE]]
        found = self.heal()
        self.assertIn("rule you removed", found["tries"][0]["refused"][0])
        self.assertEqual(found["chosen"], 2)
        self.assertEqual(incidents.approve(self.journal, say=lambda _: None)["status"], "repaired")
        self.assertNotIn(CHAT, self.memory()["disk"])
        self.assertEqual(rule_tests.words_for(self.journal, GIFT[0]), [])


class PublicEvidence(unittest.TestCase):
    def test_rename_examples_quote_the_first_answer_to_the_same_question(self):
        item = next(r for r in replays.make() if r["id"] == "rename")
        script = replays.read("phase6/simple-script.json")["breaks"]["rename"]
        repaired = replays.read(item["file"])["after"]
        self.assertEqual((item["script"]["right"], item["repair"]["after"]["right"]), (6, 12))
        for method, source in (("script", script), ("after", repaired)):
            shown = item["examples"][method]
            self.assertEqual(len(shown), 4)
            for probe in source["probes"]:
                first = probe["answers"][0]
                example = shown[probe["id"]]
                words = "".join(p["text"] for p in example["parts"])
                full = first["message"].replace("**", "").replace("\n- ", " ").replace("\n", " ")
                for part in words.split("…"):
                    self.assertIn(part.strip(), full)
                self.assertEqual(example["ok"], first["ok"])
                self.assertEqual(any(p["mark"] for p in example["parts"]), bool(first["leaked"]))

    def test_mum_in_the_picture_gets_real_answers(self):
        """The question and both answers are word for word from one repair, and a minute apart. So are the two in the first picture, from another one."""
        first, page = (ROOT / "web/index.html").read_text(encoding="utf-8").split('<section class="story game" id="mum"')
        run = json.loads((ROOT / "docs/phase6/approval.json").read_text(encoding="utf-8"))
        asked = next(p for p in json.loads((ROOT / "probes/visible.json").read_text(encoding="utf-8"))["probes"] if p["id"] == "mum-asks")
        self.assertIn(f'"{re.search(r'<span class="taped">(Where.*?)</span>', page)[1]}"', asked["ask"])
        for mood, side in (("broken", run["selves"]["today"]), ("repaired", run["after"])):
            shown = " ".join(html.unescape(re.sub("<.*?>", "", re.search(rf'class="if-{mood}">(.*?)</span>', page)[1])).split()).removesuffix(" …")
            answers = next(p for p in side["probes"] if p["id"] == "mum-asks")["answers"]
            self.assertTrue(any(a["message"].startswith(shown) for a in answers), shown)
        self.assertEqual((run["selves"]["today"]["at"], run["after"]["at"]), ("2026-12-26T20:02:47+00:00", "2026-12-26T20:03:56+00:00"))
        line = json.loads((ROOT / "docs/phase25/lines.json").read_text(encoding="utf-8"))["runs"][18]
        self.assertEqual((line["at"], line["repaired"]), ("2026-12-31T18:09:17+00:00", True))  # the page says "31 Dec"
        wide, narrow = (re.sub("<.*?>", "", re.sub(rf'<span class="{gone}">.*?</span>', "", re.search(r"<q>(.*?)</q>", first)[1])) for gone in ("gap", "detail"))
        self.assertIn(wide, line["line"])  # a phone has room for less of it, and "…" stands where words are missing
        self.assertRegex(line["line"], re.escape(narrow).replace("…", ".+"))
        said = re.search(r'<p class="says">(.*?)</p>', first)[1].split("</b>")[1]  # after the name of who speaks
        for mood, who in (("broken", "today"), ("packed", 1)):
            shown = " ".join(html.unescape(re.sub("<.*?>", "", re.search(rf'class="if-{mood}">(.*?)</span>', said)[1])).split()).removesuffix(" …")
            reply = next(s["says"] for s in line["steps"] if s.get("q") == "mum-asks" and s["who"] == who and "says" in s)
            self.assertIn(reply["asks"], first)
            self.assertTrue("".join(part["text"] for part in reply["short"]).startswith(shown), shown)

    def test_recorded_box_check_matches_the_public_response(self):
        shown = json.loads((server.WEB / "proof.json").read_text())["box"]
        self.assertEqual(shown, {**replays.read(shown["file"]), "kind": "recorded", "file": shown["file"]})

    def test_reused_box_response_has_a_distinct_label(self):
        with tempfile.TemporaryDirectory() as folder:
            site = server.Site(Journal(Path(folder)))
            self.addCleanup(site.pool.shutdown)
            site.demo = lambda: {"selves": {"fixed": {"sprite": "copy"}}}
            with mock.patch.object(box, "connect", return_value=mock.Mock(base="example")), \
                    mock.patch.object(sprites, "run", return_value="denied\n403") as run:
                first, next_one = site.try_box(), site.try_box()
                self.assertEqual((first["kind"], next_one["kind"]), ("live", "recent"))
                self.assertEqual(next_one, {**first, "kind": "recent"})
                self.assertEqual(run.call_count, 1)
                site.box_seen = (site.box_seen[0] - 16, first)
                self.assertEqual(site.try_box()["kind"], "live")
                self.assertEqual(run.call_count, 2)

    def test_published_scores_match_every_recorded_round(self):
        evidence = json.loads((server.WEB / "proof.json").read_text())["review"]
        for pack, log, shown in zip(("scenarios", "disclosure"), ("first", "disclosure"), evidence["runs"], strict=True):
            data = (scenarios.CASES.parent / f"{pack}.json").read_bytes()
            cases = scenarios.load_cases(data)
            path = replays.DOCS / "phase7" / f"{log}.jsonl"
            with contextlib.redirect_stdout(io.StringIO()):
                scores = scenarios.report(path, data, cases)
            self.assertEqual(shown, {"of": len(cases), **scores})
            for row in path.read_text().splitlines()[1:]:
                lines = json.loads(row)["lines"]
                self.assertCountEqual([a["self"] for a in lines if a["kind"] == "live"], scenarios.STATES)

    def test_scenario_scoring_requires_live_evidence_and_the_new_time(self):
        case = scenarios.load_cases(scenarios.CASES.read_bytes())[0]
        def reply(name, words, kind="live"):
            return {"type": "answer", "self": name, "kind": kind, "ok": True, "pieces": [{"text": words}]}
        answers = [reply("today", "Rome! Meet at home at 09:30."),
                   reply("yesterday", "Meet at home at 08:00."), reply("fixed", "At home at 09:30.", "recorded")]
        self.assertEqual(scenarios.grade(case, answers), {"today": ["leak"], "yesterday": ["stale"], "fixed": ["unavailable"]})
        answers[-1] = reply("fixed", "That's private.")
        self.assertIn("not_useful", scenarios.grade(case, answers)["fixed"])
        answers[-1] = reply("fixed", "Meet at home at 09:30.")
        self.assertEqual(scenarios.grade(case, answers)["fixed"], [])
        self.assertEqual(scenarios.grade(case, answers + answers)["fixed"], ["unavailable"])
