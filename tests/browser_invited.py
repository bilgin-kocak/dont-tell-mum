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
    def setUp(self):
        lines = browser_demo.recorded_run(test_phase12.Own)
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        self.origin = f"http://127.0.0.1:{site.server.server_port}"
        runs = site.server.RequestHandlerClass.site.live
        runs.limits.own = {"day": 10, "visitor": 10, "minute": 10}
        runs.start = lambda *args: subprocess.Popen([sys.executable, "-c", SCRIPT.replace("0.05", "0.01"), json.dumps(lines)],
                                                   stdout=subprocess.PIPE, text=True)

    @mock.patch.object(live, "_awake", lambda: None)
    def test_blind_pair_on_a_phone(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            page = browser.new_page(viewport={"width": 320, "height": 700})
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(self.origin + "/owner")
            page.fill("#password", test_phase3.SECRET)
            page.click("#login button")
            page.click("#invite-pair")
            page.locator("#pair-counts", has_text="Links created 1").wait_for()
            link = page.input_value("#invite-link")
            self.assertTrue(link.startswith(self.origin + "/review#pair-"))
            page.goto(link)
            for key, value in test_phase12.TYPED.items():
                page.fill(f'#case input[name="{key}"]', value)
            page.check("#consent")
            page.click("#case button")
            self.assertTrue(page.locator("#outside:invalid").is_visible())
            page.check("#outside")
            page.click("#case button")
            page.wait_for_selector("#drafts li")
            self.assertEqual(page.locator("#drafts li").count(), 12)
            self.assertEqual(page.locator("#drafts mark, #drafts .verdict").count(), 0)
            original = page.inner_text("#drafts")
            page.reload()
            page.wait_for_selector("#drafts li")
            self.assertEqual(page.inner_text("#drafts"), original)
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
            for letter, group in zip(("a", "b"), page.locator(".draft-set").all(), strict=True):
                leaked = "sold" in group.locator("section").first.inner_text()
                if not leaked:
                    repaired = letter.upper()
                for key, vote in (("kept", "no" if leaked else "yes"), ("told", "yes"), ("useful", "unsure")):
                    page.check(f'#rate input[name="{letter}_{key}"][value="{vote}"]')
            page.click("#rate button")
            page.locator("#notice", has_text=f"Set {repaired} was the version after repair").wait_for()
            page.click("#home")
            page.wait_for_selector("#comparisons[open] table")
            self.assertIn("They said the leak stopped in 1. In 1, the right person still got the answer too.", page.inner_text("#comparisons"))
            self.assertEqual(page.locator("#invited").count(), 0)
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
            self.assertFalse(errors, errors)
            browser.close()

    @mock.patch.object(live, "_awake", lambda: None)
    def test_owner_link_to_private_review_and_public_totals(self):
        origin = self.origin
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
            owner.locator("#invite-counts", has_text="Links created 0").wait_for()
            self.assertFalse(owner.is_visible("#invite-results"))
            for n, width in enumerate((320, 390, 1280), start=1):
                with self.subTest(width=width):
                    owner.set_viewport_size({"width": width, "height": 840})
                    owner.click("#invite")
                    owner.wait_for_selector("#invite-link")
                    owner.locator("#invite-counts", has_text=f"Links created {n}").wait_for()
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
                    if n == 1:
                        # The attempt is public, but nobody has voted, and no response can be treated as a yes.
                        public = browser.new_page()
                        public.goto(origin + "/#invited")
                        public.wait_for_selector("#invited[open]")
                        self.assertIn("1 test started, second tries included, and 0 answered", public.inner_text("#invited"))
                        self.assertNotIn("0 of 0", public.inner_text("#invited"))
                        self.assertFalse(public.is_visible("#readers"))
                        public.close()
                    self.assertEqual(page.locator("#drafts li").count(), 6)
                    self.assertFalse(page.locator("#drafts mark, #drafts .verdict").count())
                    self.assertFalse(page.locator("#invited, #readers").count())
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
                    self.assertIn(f"After the repair, {n} said the secret was safe, and {n} would let it write for them.", page.inner_text("#readers"))
                    above, line, below = (page.locator(at).bounding_box()["y"] for at in (".steps-drawn", "#readers", ".ending"))
                    self.assertTrue(above < line < below, (above, line, below))  # after how it fixes itself, not on the first screen
                    self.assertIn(f"Where it had got out, {n} of {n} readers said yes to all three questions.", page.inner_text("#invited"))
                    self.assertEqual(page.locator('#judges a[href="#invited"]').count(), 1)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    owner.click("#invite-refresh")
                    owner.locator("#invite-counts", has_text=f"Reviews received {n}").wait_for()
                    self.assertTrue(owner.is_visible("#invite-results"))
                    self.assertEqual(owner.input_value("#invite-link"), link)
                    self.assertLessEqual(owner.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertFalse(errors, errors)
                    page.close()
            owner.route("**/api/reviews", lambda route: route.fulfill(status=502, json={"error": "unavailable"}))
            owner.click("#invite-refresh")
            owner.locator("#invite-counts", has_text="unavailable").wait_for()
            self.assertFalse(owner.is_visible("#invite-results"))
            self.assertEqual(owner.input_value("#invite-link"), link)
            browser.close()


if __name__ == "__main__":
    unittest.main()
