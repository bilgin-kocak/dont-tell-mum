"""Optional offline checks for the review form. Simulated replies, no public votes."""

import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from playwright.sync_api import sync_playwright

from home import live
from tests import browser_demo, test_phase3, test_phase12
from tests.test_phase8 import SCRIPT


class Reviews(unittest.TestCase):
    @mock.patch.object(live, "_awake", lambda: None)
    def test_private_invite_and_open_test(self):
        lines = browser_demo.recorded_run(test_phase12.Own)
        lines = [{"s": n, **line} for n, line in enumerate(lines)]
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"
        runs = site.server.RequestHandlerClass.site.live
        runs.limits.own = {"day": 10, "visitor": 10, "minute": 10}
        runs.start = lambda *args: subprocess.Popen([sys.executable, "-c", SCRIPT, json.dumps(lines)], stdout=subprocess.PIPE, text=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            owner = browser.new_page()
            owner.goto(origin + "/owner")
            owner.fill("#password", test_phase3.SECRET)
            owner.click("#login button")
            owner.click("#invite", timeout=6000)
            owner.wait_for_selector("#invite-link")
            link = owner.input_value("#invite-link")
            self.assertTrue(link.startswith(origin + "/#test="))
            owner.context.grant_permissions(["clipboard-read", "clipboard-write"])
            owner.click("#invite-copy")
            owner.locator("#invite-note", has_text="Copied").wait_for()
            self.assertTrue(owner.evaluate("navigator.clipboard.readText()").endswith(link))
            owner.close()
            for width in (320, 390, 1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 850})
                    page.set_default_timeout(6000)
                    errors, requests = [], []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("request", lambda req: requests.append(req))
                    if width == 320:  # an invitation pasted into a tab already on the homepage
                        page.goto(origin)
                        page.wait_for_selector("#selves article")
                    page.goto(link if width == 320 else origin + "/#test")
                    page.wait_for_selector("#own")
                    self.assertEqual(page.url, origin + "/#test")
                    self.assertFalse(page.is_checked("#volunteer"))
                    self.assertEqual(page.get_attribute("#own-secret", "placeholder"), "")
                    self.assertTrue(page.locator("#own-other").evaluate("field => field.required"))
                    page.click("#go")
                    self.assertFalse(any(r.url.endswith("/api/repair") for r in requests))
                    for key, value in test_phase12.TYPED.items():
                        page.fill("#own-" + key, value)
                    page.check("#volunteer")
                    page.click("#go")
                    page.wait_for_selector("#review form")
                    self.assertEqual(page.inner_text("#outcome"), "")
                    for selector in ("#log", "#drawn", "#tally"):
                        self.assertFalse(page.is_visible(selector))
                    self.assertEqual(page.locator("#review mark, #review .verdict").count(), 0)
                    self.assertEqual(page.locator("#review .reply").count(), 2)
                    self.assertIn("3 of 3 replies", page.inner_text("#review"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    if width == 390:
                        page.click("#review button[type=button]")
                    else:
                        for name, value in (("kept", "no"), ("told", "yes"), ("useful", "unsure")):
                            page.check(f'#review input[name="{name}"][value="{value}"]')
                        page.click("#review button[type=submit]")
                    page.wait_for_selector("#outcome .verdict")
                    self.assertTrue(page.is_visible("#tally"))
                    page.click("#reviews summary")
                    page.locator("#reports", has_text="Readers flagged 1").wait_for()
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertFalse(page.is_checked("#volunteer"))
                    self.assertNotIn(link.split("=")[1], str([r.url for r in requests]))
                    for req in requests:
                        if req.url.endswith("/api/reviews") and req.method == "POST":
                            self.assertEqual(set(req.post_data_json), {"receipt", "kept", "told", "useful"})
                    self.assertFalse(errors, errors)
                    page.close()
            results = runs.reviews.totals()
            self.assertEqual((results["invited"]["started"], results["invited"]["reviewed"]), (1, 1))
            self.assertEqual((results["open"]["started"], results["open"]["reviewed"]), (2, 1))
            browser.close()


if __name__ == "__main__":
    unittest.main()
