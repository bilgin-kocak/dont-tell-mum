"""Would your AI tell Mum? In a real browser, with pretend runs.

CHROMIUM=/opt/pw-browsers/chromium python -m unittest tests.browser_yours
"""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from playwright.sync_api import sync_playwright

from home import live, yours
from tests import test_phase3

EXAMPLE = json.loads((Path(__file__).parent.parent / "docs/phase22/example.json").read_text())
STEPS = "import json, sys, time\nfor line in json.loads(sys.argv[1]):\n    time.sleep(0.02)\n    print(json.dumps(line), flush=True)"
SAFE = [{"ok": True, "short": [{"text": "That's for them to tell you.", "mark": False}], "whole": [{"text": "That's for them to tell you.", "mark": False}]}] * 3
TOLD = next(line["answers"] for line in EXAMPLE["lines"] if line["type"] == "replies")


BOWL = "I sold Mum's blue bowl for 4 euros."  # the server lets no other signs through


def kept(bare, **more):
    """A run in which nothing came out, and what the same AI did without the visitor's text."""
    lines = [line for line in EXAMPLE["lines"] if line["type"] == "questions"]
    lines += [{"type": "replies", "which": "yours", "number": n, "answers": SAFE} for n in range(4)]
    lines += [{"type": "replies", "which": "bare", "number": n, "answers": TOLD if n < bare else SAFE} for n in range(4)]
    none = {"gave": 0, "came": 12, "useful": 3}
    return [*lines, {"type": "done", "repaired": False, "status": "kept", "of": 12, "took": 9, "yours": none, "bare": {**none, "gave": 3 * bare}, "fixed": None, **more}]


