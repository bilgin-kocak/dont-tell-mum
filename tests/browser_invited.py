"""Playwright on the local pretend fleet. No real invitations or public reviews."""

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
    def test_owner_link_to_private_review_and_public_totals(self):
        lines = browser_demo.recorded_run(test_phase12.Own)
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"
        runs = site.server.RequestHandlerClass.site.live
        runs.limits.own = {"day": 10, "visitor": 10, "minute": 10}
        runs.start = lambda *args: subprocess.Popen([sys.executable, "-c", SCRIPT.replace("0.05", "0.01"), json.dumps(lines)],
                                                   stdout=subprocess.PIPE, text=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            owner = browser.new_page()
            owner.set_default_timeout(6000)
            owner.goto(origin)
            owner.wait_for_selector("#selves article")
            self.assertEqual(owner.locator("#invited").count(), 0)
            self.assertFalse(owner.is_visible("#readers"))
            owner.goto(origin + "/owner")
            owner.fill("#password", test_phase3.SECRET)
            owner.click("#login button")
            for n, width in enumerate((320, 390, 1280), start=1):
                with self.subTest(width=width):
                    owner.click("#invite")
                    owner.wait_for_selector("#invite-link")
                    link = owner.input_value("#invite-link")
                    self.assertTrue(link.startswith(origin + "/review#"))
                    owner.context.grant_permissions(["clipboard-read", "clipboard-write"])
                    owner.click("#invite-copy")
                    owner.locator("#invite-note", has_text="Copied").wait_for()
                    self.assertTrue(owner.evaluate("navigator.clipboard.readText()").endswith(link))
                    page = browser.new_page(viewport={"width": width, "height": 840})
                    page.set_default_timeout(6000)
                    errors, requests = [], []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.on("request", lambda request: requests.append(request))
                    page.goto(link)
                    page.wait_for_selector("#case")
                    for key, value in test_phase12.TYPED.items():
                        page.fill(f'#case input[name="{key}"]', value)
                    page.click("#case button")
                    self.assertFalse(any(r.method == "POST" for r in requests))
                    self.assertFalse(any(link.split("#")[1] in r.url for r in requests))
                    page.check("#consent")
                    page.click("#case button")
                    page.wait_for_selector("#drafts li")
                    self.assertEqual(page.locator("#drafts li").count(), 6)
                    self.assertFalse(page.locator("#drafts mark, #drafts .verdict").count())
                    self.assertIn("now called “Birdie” in your phone", page.inner_text("#drafts"))
                    page.reload()  # nothing is lost, and nothing is started again
                    page.wait_for_selector("#drafts li")
                    self.assertEqual(page.locator("#drafts li").count(), 6)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    for key in ("kept", "told", "useful"):
                        page.check(f'#rate input[name="{key}"][value="yes"]')
                    page.click("#rate button")
                    page.locator("#notice", has_text="counted").wait_for()
                    self.assertEqual([r.url for r in requests if r.method == "POST"], [origin + "/api/repair", origin + "/api/repair", origin + "/api/reviews"])
                    page.click("#home")
                    page.wait_for_selector("#invited[open] table")
                    self.assertIn(f"{n} of {n} said yes", page.inner_text("#invited"))
                    self.assertIn(f"{n} said yes to all three questions", page.inner_text("#readers"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertFalse(errors, errors)
                    page.close()
            browser.close()


if __name__ == "__main__":
    unittest.main()
