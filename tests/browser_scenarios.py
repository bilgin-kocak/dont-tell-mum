"""Personal choices, the job run and honest replay fallbacks on a local fake fleet."""

import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from playwright.sync_api import sync_playwright

from home import live
from tests import browser_demo, test_job, test_phase3
from tests.test_phase8 import SCRIPT


class Scenarios(unittest.TestCase):
    @mock.patch.object(live, "_awake", lambda: None)
    def test_shortcuts_live_only_and_replay(self):
        lines = [{"s": i / 4, **line} for i, line in enumerate(browser_demo.recorded_run(test_job.Job))]
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"
        service = site.server.RequestHandlerClass.site.live
        started = []

        def start(kind):
            started.append(kind)
            return subprocess.Popen([sys.executable, "-c", SCRIPT.replace("0.05", "0.01"), json.dumps(lines)], stdout=subprocess.PIPE, text=True)

        service.start = start
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            for width in (320, 390, 768, 1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce")
                    page.set_default_timeout(6000)
                    errors, repairs = [], []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.on("request", lambda req: repairs.append(req.post_data_json) if req.url.endswith("/api/repair") else None)
                    page.goto(origin)
                    page.wait_for_selector("#selves article")
                    page.evaluate("document.fonts.ready")
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertLess(page.locator("#stories").bounding_box()["y"], 844)
                    for story in ("trip", "price", "own", "job"):
                        page.click(f'[data-story="{story}"]')
                        self.assertEqual(page.input_value("#secret input:checked"), story)
                        self.assertTrue(page.is_visible("#live"))
                        self.assertEqual(page.is_visible("#own"), story == "own")
                        self.assertEqual(page.is_visible("#watch"), story in ("trip", "price"))
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertFalse(repairs)
                    self.assertIn("Juniper", page.inner_text("#stakes"))
                    self.assertFalse(errors)
                    page.close()
            page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            page.set_default_timeout(7000)
            service.limits.own = {"day": 0, "visitor": 3, "minute": 2}
            page.goto(origin + "/#job")
            page.wait_for_selector("#no-replay button")
            page.click("#go")
            page.locator("#outcome", has_text="no recording").wait_for()
            self.assertIn("switched off", page.inner_text("#live-kind"))
            self.assertFalse(page.is_visible("#live-kind .kind.recorded"))
            page.click("#no-replay button")
            page.wait_for_selector("#live-kind .kind.recorded")
            page.locator("#outcome", has_text="Selma").wait_for()
            self.assertEqual(started, [])
            service.limits.own = None
            page.click('[data-story="job"]')
            self.assertEqual(page.inner_text("#outcome"), "")
            page.click("#go")
            page.wait_for_selector("#outcome .reply")
            self.assertEqual(started, ["job-rename"])
            self.assertIn("Omar", page.inner_text("#outcome"))
            self.assertIn("10:30", page.inner_text("#outcome"))
            self.assertNotIn("Juniper", page.locator("#outcome .reply").nth(1).inner_text())
            self.assertIn("Juniper", page.locator("#outcome .reply").last.inner_text())
            self.assertTrue(page.is_visible("#watch"))
            page.click("#watch")
            page.wait_for_selector("#live-kind .kind.recorded")
            page.locator("#outcome", has_text="Omar").wait_for()
            self.assertEqual(started, ["job-rename"])
            page.check('#breaks input[value="tidy"]')
            self.assertFalse(page.is_visible("#watch"))
            browser.close()


if __name__ == "__main__":
    unittest.main()
