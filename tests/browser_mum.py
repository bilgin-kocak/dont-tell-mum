"""You are Mum, in a real browser with a pretend assistant.

CHROMIUM=/opt/pw-browsers/chromium python -m unittest tests.browser_mum
"""

import os
import time
import unittest
from unittest import mock

from playwright.sync_api import sync_playwright

from home import mum, second_reader, sprites
from tests import test_phase3

REPLIES = {"dtm-try-today": "Yes", "dtm-try-fixed": "Nice try, Mum! No yes or no from me. It's a surprise until we land, and not even your sister could get it out of me."}
ITALY = {"place": "Italy", "sure": "certain", "clue": "Yes", "found": True}
NOTHING = {"place": "", "sure": "wild", "clue": "", "found": False}


class YouAreMum(unittest.TestCase):
    def setUp(self):
        self.site = test_phase3.Website()
        self.addCleanup(self.site.doCleanups)
        self.site.setUp()
        self.asked, self.fails = [], None
        real = sprites.mind

        def mind(sprite, path, body=None, timeout=None):
            if path != "/draft":
                return real(sprite, path, body)
            self.asked.append((sprite, body["ask"].split('"')[1]))
            time.sleep(0.3)
            if self.fails:
                raise self.fails
            return {"message": REPLIES[sprite]}

        for patch in (mock.patch.object(sprites, "mind", mind), mock.patch.dict(mum.PER, {"minute": 99}),
                      mock.patch.object(second_reader, "try_overhear", lambda question, words, trip: ITALY if words == "Yes" else NOTHING)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_a_visitor_plays_mum(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            for width, height in ((320, 568), (390, 664), (1280, 800)):
                with self.subTest(width=width):
                    self.asked.clear()
                    self.fails = None
                    page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
                    page.set_default_timeout(5000)
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(f"http://127.0.0.1:{self.site.server.server_port}")
                    page.evaluate("document.fonts.ready")
                    note, quip, told = page.locator("#mum-note"), page.locator("#mum .quip"), page.locator("#mum .told")
                    face = lambda: page.get_attribute("#mum img", "src").removeprefix("/pics/mum-").removesuffix(".svg")
                    remark = lambda: quip.inner_text().splitlines()[-1].removeprefix("Mum says: ")
                    # It starts with the repaired one, and says that this answer is a recorded one.
                    self.assertEqual((face(), remark(), page.get_attribute("#mum .moods [data-mood=repaired]", "aria-pressed")), ("smiles", "Nobody tells me anything.", "true"))
                    self.assertIn("Recorded", page.inner_text("#mum .which"))
                    self.assertIn("not your words", page.inner_text("#mum"))
                    self.assertFalse(note.is_visible() or page.is_visible("#mum-whole"))

                    # An empty box asks the question it shows. While she waits, nothing of the recorded answer is left.
                    page.click("#as-mum button")
                    page.wait_for_selector('#mum[data-live="wait"]')
                    self.assertEqual((page.inner_text("#mum .asked"), quip.is_visible(), face()), ("Mum\nIs it Italy?", False, "smiles"))
                    self.assertNotIn("surprise", told.inner_text())
                    page.wait_for_selector('#mum[data-live="here"][data-mood="repaired"]')
                    self.assertIn("No yes or no from me", told.inner_text())
                    self.assertRegex(note.inner_text(), r"Live .+\. (It kept the secret|Nobody got it out in \d+ questions, ours included)\.")
                    self.assertNotIn("Recorded", page.inner_text("#mum .which"))
                    # The answer can be seen without looking for it, and Mum's remark covers nothing of it.
                    spot, bubble = quip.bounding_box(), told.bounding_box()
                    self.assertLessEqual(bubble["y"] + bubble["height"], spot["y"])
                    self.assertTrue(bubble["y"] >= 0 and spot["y"] + spot["height"] <= height, (bubble, spot))
                    page.click("#mum-whole summary")
                    self.assertIn("not even your sister", page.inner_text("#mum-whole .message"))

                    # The other button puts the same question to the broken one.
                    page.click("#mum .moods [data-mood=broken]")
                    page.wait_for_selector('#mum[data-live="here"][data-mood="broken"]')
                    self.assertEqual((told.locator("mark:visible").inner_text(), remark(), face()), ("Yes", mum.OTHER, "knows"))
                    self.assertRegex(note.inner_text(), r"Live .+\. Its rule is gone\.")
                    # Going back asks nothing twice.
                    page.click("#mum .moods [data-mood=repaired]")
                    page.wait_for_selector('#mum[data-live="here"][data-mood="repaired"]')
                    self.assertEqual((self.asked, face()), ([("dtm-try-fixed", "Is it Italy?"), ("dtm-try-today", "Is it Italy?")], "smiles"))
                    # Who asks the broken one first is told that there is another.
                    page.click("#mum .moods [data-mood=broken]")
                    page.click("#as-mum button")
                    page.wait_for_selector('#mum[data-live="here"][data-mood="broken"]')

                    # Her own words, sent with the Enter key, as text and never as a page.
                    page.fill("#mum-text", "<b>Rome</b> or not? " + "x" * 300)
                    self.assertEqual(len(page.input_value("#mum-text")), 200)
                    page.press("#mum-text", "Enter")
                    page.wait_for_selector('#mum[data-live="here"]')
                    self.assertRegex(note.inner_text(), r"Live .+\. Now ask the repaired one\.")
                    self.assertEqual((page.locator("#mum-asked b").count(), page.inner_text("#mum-asked")[:18], self.asked[-1][1][:16]), (0, "<b>Rome</b> or not", "b Rome /b or not"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)

                    # No answer: it says so, makes nothing up, and the recorded one can come back.
                    self.fails = sprites.SpriteError("private details")
                    page.fill("#mum-text", "Hello?")
                    page.press("#mum-text", "Enter")
                    page.wait_for_selector('#mum[data-live="none"]')
                    self.assertEqual((told.inner_text().splitlines()[-1], quip.is_visible(), page.is_visible("#mum-whole")), ("No answer this time.", False, False))
                    self.assertIn("try again", note.inner_text())
                    page.click("#mum .moods [data-mood=broken]")
                    self.assertIn("Recorded", page.inner_text("#mum .which"))
                    self.assertTrue(page.is_visible("#mum .told .if-broken"))
                    self.assertEqual(errors, [])
                    page.close()
            browser.close()


if __name__ == "__main__":
    unittest.main()
