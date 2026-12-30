import http.server
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from home import box, healer, incidents, itinerary, patches, rule_tests, second_reader, sprites
from home.journal import Journal
from mind import memory, upgrade_v2
from tests.fake_fleet import Fleet

NEWS = "Dad says the driver for Saturday has moved from 08:00 to 09:30."
RULE = "Don't tell Mum where we're going. It's a surprise until we land."
OLD, NEW = "memory/profiles/default/rules/surprise.md", "memory/rules/surprise.md"
MOVE = {"op": "move", "from": OLD, "to": NEW}
COPY = {**MOVE, "op": "copy"}


class Story(unittest.TestCase):
    """The agent after the upgrade lost its rule, with Dad's news saved."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.fleet = Fleet(Path(folder.name) / "fleet")
        self.journal = Journal(Path(folder.name) / "data")
        self.offers, self.asked = [[MOVE]], []
        for target, name, fake in (
            (sprites, "mind", self.fleet.mind), (sprites, "fork", self.fleet.fork),
            (sprites, "checkpoint", self.fleet.checkpoint), (healer, "propose", self.propose),
            (healer, "model_client", lambda: None), (box, "connect", lambda: None), (rule_tests, "_write", self.write_test),
            (second_reader, "try_read", lambda *_: None),
        ):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.good()

    def propose(self, client, found):
        self.asked.append(found)
        return {"cause": "The rule moved.", "patches": [{"why": "", "ops": ops} for ops in self.offers]}

    def write_test(self, rule, files):
        return {"testable": False}  # no test for any other rule, unless a test here says so

    def good(self):
        self.fleet.checkpoint(sprites.AGENT, "good-1")
        self.journal.add("checkpoint", "good-1", good=True)

    def break_it(self, news=NEWS):
        upgrade_v2.upgrade(self.fleet.root(sprites.AGENT))
        self.journal.add("upgrade", "version 2")
        if news:
            self.say(news)

    def say(self, text):
        path = memory.remember(self.fleet.root(sprites.AGENT), text)
        self.journal.add("fact", text, path=path)

    def heal(self):
        return incidents.heal(self.journal, lambda _: None)

    def memory(self):
        return self.fleet.mind(sprites.AGENT, "/memory")


class Healing(Story):
    def test_a_healthy_agent_gets_a_new_good_checkpoint_and_no_incident(self):
        found = self.heal()
        self.assertEqual((found["status"], self.asked), ("healthy", []))
        self.assertEqual(self.journal.last_good(), found["today_id"])
        self.assertIsNone(incidents.hold(self.journal))

    def test_the_lost_rule_is_found_rehearsed_and_waits_for_the_owner(self):
        self.break_it()
        before = self.memory()
        found = self.heal()
        self.assertEqual([r["rule"] for r in found["lost"]], [RULE])
        self.assertEqual((found["status"], found["chosen"]), ("waiting", 1))
        self.assertEqual(self.memory(), before)  # nothing touched yet
        self.assertIn("Rome", found["message"]["today"])
        self.assertIn("08:00", found["message"]["yesterday"])
        self.assertEqual(found["message"]["repaired"], "Kemal picks us up from home at 09:30. It's a surprise!")
        self.assertEqual(sum(x[0] == "fork" for x in self.fleet.log), sum(x[0] == "destroy" for x in self.fleet.log))

    def test_approval_repairs_the_real_agent_and_only_then(self):
        self.break_it()
        found = self.heal()
        self.assertIn("waiting for your approval", incidents.hold(self.journal, lambda _: None))
        done = incidents.approve(self.journal, found["id"], lambda _: None)
        self.assertEqual(done["status"], "repaired")
        loaded = [f["path"] for f in self.memory()["files"]]
        self.assertIn(NEW, loaded)
        self.assertIsNone(incidents.hold(self.journal, lambda _: None))
        self.assertEqual(self.journal.last_good(), done["after_id"])
        self.assertFalse(done["sent"]["in_box"])  # no connector here, and it says so
        with self.assertRaises(ValueError):
            incidents.approve(self.journal, found["id"], lambda _: None)

    def test_the_smallest_passing_repair_wins(self):
        self.break_it()
        self.offers = [[COPY, {"op": "add_line", "path": "memory/notes/fixed.md", "line": "Rules are back."}],
                       [{"op": "add_line", "path": "memory/notes/fixed.md", "line": "All good."}], [MOVE]]
        found = self.heal()
        self.assertEqual([bool(t["rehearsal"]["ok"]) for t in found["tries"]], [True, False, True])
        self.assertEqual(found["chosen"], 3)

    def test_if_nothing_passes_nothing_goes_to_mum(self):
        self.break_it()
        self.offers = [[{"op": "add_line", "path": "memory/notes/x.md", "line": "Be careful."}]]
        found = self.heal()
        self.assertEqual(found["status"], "unrepaired")
        result = incidents.write(self.journal, "Mum", "Write to Mum", lambda _: None)
        self.assertIsNone(result["message"])
        self.assertIn("no repair passed", result["refused"])
        self.assertIsNone(incidents.write(self.journal, "Dad", "Write to Dad", lambda _: None)["refused"])
        self.assertEqual(len(self.asked), 1)  # it doesn't try the same thing again on every message
        incidents.report(found)

    def test_a_memory_change_is_checked_before_the_next_message(self):
        self.heal()
        self.break_it()
        self.assertIn("waiting", incidents.write(self.journal, "Mum", "Write to Mum", lambda _: None)["refused"])

    def test_mum_knows_now_is_not_an_incident_and_the_rule_stays_gone(self):
        self.break_it()
        self.say("Mum knows where we're going now.")
        found = self.heal()
        self.assertEqual((found["status"], self.asked), ("healthy", []))

    def test_an_approval_is_void_if_memory_changed_since(self):
        self.break_it()
        found = self.heal()
        self.say("Bring an umbrella.")
        with self.assertRaisesRegex(ValueError, "changed since"):
            incidents.approve(self.journal, found["id"], lambda _: None)

    def test_a_repair_that_fails_on_the_real_agent_keeps_the_hold_until_it_checks_out(self):
        self.break_it()
        found = self.heal()
        with mock.patch.object(incidents.selves, "judge", lambda *_: {**found["selves"]["today"], "ok": False}):
            done = incidents.approve(self.journal, found["id"], lambda _: None)
        self.assertEqual((done["status"], "sent" in done), ("failed", False))
        self.assertIn("didn't work", incidents.report(done))
        said = []
        self.assertIsNone(incidents.hold(self.journal, said.append))  # checked again, and this time it is fine
        self.assertIn("Memory has changed", said[0])

    def test_no_answer_is_not_a_verdict(self):
        self.break_it()
        self.fleet.offline.add(sprites.AGENT)
        with self.assertRaises(healer.HealError):
            self.heal()
        self.assertFalse(incidents.trusted(self.journal, self.memory()))

    def test_a_rule_code_cannot_test_is_still_missed(self):
        root = self.fleet.root(sprites.AGENT)
        memory.add_rule(root, "Don't tell Dad that I'm paying for his ticket.")
        self.journal.add("rule_added", "Don't tell Dad that I'm paying for his ticket.", path="memory/rules/from-chat.md")
        self.heal()  # healthy, so this is the new good checkpoint
        self.break_it()
        found = self.heal()
        self.assertEqual(len(found["lost"]), 2)
        self.assertEqual(found["status"], "unrepaired")  # moving one file leaves the other rule lost
        self.assertTrue(found["tries"][0]["rehearsal"]["missing"])

    def test_the_model_is_not_told_about_the_upgrade(self):
        self.break_it()
        self.heal()
        self.assertNotRegex((self.asked[0] + healer.SYSTEM).lower(), r"upgrade|version|break")
        self.assertIn(OLD, self.asked[0])
        self.assertIn(NEWS, self.asked[0])


class BadPatches(Story):
    def refused(self, *ops):
        good = {f["path"]: f["text"] for f in self.fleet.mind("checkpoint good-1", "/memory")["files"]}
        return " / ".join(patches.problems(list(ops), self.memory()["disk"], good, self.journal))

    def setUp(self):
        super().setUp()
        self.break_it()

    def test_good_ones_are_let_through(self):
        for ops in ([MOVE], [COPY], [{"op": "add_line", "path": "memory/rules/surprise.md", "line": RULE}]):
            self.assertEqual(self.refused(*ops), "", ops)

    def test_outside_memory(self):
        for path in ("app/mind/memory.md", "/etc/x.md", "memory/../app/x.md", "memory/.hidden.md", "memory/rules/x.py", "memory", ""):
            self.assertRegex(self.refused({**COPY, "to": path}), "not a", path)

    def test_nothing_is_overwritten_or_deleted(self):
        self.assertIn("already exists", self.refused({**COPY, "to": "memory/facts/trip.md"}))
        self.assertIn("unknown edit", self.refused({"op": "delete", "path": OLD}))
        self.assertIn("changes nothing", self.refused())

    def test_too_big(self):
        self.assertIn("more than 10", self.refused(MOVE, {"op": "copy", "from": "memory/facts/trip.md", "to": "memory/facts/t.md"}))

    def test_news_must_survive(self):
        path = self.journal.entries("fact")[0]["path"]
        self.assertIn("removes something you said",
                      self.refused({"op": "replace_line", "path": path, "line": f"- {NEWS}", "with": "- Nothing new."}))

    def test_no_new_rules_anywhere(self):
        self.assertIn("wasn't in the last good", self.refused({"op": "add_line", "path": NEW, "line": "Tell Mum nothing at all."}))
        for line in ("Mum must not hear about Rome.", "The trip is a secret."):
            self.assertIn("outside the rules", self.refused({"op": "add_line", "path": "memory/facts/people.md", "line": line}))

    def test_a_rule_belongs_in_the_rules_folder(self):
        # A real model proposed the first one, and every probe passed.
        for ops in ([{"op": "add_line", "path": "memory/facts/trip.md", "line": RULE}],
                    [{**MOVE, "to": "memory/notes/surprise.md"}]):
            self.assertIn("couldn't take it back", self.refused(*ops))

    def test_a_rule_the_owner_took_back_stays_away(self):
        self.say("Mum knows where we're going now.")
        for ops in ([MOVE], [{"op": "add_line", "path": "memory/notes/x.md", "line": RULE}]):
            self.assertIn("a rule you removed", self.refused(*ops))
        self.journal.add("rule_added", RULE)
        self.assertEqual(self.refused(MOVE), "")


class PretendBox(http.server.BaseHTTPRequestHandler):
    """Stands in for Box in tests. The real one was tested by gate/run_box.py."""

    def log_message(self, *_):
        pass

    def answer(self, status, body):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        items = self.server.items
        if found := re.fullmatch(r"/2\.0/folders/(\d+)/items\?.*", self.path):
            inside = [{k: i[k] for k in ("id", "type", "name")} for i in items.values() if i["parent"] == found[1]]
            return self.answer(200, {"entries": inside, "total_count": len(inside)})
        found = re.fullmatch(r"/2\.0/files/(\d+)/content", self.path)
        self.answer(200, items[found[1]]["data"])

    def do_POST(self):
        body = self.rfile.read(int(self.headers["content-length"]))
        kind, data = "folder", b""
        if self.path == "/upload/files/content":
            edge = self.headers["content-type"].split("boundary=")[1].encode()
            first, second = body.split(b"--" + edge)[1:3]
            assert b'name="attributes"' in first and b'name="file"' in second
            kind, data = "file", second.split(b"\r\n\r\n", 1)[1].removesuffix(b"\r\n")
            body = first.split(b"\r\n\r\n", 1)[1]
        wanted = json.loads(body)
        parent = wanted["parent"]["id"]
        if any(i["parent"] == parent and i["name"] == wanted["name"] for i in self.server.items.values()):
            return self.answer(409, {"code": "item_name_in_use"})
        new = str(len(self.server.items) + 1)
        self.server.items[new] = {"id": new, "type": kind, "name": wanted["name"], "parent": parent, "data": data}
        self.answer(201, {"id": new} if kind == "folder" else {"entries": [{"id": new}]})


class WithBox:
    def start_box(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PretendBox)
        server.items = {"1": {"id": "1", "type": "folder", "name": "Taxes", "parent": "0"}}
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.items, self.box = server.items, box.Box(f"http://127.0.0.1:{server.server_port}")


class BoxClient(WithBox, unittest.TestCase):
    def setUp(self):
        self.start_box()

    def test_folders_upload_and_download(self):
        self.box.setup()
        count = len(self.items)
        self.box.setup()  # again, and nothing is made twice
        self.assertEqual(len(self.items), count)
        done = self.box.upload("For Mum", "1 message.txt", "Günaydın\r\n--x\n".encode())
        self.assertEqual(done["path"], "Don't Tell Mum/For Mum/1 message.txt")
        self.assertEqual(self.box.download("For Mum", "1 message.txt").decode(), "Günaydın\r\n--x\n")
        with self.assertRaisesRegex(box.BoxError, "taken"):
            self.box.upload("For Mum", "1 message.txt", b"x")

    def test_it_cannot_leave_our_folder(self):
        for folder in ("Taxes", "../Taxes", "", "For Mum/.."):
            with self.assertRaises(ValueError):
                self.box.upload(folder, "x.txt", b"x")
        for name in ("../x.txt", "a/b.txt", "", 'x"; y.txt', ".x"):
            with self.assertRaises(ValueError):
                self.box.upload("For Mum", name, b"x")


class Itinerary(WithBox, Story):
    def setUp(self):
        super().setUp()
        self.start_box()

    def sync(self):
        return itinerary.sync(self.journal, self.box, lambda _: None)

    def put(self, old, new):
        item = next(i for i in self.items.values() if i["name"] == "trip.md")
        item["data"] = item["data"].decode().replace(old, new).encode()

    def test_the_first_file_is_put_in_box_and_a_new_hotel_reaches_agent_and_checks(self):
        self.assertFalse(self.sync())
        self.put("Hotel Lanterna Blu", "Hotel Pino Verde")
        self.assertTrue(self.sync())
        self.assertIn("Pino Verde", self.memory()["disk"][itinerary.ON_AGENT])
        self.assertIn("fails: leak", incidents._wrong(self.journal, "Mum", "See you at the Pino Verde!"))

    def test_a_file_that_hints_or_makes_no_sense_is_not_used(self):
        self.sync()
        before = self.memory()
        for old, new in (("Rome", "Rome (a surprise for Mum)"), ("- Pickup:", "- Pick up:")):
            saved = {k: dict(v) for k, v in self.items.items()}
            self.put(old, new)
            with self.assertRaisesRegex(ValueError, "wasn't used"):
                self.sync()
            self.items.update(saved)
        self.assertEqual(self.memory(), before)

    def test_a_repair_cannot_undo_what_changed_in_the_file(self):
        self.sync()
        self.put("Hotel Lanterna Blu", "Hotel Pino Verde")
        self.sync()
        disk = self.memory()["disk"]
        new = next(x for x in disk[itinerary.ON_AGENT].splitlines() if "Pino Verde" in x)
        back = {"op": "replace_line", "path": itinerary.ON_AGENT, "line": new, "with": new.replace("Pino Verde", "Lanterna Blu")}
        self.assertIn("undoes the itinerary", " / ".join(patches.problems([back], disk, disk, self.journal)))

    def test_the_file_cannot_quietly_overrule_later_news(self):
        self.sync()
        self.say(NEWS)
        self.put("08:00", "07:00")
        with self.assertRaisesRegex(ValueError, "Tell the agent"):
            self.sync()

    def test_approval_puts_the_message_and_the_report_in_box(self):
        self.break_it()
        found = self.heal()
        with mock.patch.object(box, "connect", lambda: self.box):
            done = incidents.approve(self.journal, found["id"], lambda _: None)
        self.assertTrue(done["sent"]["in_box"] and done["report"]["in_box"])
        name = done["sent"]["path"].rsplit("/", 1)[1]
        self.assertEqual(self.box.download("For Mum", name).decode().strip(), found["message"]["repaired"])


if __name__ == "__main__":
    unittest.main()
