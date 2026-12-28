"""Watch the actual submission locally. No external requests or repair allowance."""

import os
import unittest

from playwright.sync_api import expect, sync_playwright

from home import nightly
from tests import test_phase3


class Film(unittest.TestCase):
    def test_play_seek_close_and_open_live_panel(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            for width, height in ((320, 670), (390, 844), (844, 390), (1280, 800)):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": height})
                    requests, errors = [], []
                    page.on("request", lambda r: requests.append(r.url))
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.set_default_timeout(8000)
                    page.goto(origin)
                    page.wait_for_selector("#selves article")
                    self.assertNotIn(origin + "/demo.mp4", requests)
                    self.assertLess(page.locator("#watch-film").bounding_box()["y"], height)
                    for text in ("26 of 36", "19 of 20", "0 of 93", "60 more", "0 of 153"):
                        self.assertIn(text, page.inner_text("#odds"))
                    movie = page.locator("#film video")
                    page.focus("#watch-film")
                    page.keyboard.press("Enter")
                    expect(movie).to_have_js_property("readyState", 4)
                    expect(movie).to_have_js_property("paused", False)
                    self.assertAlmostEqual(movie.evaluate("v => v.duration"), 60, places=1)
                    self.assertTrue(movie.evaluate("v => v.controls && v.playsInline"))
                    self.assertTrue(page.locator("#film").evaluate("d => d.scrollWidth <= d.clientWidth"))
                    movie.evaluate("v => v.currentTime = 53")
                    expect(movie).to_have_js_property("seeking", False)
                    self.assertGreaterEqual(movie.evaluate("v => v.currentTime"), 53)
                    page.keyboard.press("Escape")
                    expect(movie).to_have_js_property("src", "")
                    self.assertTrue(movie.evaluate("v => v.paused"))
                    self.assertEqual(page.evaluate("document.activeElement.id"), "watch-film")
                    page.click("#watch-film")
                    page.click("#film-try")
                    page.wait_for_selector("#live")
                    self.assertFalse(page.is_visible("#film"))
                    self.assertNotIn(origin + "/api/repair", requests)
                    self.assertEqual(errors, [])
                    page.close()

            # Local simulations never create real drill records or debit the demo.
            page = browser.new_page(viewport={"width": 320, "height": 670})
            page.set_default_timeout(5000)
            page.goto(origin + "/#judges")
            page.wait_for_selector("#judges[open]")
            self.assertFalse(page.is_visible("#daily"))
            row = dict(at="2026-12-28T04:23:00Z", check="healthy", tried=0, passed=0, drill="passed",
                       before=False, client=True, partner=True, seconds=48)
            nightly._save(site.journal, {**row, "at": "2026-12-27T04:23:00Z", "drill": "failed", "partner": False})
            nightly._save(site.journal, row)
            page.reload()
            page.wait_for_selector("#daily-latest")
            self.assertIn("2026-12-28 04:23 UTC", page.inner_text("#daily-latest"))
            self.assertIn("Staged client drill", page.inner_text("#daily-latest"))
            page.click("#daily-older summary")
            self.assertIn("colleague failed", page.inner_text("#daily-older"))
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
            page.route("**/demo.mp4", lambda route: route.fulfill(status=404, body="missing"))
            page.click("#watch-film")
            page.wait_for_selector("#film-error")
            page.click("#film summary")
            self.assertIn("vase", page.inner_text("#film details"))
            page.click("#close-film")
            page.wait_for_selector("#film", state="hidden")
            browser.close()
