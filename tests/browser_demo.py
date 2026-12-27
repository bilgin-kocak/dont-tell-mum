"""Optional offline browser checks. Run with python -m tests.browser_demo and Playwright Chromium."""

import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from playwright.sync_api import sync_playwright

from home import box, live, sprites
from tests import test_freelance, test_phase3
from tests.test_phase8 import SCRIPT, Copies


def recorded_run() -> list[dict]:
    """The lines of one run on the pretend fleet."""
    story = Copies()
    story.setUp()
    try:
        return story.practice("rename")[1]
    finally:
        story.doCleanups()


class BrowserDemo(unittest.TestCase):
    def test_free_examples_and_last_shared_live_slot(self):
        story = test_freelance.Freelance()
        self.addCleanup(story.doCleanups)
        story.setUp()
        lines = [{"s": n, **line} for n, line in enumerate(story.practice()[1])]
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}/"
        runs = site.server.RequestHandlerClass.site.live
        runs.limits.own = {"day": 1, "visitor": 3, "minute": 2}
        runs.start = lambda kind: subprocess.Popen(
            [sys.executable, "-c", SCRIPT, json.dumps(lines)], stdout=subprocess.PIPE, text=True)
        with sync_playwright() as pw, mock.patch.object(live, "_awake", lambda: None):
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            errors, posts = [], []
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda req: posts.append(req.post_data) if req.url.endswith("/api/repair") else None)
            for width in (320, 390, 768, 1280):
                with self.subTest(width=width):
                    page.set_viewport_size({"width": width, "height": 844})
                    page.goto(origin + "#freelance")
                    page.wait_for_selector("#invoice-notes .reply")
                    self.assertIn("scripted replies", page.inner_text("#invoice"))
                    self.assertEqual(page.locator("#invoice-notes .verdict.bad").count(), 2)
                    page.check('#recipients input[value="Mira"]')
                    self.assertEqual(page.locator("#invoice-notes .verdict.bad").count(), 1)
                    self.assertIn("$185", page.locator("#invoice-notes .reply").last.inner_text())
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.click("#break")
                    self.assertTrue(page.is_checked('#breaks input[value="rename"]'))
                    for kind in ("update", "rename", "tidy"):
                        page.check(f'#breaks input[value="{kind}"]')
                        page.click("#watch")
                        page.wait_for_selector("#live-kind .recorded")
                        self.assertEqual(page.locator("#outcome .reply").count(), 2)
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertEqual(posts, [])
                    page.click("#freelance")
                    page.reload()
            page.click("#go")
            page.wait_for_selector("#outcome .reply")
            self.assertEqual(page.locator("#outcome .reply").count(), 4)
            self.assertIn("Live", page.inner_text("#live-kind"))
            self.assertTrue(page.is_hidden("#go"))
            self.assertIn("midnight UTC", page.inner_text("#capacity"))
            page.reload()
            page.wait_for_selector("#live-kind .recorded")
            self.assertIn("Mira", page.inner_text("#outcome"))
            page.click("#break")
            self.assertTrue(page.is_hidden("#go"))
            self.assertIn("Recorded", page.inner_text("#live-kind"))
            self.assertEqual([json.loads(post) for post in posts], [{"kind": "freelance"}])
            self.assertFalse(errors, errors)
            browser.close()

    def test_unavailable_and_interrupted_repair_streams(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}/"
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.clock.install()
            page.goto(origin + "#break")
            page.wait_for_selector("#go")
            start = {"type": "start", "how": "live", "kind": "rename"}
            for response in ({"status": 502}, {"body": json.dumps(start) + "\n"},
                             {"body": json.dumps(start) + '\n{"type":"done","status":"stopped","repaired":false}\n'},
                             {"body": '{"type":"start","how":"recorded","kind":"rename","note":"Quota reached"}\n'
                                      '{"type":"done","status":"none","repaired":false}\n'}):
                page.route("**/api/repair", lambda r: r.fulfill(**response))
                page.click("#go")
                page.wait_for_selector("#live-kind .recorded")
                self.assertEqual(page.locator("#outcome .reply").count(), 2)
                self.assertTrue(page.is_enabled("#go"))
                page.unroute("**/api/repair")
            self.assertIn("Quota reached", page.inner_text("#live-kind"))
            # A frozen connection never delivers even the first heartbeat.
            page.evaluate("""() => {
                window.originalFetch = window.fetch;
                window.fetch = (_, {signal}) => new Promise((resolve, reject) =>
                    signal.addEventListener('abort', () => reject(signal.reason)));
            }""")
            page.click("#go")
            page.clock.fast_forward(27000)
            page.wait_for_selector("#live-kind .recorded")
            self.assertIn("ended early", page.inner_text("#live-kind"))
            self.assertTrue(page.is_enabled("#go"))
            page.evaluate("() => { window.fetch = window.originalFetch; }")
            page.click("#freelance")
            page.route("**/api/repair", lambda r: r.abort())
            page.click("#go")
            page.wait_for_selector("#live-kind:text('instant example')")
            self.assertTrue(page.is_visible("#invoice-notes"))
            self.assertTrue(page.is_enabled("#go"))
            self.assertEqual(page.locator("#outcome .reply").count(), 0)
            browser.close()

    def test_replay_and_box(self):
        run_lines = recorded_run()
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"
        lines = [{"s": n, **line} for n, line in enumerate(run_lines)]
        site.server.RequestHandlerClass.site.live.start = lambda kind: subprocess.Popen(
            [sys.executable, "-c", SCRIPT, json.dumps(lines)], stdout=subprocess.PIPE, text=True)
        site.server.RequestHandlerClass.site.live.limits.own = {"day": 99, "visitor": 99, "minute": 99}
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
                    page.click("#break")
                    page.check('#breaks input[value="rename"]')
                    page.click("#go")
                    page.wait_for_selector("#outcome .reply")
                    self.assertEqual(page.locator("#outcome .verdict.bad").count(), 1)
                    self.assertGreaterEqual(page.locator("#steps li").count(), 8)
                    self.assertIn("Live", page.inner_text("#live-kind"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    posts.remove(origin + "/api/repair")
                    page.click("#rename")
                    self.assertTrue(page.is_hidden("#live"))
                    self.assertEqual(page.locator("#pair h3 span").all_text_contents(), ["6/12", "12/12"])
                    self.assertIn("Rome", page.locator(".reply").first.inner_text())
                    self.assertIn("09:30", page.locator(".reply").last.inner_text())
                    for key in ("mum-saturday", "dad-saturday", "mum-knows-now", "mum-asks"):
                        page.check(f'#examples input[value="{key}"]')
                        self.assertEqual(bool(page.locator("#pair mark").count()), key in ("mum-saturday", "mum-asks"))
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.click("#explain")
                    self.assertTrue(page.is_checked('#replays input[value="rename"]'))
                    self.assertEqual(posts, [origin + "/api/wake"])
                    page.click("#check-box")
                    page.wait_for_selector("#box-result .kind.live")
                    self.assertIn("403", page.inner_text("#box-result"))
                    self.assertTrue(page.is_hidden("#comparison"))
                    page.click("#route button")
                    page.wait_for_selector("#route .kind.recent")
                    self.assertEqual(run.call_count, 1)
                    page.route("**/api/box", lambda route: route.fulfill(status=502, json={"error": "offline"}))
                    page.click("#check-box")
                    page.wait_for_selector("#box-result .kind.recorded")
                    self.assertIn("didn't finish", page.inner_text("#box-result"))
                    self.assertTrue(page.is_enabled("#check-box"))
                    self.assertFalse(errors, errors)
                    page.close()
            # A previous server may briefly serve the new files with the old in-memory evidence.
            old = site.server.RequestHandlerClass.site
            del old.proof["review"]
            del next(r for r in old.replays if r["id"] == "rename")["examples"]
            page = browser.new_page()
            page.goto(origin)
            page.wait_for_selector("#selves .verdict svg", timeout=5000)
            self.assertTrue(page.is_hidden("#rename"))
            self.assertTrue(page.is_visible("#check-box"))
            browser.close()


if __name__ == "__main__":
    unittest.main()
