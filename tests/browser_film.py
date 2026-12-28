"""Watch the actual submission locally. No external requests or repair allowance."""

import os
import unittest

from playwright.sync_api import expect, sync_playwright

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
            browser.close()
