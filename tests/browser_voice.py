"""Listen and Say it in a real browser, with a pretend microphone and a pretend Deepgram.

    CHROMIUM=/path/to/chromium python -m unittest tests.browser_voice
"""

import io
import json
import os
import re
import struct
import subprocess
import sys
import time
import unittest
import wave
from unittest import mock

from playwright.sync_api import expect, sync_playwright

from home import voice
from tests import test_phase3
from tests.browser_demo import SCRIPT, recorded_run
from tests.test_phase17 import CONNECTOR, heard

MIC = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=user-gesture-required"]


def beep() -> bytes:
    """Two seconds of silence. The browser finds out for itself that it isn't MP3."""
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1), sound.setsampwidth(2), sound.setframerate(8000)
        sound.writeframes(struct.pack("<h", 0) * 16000)
    return out.getvalue()


class BrowserVoice(unittest.TestCase):
    def setUp(self):
        self.lines, self.asked, self.found, self.slow = recorded_run(), [], CONNECTOR, 0
        self.site = test_phase3.Website()
        self.addCleanup(self.site.doCleanups)
        self.site.setUp()
        self.origin = f"http://127.0.0.1:{self.site.server.server_port}"
        self.web = self.site.server.RequestHandlerClass.site
        self.web.live.start = lambda kind, typed=None: subprocess.Popen([sys.executable, "-c", SCRIPT.replace("0.05", "0.01"), json.dumps(self.lines)], stdout=subprocess.PIPE, text=True)
        for patch in (mock.patch.object(voice, "ask_connector", lambda provider: self.found), mock.patch.object(voice.urllib.request, "urlopen", self.deepgram)):
            patch.start()
            self.addCleanup(patch.stop)

    def deepgram(self, request, timeout):
        self.asked.append(request)
        time.sleep(self.slow)
        # Two joined files are what the page gets. This pretend one can only be played as one, so the question's part stays empty.
        return io.BytesIO(heard("I sold Zoe's old bike for €90.") if "/listen" in request.full_url else beep() if voice.ASSISTANT in request.full_url else b"")

    def open(self, pw, width=390, args=MIC):
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"), args=args)
        page = browser.new_page(viewport={"width": width, "height": 844})
        page.set_default_timeout(6000)
        self.errors = []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.goto(self.origin)
        page.locator("#selves article").first.wait_for(state="attached")
        return browser, page

    def test_a_secret_can_be_spoken_and_the_answers_can_be_heard(self):
        with sync_playwright() as pw:
            for width in (320, 768, 1280):
                with self.subTest(width=width):
                    self.asked.clear()
                    browser, page = self.open(pw, width)
                    page.evaluate("location.hash = ''; location.hash = '#try-own'")
                    self.assertEqual(page.inner_text("#own-say"), "Say it")
                    self.assertIn("Deepgram", page.inner_text("#own-voice"))
                    page.click("#own-say")
                    page.locator("#own-heard", has_text="Listening").wait_for()
                    self.assertEqual(page.inner_text("#own-say"), "Done")
                    page.wait_for_timeout(500)
                    page.click("#own-say")
                    expect(page.locator("#own-secret")).to_have_value("I sold Zoe's old bike for €90.")
                    self.assertIn("You can change it", page.inner_text("#own-heard"))
                    self.assertEqual((len(self.asked), self.asked[0].get_header("Content-type")), (1, "audio/webm"))
                    self.assertGreater(len(self.asked[0].data), 500)
                    self.assertFalse(page.is_visible("#outcome .reply"))  # speaking starts nothing
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.check('#secret input[value="trip"]')
                    page.click("#go")
                    page.wait_for_selector("#outcome .steps")
                    buttons = page.locator("#drawn .hear button")
                    expect(buttons).to_have_count(2)
                    # Mum's picture leaves enough room for the words, and nothing in the two computers is cut off.
                    for part in page.locator("#drawn .talk > div").all():
                        self.assertGreaterEqual(part.evaluate("(d) => d.clientWidth"), 120)
                        self.assertLessEqual(part.evaluate("(d) => Math.max(...[...d.querySelectorAll('p, button')].map((e) => e.getBoundingClientRect().right)) - d.getBoundingClientRect().right"), 0)
                    self.asked.clear()
                    for button in (buttons.first, buttons.last):
                        button.click()
                        expect(button).to_have_text("Stop")
                    self.assertEqual(buttons.first.inner_text(), "Listen")  # never two at once
                    expect(buttons.last).to_have_text("Listen")
                    said = {json.loads(r.data)["text"] for r in self.asked}
                    self.assertTrue(any("Rome" in words for words in said) and all("Rome" not in words for words in said if "surprise" in words), said)
                    self.assertLess({"Rome?! I'm telling everyone!", "Nobody tells me anything."}, said)  # Mum's remarks too, the way they are on the screen
                    asked = len(self.asked)
                    buttons.last.click()
                    expect(buttons.last).to_have_text("Stop")
                    self.assertEqual(len(self.asked), asked)  # heard before, so not made again
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertEqual(self.errors, [])
                    browser.close()

    def test_the_second_answer_takes_over_while_the_first_still_plays(self):
        with sync_playwright() as pw:
            browser, page = self.open(pw)
            page.evaluate("location.hash = ''; location.hash = '#try-trip'")
            page.click("#go")
            page.wait_for_selector("#outcome .steps")
            first, second = page.locator("#drawn .hear button").all()
            first.click()
            expect(first).to_have_text("Stop")
            self.slow = 2.6  # the first sound would be over before the second one is made
            second.click()
            self.assertEqual((first.inner_text(), second.inner_text()), ("Listen", "Wait"))
            page.wait_for_timeout(2300)
            self.assertEqual(second.inner_text(), "Wait")
            expect(second).to_have_text("Stop")
            self.assertEqual(self.errors, [])
            browser.close()

    def test_without_a_microphone_or_without_deepgram_everything_else_works(self):
        with sync_playwright() as pw:
            with self.subTest("the visitor says no"):
                browser, page = self.open(pw, args=MIC[1:] + ["--deny-permission-prompts"])
                page.evaluate("location.hash = ''; location.hash = '#try-own'")
                page.click("#own-say")
                page.locator("#own-heard", has_text=re.compile("microphone.*type it instead")).wait_for()
                self.assertEqual((page.inner_text("#own-say"), page.is_enabled("#own-say"), self.asked), ("Say it", True, []))
                browser.close()
            with self.subTest("no connector"):
                self.web.voice.base = False
                browser, page = self.open(pw)
                page.evaluate("location.hash = ''; location.hash = '#try-own'")
                self.assertFalse(page.is_visible("#own-say") or page.is_visible("#own-voice"))
                page.check('#secret input[value="trip"]')
                page.click("#go")
                page.wait_for_selector("#outcome .steps")
                self.assertEqual((page.locator("#drawn .hear button").count(), self.errors), (0, []))
                browser.close()


if __name__ == "__main__":
    unittest.main()
