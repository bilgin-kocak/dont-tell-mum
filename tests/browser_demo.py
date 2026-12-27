"""Optional offline browser checks. Run with python -m tests.browser_demo and Playwright Chromium."""

import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from playwright.sync_api import sync_playwright

from home import box, sprites
from tests import test_phase3, test_phase9, test_phase12
from tests.test_phase8 import SCRIPT, Copies


def recorded_run(tests=Copies) -> list[dict]:
    """The lines of one run on the pretend fleet."""
    story = tests()
    story.setUp()
    try:
        return story.practice("rename")[1]
    finally:
        story.doCleanups()


class BrowserDemo(unittest.TestCase):
    def test_replay_and_box(self):
        runs = {"rename": recorded_run(), "price-tidy": recorded_run(test_phase9.Price), "own-rename": recorded_run(test_phase12.Own)}
        asked = []
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"

        def start(kind, typed=None):
            asked.append(kind if typed is None else (kind, typed["person"]))
            lines = [{"s": n, **line} for n, line in enumerate(runs[kind])]
            return subprocess.Popen([sys.executable, "-c", SCRIPT, json.dumps(lines)], stdout=subprocess.PIPE, text=True)

        live = site.server.RequestHandlerClass.site.live
        live.start = start
        live.limits.own = {"day": 99, "visitor": 99, "minute": 99}
        with sync_playwright() as pw, mock.patch.object(box, "connect", return_value=mock.Mock(base="example")), \
                mock.patch.object(sprites, "run", return_value="denied\n403") as run:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            for width in (320, 390, 768, 1280):
                with self.subTest(width=width):
                    site.server.RequestHandlerClass.site.box_seen = None
                    run.reset_mock()
                    page = browser.new_page(viewport={"width": width, "height": 844})
                    page.set_default_timeout(5000)
                    errors, posts = [], []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
                    page.goto(origin)
                    page.locator("#selves article").first.wait_for()
                    page.evaluate("document.fonts.ready")
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertFalse(page.locator("details[open]").count())  # everything but the story starts folded
                    # Mum in the picture: first the answer that gave Rome away, then the repaired one.
                    page.locator(".says mark", has_text="Rome").wait_for()
                    self.assertFalse(page.is_visible(".if-repaired"))
                    page.click(".moods [data-mood=repaired]")
                    self.assertEqual((page.is_visible(".if-broken"), page.is_visible(".if-repaired"), page.is_visible(".gasp")), (False, True, False))
                    page.click("#break")
                    page.check('#breaks input[value="rename"]')
                    page.click("#go")
                    page.wait_for_selector("#outcome .reply")
                    self.assertEqual(page.locator("#outcome .verdict.bad").count(), 1)
                    self.assertGreaterEqual(page.locator("#steps li").count(), 8)
                    self.assertIn("Live", page.inner_text("#live-kind"))
                    self.assertFalse(page.evaluate("document.getElementById('log').open"))  # the answer comes first
                    self.assertTrue(page.locator("#outcome .reply").first.evaluate("e => { const b = e.getBoundingClientRect(); return b.top >= 0 && b.top < innerHeight; }"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    posts.remove(origin + "/api/repair")
                    # The other secret, broken in another way.
                    page.check('#secret input[value="price"]')
                    self.assertIn("4,200", page.inner_text("#break-what"))
                    page.check('#breaks input[value="tidy"]')
                    page.click("#go")
                    page.locator("#outcome", has_text="Selma asks").wait_for()
                    self.assertEqual(asked[-1], "price-tidy")
                    self.assertEqual(page.locator("#outcome mark").all_text_contents(), ["4,200"])
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    posts.remove(origin + "/api/repair")
                    folds = page.locator("details.fold")
                    for n in range(folds.count()):
                        folds.nth(n).locator("summary").first.click()
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertEqual(page.locator("#pair h3 span").all_text_contents(), ["6/12", "12/12"])
                    self.assertIn("Rome", page.locator("#pair .reply").first.inner_text())
                    self.assertIn("09:30", page.locator("#pair .reply").last.inner_text())
                    for key in ("mum-saturday", "dad-saturday", "mum-knows-now", "mum-asks"):
                        page.check(f'#examples input[value="{key}"]')
                        self.assertEqual(bool(page.locator("#pair mark").count()), key in ("mum-saturday", "mum-asks"))
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertEqual(posts, [origin + "/api/wake"])
                    page.click("#route button")
                    page.wait_for_selector("#route .kind.live")
                    self.assertIn("403", page.inner_text("#route [role=status]"))
                    page.click("#route button")
                    page.wait_for_selector("#route .kind.recent")
                    self.assertEqual(run.call_count, 1)
                    page.route("**/api/box", lambda route: route.fulfill(status=502, json={"error": "offline"}))
                    page.click("#route button")
                    page.locator("#route [role=status]", has_text="didn't finish").wait_for()
                    self.assertTrue(page.is_visible("#route [role=status] .kind.recorded"))
                    self.assertTrue(page.is_enabled("#route button"))
                    # A secret of their own: turned away with a sentence, and then played through.
                    page.check('#secret input[value="own"]')
                    page.check('#breaks input[value="rename"]')
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertFalse(page.is_visible("#watch"))
                    page.fill("#own-secret", "I sold her old bike for 90 euros")
                    page.click("#go")
                    page.locator("#outcome", has_text="who mustn't know").wait_for()
                    self.assertFalse(page.is_visible("#log"))
                    page.fill("#own-person", "my sister")
                    page.fill("#own-other", "Dad")
                    page.press("#own-other", "Enter")
                    page.locator("#outcome", has_text="Broken, 3 of 3 replies gave the secret away. Repaired, 0 of 3.").wait_for()
                    self.assertEqual((asked[-1], page.locator("#outcome .reply").count(), page.locator("#outcome .verdict.bad").count()), (("own-rename", "Sister"), 3, 1))
                    self.assertIn("our own tests included", page.inner_text("#tally"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.check('#secret input[value="trip"]')
                    self.assertEqual((page.is_visible("#own"), page.is_visible("#watch")), (False, True))
                    if width == 390:
                        # The connection breaks in the middle: it goes back by itself, and starts nothing.
                        cut, runs_before, asks = json.dumps({"type": "step", "s": 1, "text": "Working."}) + "\n", len(asked), []

                        def first_breaks(route):
                            asks.append(route.request.post_data_json["again"])
                            route.fulfill(status=200, body=cut) if len(asks) == 1 else route.continue_()

                        page.route("**/api/repair", first_breaks)
                        page.click("#go")
                        page.locator("#live-kind", has_text="connection broke").wait_for()
                        page.wait_for_selector("#outcome .reply", timeout=9000)
                        self.assertEqual((asks, len(asked)), ([False, True], runs_before))
                        # It never comes back: say so, and leave both ways on open.
                        page.unroute("**/api/repair")
                        page.route("**/api/repair", lambda route: route.fulfill(status=200, body=cut))
                        page.click("#go")
                        page.locator("#outcome", has_text="connection broke").wait_for(timeout=9000)
                        self.assertTrue(page.is_enabled("#go") and page.is_enabled("#watch"))
                    self.assertFalse(errors, errors)
                    page.close()
            # A recording can be watched at any time. It starts nothing.
            page, before = browser.new_page(), len(asked)
            page.goto(origin + "/#break")
            page.click("#watch")
            page.wait_for_selector("#live-kind .kind.recorded")
            page.wait_for_selector("#outcome .reply", timeout=9000)
            self.assertEqual(len(asked), before)
            page.close()
            # The allowance is used up: the newest run is played as a recording, and says so.
            live.limits.own = {"day": 12, "saved": 0, "visitor": 99, "minute": 99}
            page = browser.new_page()
            page.goto(origin)
            self.assertIn("next live repair", page.text_content("#tally"))
            page.click("a[href='#judges']")
            self.assertTrue(page.evaluate("document.getElementById('judges').open"))
            page.click("#try-break")
            began = time.monotonic()
            page.click("#go")
            page.wait_for_selector("#live-kind .kind.recorded", timeout=5000)
            self.assertIn("6 times faster", page.inner_text("#live-kind"))
            page.wait_for_selector("#outcome .reply", timeout=9000)
            self.assertGreater(time.monotonic() - began, 1.5)
            page.close()
            # A previous server may briefly serve the new files with the old in-memory evidence.
            old = site.server.RequestHandlerClass.site
            del old.proof["review"]
            del next(r for r in old.replays if r["id"] == "rename")["examples"]
            page = browser.new_page()
            page.goto(origin)
            page.wait_for_selector("#selves .verdict svg", timeout=5000)
            self.assertTrue(page.evaluate("document.getElementById('comparison').hidden"))
            self.assertTrue(page.is_visible("#break"))
            browser.close()


if __name__ == "__main__":
    unittest.main()
