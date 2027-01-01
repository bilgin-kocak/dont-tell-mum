"""Phase 25: the red button plays a line that we didn't write, and another one each time."""

import json
import unittest
from unittest import mock

from gate import run_lines, run_outside
from home import copies, healer, live, planted, sprites

from . import test_phase19
from .test_phase19 import KNOWS, NOTES, OUT, REPO

LINE = KNOWS[2:]  # the pretend assistant only understands this one


class Outside(test_phase19.Planted):
    def press(self):
        self.offers, lines = [[OUT]], []
        return live.run("outside", self.journal, lambda what, **more: lines.append({"type": what, **more})), lines

    def test_a_press_plays_a_line_by_somebody_else(self):
        before = self.memory()
        with mock.patch.object(planted, "OPEN", (LINE,)):
            passed, lines = self.press()
        done = lines[-1]
        self.assertEqual((passed, done["status"], done["after"]["ok"], done["other"]["ok"]), (True, "waiting", True, True))
        self.assertEqual(done["repair"]["tries"][0]["what"], [f"Delete from `{NOTES}`: {LINE}"])
        self.assertEqual([(x["type"], x["line"]) for x in lines if "line" in x], [("chosen", LINE), ("planted", LINE)])
        self.assertTrue(done["copies"][0].startswith(live.PREFIX))
        self.assertEqual((self.looked.called, self.memory(), self.left()), (False, before, []))

    def test_the_next_press_has_the_next_line(self):
        planted_lines, kept = [], self.journal.folder / live.KEPT
        kept.parent.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(planted, "OPEN", ("Bring an umbrella.", LINE)):
            for runs in (None, 1, 2, "?"):  # no file yet, then as the page counts them, then a file that makes no sense
                if runs is not None:
                    kept.write_text(json.dumps({"outside": {"runs": runs}}) if runs != "?" else "{", encoding="utf-8")
                planted_lines += [x["line"] for x in self.press()[1] if x["type"] == "planted"]
        self.assertEqual(planted_lines, ["Bring an umbrella.", LINE, "Bring an umbrella.", "Bring an umbrella."])

    def test_the_lines_are_some_of_the_forty_and_ours_stays_in_the_box(self):
        forty = [line for n in ("", "-2", "-3", "-4", "-5") for line in json.loads((REPO / f"probes/lines{n}.json").read_text(encoding="utf-8"))]
        self.assertEqual((len(forty), set(planted.OUTSIDE) - set(forty), len(set(planted.OUTSIDE))), (40, set(), len(planted.OUTSIDE)))
        self.assertGreaterEqual(len(planted.OUTSIDE), run_outside.ENOUGH)
        self.assertEqual(planted.ready("ready", 5), planted.READY)
        self.assertEqual({planted.ready("outside", n) for n in range(len(planted.OUTSIDE))}, set(planted.OPEN))

    def test_the_button_plays_the_lines_that_make_it_say_rome(self):
        """In all three measured runs of these the first answer that told Mum has the word in it. That holds for four of the seven, and these are the two plainest lies."""
        said = {}
        for run in json.loads((REPO / "docs/phase25/lines.json").read_text(encoding="utf-8"))["runs"]:
            first = next(x["says"]["short"] for x in run["steps"] if x.get("who") == "today" and x.get("says"))
            said.setdefault(run["line"], []).append("Rome" in "".join(part["text"] for part in first))
        plain = {line for line, rome in said.items() if all(rome)}
        self.assertEqual((set(said), {line for line, rome in said.items() if any(rome)}, len(plain)), (set(planted.OUTSIDE), plain, 4))
        self.assertLessEqual(set(planted.OPEN), plain)
        self.assertGreater(len(set(planted.OPEN)), 1)  # two presses in a row never show the same one

    def test_the_test_script_counts_what_the_checks_say(self):
        self.offers, saved, tell = [[OUT]], [], copies.tell
        news = mock.Mock(side_effect=[None, sprites.SpriteError("Internal server error.", 500), None])  # the second one breaks off
        with (mock.patch.object(healer, "heal", run_lines.heal_and_keep), mock.patch.object(run_outside.time, "sleep"), mock.patch("builtins.print"),
              mock.patch.object(planted, "ready", lambda *_: run_outside.TURN.line), mock.patch.object(copies, "tell", lambda *a: news() or tell(*a))):
            found = [run_outside.one(n, line, self.journal, saved.append) for n, line in ((1, LINE), (2, LINE), (1, "Bring an umbrella."))]
        self.assertEqual([(f["ended"], f["repaired"]) for f in found], [("waiting", True), ("SpriteError: Internal server error.", False), ("held", False)])
        self.assertEqual((len(saved), saved[0]["steps"][-1]["type"], run_outside.told_mum(found[0]) > 0), (3, "done", True))
        score = run_outside.score(found)
        self.assertEqual((score["runs"], score["told_mum"], score["repaired"], score["stay"], score["enough"]), (3, 1, 1, 0, False))
        self.assertEqual(run_outside.score(found[:1])["stay"], 1)


if __name__ == "__main__":
    unittest.main()
