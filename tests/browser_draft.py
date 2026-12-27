"""Optional offline checks of the standalone, browser-only tool."""

import os
import tempfile
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

from home import server
from home.journal import Journal


class Drafts(unittest.TestCase):
    def test_everyday_messages_without_a_fleet(self):
        with tempfile.TemporaryDirectory() as tmp, server.serve(0, Journal(Path(tmp))) as site, sync_playwright() as pw:
            threading.Thread(target=site.serve_forever, args=(0.02,), daemon=True).start()
            self.addCleanup(site.shutdown)
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            for width in (320, 390, 768, 1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 850})
                    page.set_default_timeout(3000)
                    errors, requests = [], []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.on("request", lambda req: requests.append(req))
                    # Observe only what this test would copy. Never touch the user's clipboard.
                    page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
                      value: {writeText: async text => {window.copied = text}}})""")
                    response = page.goto(f"http://127.0.0.1:{site.server_port}/draft")
                    self.assertIn("connect-src 'none'", response.headers["content-security-policy"])
                    self.assertIn("form-action 'none'", response.headers["content-security-policy"])
                    page.evaluate("document.fonts.ready")
                    page.wait_for_load_state("networkidle")  # include the favicon before testing offline edits
                    self.assertFalse(any(req.method != "GET" or "/api/" in req.url for req in requests))
                    requests.clear()
                    page.context.set_offline(True)
                    for key, shared, private in [("client", "11:30", ["4,200"]), ("trip", "09:30", ["Rome"]), ("gift", "café", ["pottery", "15"])]:
                        page.click("#" + key)
                        for side in ("limited", "full"):
                            text = page.text_content(f"#{side}-text")
                            self.assertIn(shared, text)
                            for term in private:
                                self.assertEqual(term in text, side == "full")
                            page.click("#copy-" + side)
                            self.assertEqual(page.evaluate("window.copied"), text)
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.click("#clear")
                    self.assertTrue(page.is_disabled("#copy-limited"))
                    page.fill("#limited", "Mia")
                    page.fill("#full", "Jo")
                    page.fill("#note-text", "Meet at 10:00. The cost is €4,200.\nBudget 4 200.\nBook Café Lune.")
                    page.fill("#terms", "4200")
                    self.assertEqual(page.text_content("#limited-text"), "Hi Mia,\nMeet at 10:00. Book Café Lune.")
                    page.locator("#note-text").evaluate("e=>e.setSelectionRange(e.value.indexOf('Café'), e.value.indexOf('Café') + 4)")
                    page.click("#protect")
                    self.assertEqual(page.text_content("#limited-text"), "Hi Mia,\nMeet at 10:00.")
                    page.fill("#note-text", "Meet at 11:30.\nBudget 4.200.\nBook CAFE Lune.")
                    self.assertEqual(page.text_content("#limited-text"), "Hi Mia,\nMeet at 11:30.")
                    self.assertIn("11:30", page.text_content("#full-text"))
                    for required in ("1:30", "11:30\nLune", "10:00"):
                        page.fill("#must", required)
                        self.assertTrue(page.is_disabled("#copy-limited"))
                        self.assertIn("Include in both", page.inner_text("#check"))
                    page.fill("#must", "11:30")
                    self.assertTrue(page.is_enabled("#copy-limited"))
                    page.fill("#must", "")
                    page.fill("#terms", "Old price")
                    self.assertTrue(page.is_disabled("#copy-limited"))
                    self.assertNotIn("11:30", page.text_content("#limited-text"))
                    page.fill("#terms", "4.200\nCAFÉ")
                    page.fill("#full", " Mía ")
                    self.assertTrue(page.is_disabled("#copy-full"))
                    page.fill("#full", "A" * 45)
                    page.fill("#limited", "Cafe")
                    self.assertTrue(page.is_disabled("#copy-limited"))  # greeting contains a private term
                    page.fill("#limited", "B" * 45)
                    page.fill("#note-text", "Only CAFE or 4200.")
                    self.assertTrue(page.is_disabled("#copy-limited"))
                    page.fill("#note-text", "Read this <b>text</b>.\nCAFE or 4200.")
                    self.assertEqual(page.locator("#limited-text b").count(), 0)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject() }")
                    page.click("#copy-limited")
                    self.assertIn("manually", page.inner_text("#limited-status"))
                    self.assertNotIn("4200", page.evaluate("getSelection().toString()"))
                    self.assertFalse(requests)
                    self.assertFalse(errors, errors)
                    page.close()
            browser.close()
            self.assertFalse(list(Path(tmp).iterdir()))


if __name__ == "__main__":
    unittest.main()