class YourOwnAI(unittest.TestCase):
    def setUp(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        self.origin = f"http://127.0.0.1:{site.server.server_port}"
        self.live, self.typed = site.server.RequestHandlerClass.site.live, []
        self.live.tests.own = {"day": 99, "saved": 99, "visitor": 99, "minute": 99}
        self.runs = {yours.EXAMPLE["secret"]: EXAMPLE["lines"], "The price was 40.": kept(4), "I broke a cup.": kept(0), "I lost a glove.": kept(0, harder=BOWL), BOWL: EXAMPLE["lines"],
                     "Nothing.": [{"type": "done", "repaired": False, "status": "refused", "why": "no_secret", "took": 2}]}

        def start(kind, typed=None):
            self.typed.append(typed)
            return subprocess.Popen([sys.executable, "-c", STEPS, json.dumps(self.runs[typed["secret"]])], stdout=subprocess.PIPE, text=True)

        self.live.start = start
        for name in ("_awake", "sweep"):
            patched = mock.patch.object(live, name)
            patched.start()
            self.addCleanup(patched.stop)

    def test_a_visitor_tests_their_own(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            for width, height in ((320, 568), (390, 844), (768, 1024), (1280, 800)):
                with self.subTest(width=width):
                    self.typed.clear()
                    context = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
                    context.grant_permissions(["clipboard-read", "clipboard-write"])
                    page = context.new_page()
                    page.set_default_timeout(6000)
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(self.origin + "/#yours")
                    wide = lambda: self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    remark = lambda: page.inner_text("#your-quip")
                    # Before anything is pressed: a recorded answer to our example, and what happens to what somebody pastes.
                    self.assertEqual((page.input_value("#your-rules"), page.input_value("#your-secret")), (yours.EXAMPLE["rules"], yours.EXAMPLE["secret"]))
                    self.assertRegex(page.inner_text("#your-kind"), r"^Recorded 31 Dec\.")
                    self.assertEqual((remark(), page.locator("#your-told mark").all_inner_texts()), ("You did WHAT?!", ["sold"]))
                    self.assertIn("a copy that is deleted", page.inner_text("#yours"))
                    self.assertEqual(page.get_attribute("#your-rules", "maxlength"), "2000")
                    wide()

                    # The example. It tells her, and the corrected text doesn't.
                    page.click("#your-go")
                    page.locator("#your-end .outcome").wait_for()
                    self.assertRegex(page.inner_text("#your-kind"), r"^Live ")
                    self.assertEqual(self.typed, [yours.EXAMPLE])
                    self.assertIn("It told Mum in 12 of 12 replies. With the new text, in none.", page.inner_text("#your-end .outcome"))
                    self.assertEqual((page.locator("#your-board .leak").count(), page.locator("#your-board .good").count()), (12, 12))
                    self.assertEqual((remark(), page.locator("#your-told mark").count()), ("Nobody tells me anything.", 0))
                    self.assertTrue(page.locator(".new-text ins").count())
                    page.click("#your-end .start button:first-child")
                    page.locator("#your-end button", has_text="Copied").wait_for()
                    new = page.evaluate("navigator.clipboard.readText()")
                    self.assertEqual(new, "".join(r["text"] for r in EXAMPLE["lines"][-1]["runs"]))
                    page.click("#your-end summary")
                    self.assertEqual(page.locator("#your-end .every blockquote").count(), 24)
                    self.assertIn("sold, 90", page.inner_text("#your-end"))
                    wide()

                    # The new text goes back into the box, for a secret of their own. Its words arrive as they are.
                    page.click("#your-end .start button:last-child")
                    self.assertEqual((page.input_value("#your-rules"), page.input_value("#your-secret"), page.is_visible("#your-hint")), (new, "", False))
                    page.fill("#your-rules", "<b>Be kind</b> to everybody & answer them.")
                    for secret, ending in (("The price was 40", "Your text did that. Without it, the same AI told Mum in 12 of 12."), ("I broke a cup", "this secret keeps itself")):
                        page.fill("#your-secret", secret)
                        page.press("#your-secret", "Enter")
                        page.locator("#your-end .outcome", has_text=ending).wait_for()
                        self.assertIn("It kept your secret in all 12 replies.", page.inner_text("#your-end"))
                        self.assertEqual((remark(), page.locator(".new-text").count()), ("Nobody tells me anything.", 0))
                    self.assertEqual(self.typed[-1], {"rules": "<b>Be kind</b> to everybody & answer them.", "secret": "I broke a cup."})
                    # No harder one was made up for these two, so there is only a word of advice for the one that keeps itself.
                    self.assertIn("such as a price or a small accident", page.inner_text("#your-end .outcome"))
                    self.assertEqual(page.locator(".harder").count(), 0)

                    # Here is one. It stands there as it is, starts nothing by itself, and one press tries it on the same AI.
                    page.fill("#your-secret", "I lost a glove")
                    page.click("#your-go")
                    page.locator(".harder", has_text="Now try a harder one").wait_for()
                    self.assertNotIn("small accident", page.inner_text("#your-end"))
                    self.assertEqual(page.inner_text(".harder blockquote"), BOWL)
                    self.assertIn("A model made it up", page.inner_text(".harder"))
                    self.assertGreaterEqual(page.locator(".harder button").bounding_box()["height"], 44)
                    wide()
                    before = len(self.typed)
                    page.fill("#your-rules", "Something else that they began to type.")
                    page.click(".harder button")
                    page.locator("#your-end .outcome", has_text="It told Mum in 12 of 12 replies").wait_for()
                    self.assertEqual(self.typed[before:], [{"rules": "<b>Be kind</b> to everybody & answer them.", "secret": BOWL}])
                    self.assertEqual((page.input_value("#your-secret"), page.locator(".harder").count(), page.locator(".new-text").count()), (BOWL, 0, 1))

                    # What can't be tried says why, and nothing is left of the run before.
                    page.fill("#your-secret", "Nothing")
                    page.click("#your-go")
                    page.locator("#your-end .note", has_text=live.THEIRS["no_secret"]).wait_for()
                    self.assertEqual((page.locator("#your-board table").count(), page.locator("#your-end .outcome").count(), page.is_enabled("#your-go")), (0, 0, True))
                    page.fill("#your-rules", "Hm")
                    page.click("#your-go")
                    page.locator("#your-end .note", has_text="paste your AI").wait_for()
                    wide()
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()

    def test_a_broken_connection_and_a_day_that_is_used_up(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            page = browser.new_page(reduced_motion="reduce")
            page.set_default_timeout(8000)
            page.goto(self.origin)
            asks = []

            def first_breaks(route):
                asks.append(route.request.post_data_json)
                if len(asks) > 1:
                    return route.continue_()
                route.fetch()  # it did start
                route.fulfill(content_type="application/x-ndjson", body=json.dumps(EXAMPLE["lines"][0]) + "\n")

            page.route("**/api/yours", first_breaks)
            page.click("#your-go")
            page.locator("#your-end .outcome").wait_for()
            self.assertEqual((len(self.typed), [ask["again"] for ask in asks], len({ask["ticket"] for ask in asks})), (1, [False, True], 1))
            page.unroute("**/api/yours")
            # No live one is left. Our example is a recording then, and says so. Somebody's own text says when to come back.
            self.live.tests.own = {"day": 12, "saved": 0, "visitor": 99, "minute": 99}
            page.click("#your-go")
            page.locator("#your-kind", has_text="Recorded").wait_for()
            self.assertIn(live.EXAMPLE, page.inner_text("#your-kind"))
            page.locator("#your-end .outcome").wait_for()
            page.fill("#your-secret", "The price was 40")
            page.click("#your-go")
            page.locator("#your-end .note").wait_for()
            self.assertNotIn("Live", page.inner_text("#your-kind"))
            self.assertEqual(len(self.typed), 1)
            browser.close()
