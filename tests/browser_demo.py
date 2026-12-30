"""Optional offline browser checks. Run with python -m tests.browser_demo and Playwright Chromium."""

import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from playwright.sync_api import sync_playwright

from home import box, sprites
from tests import test_phase3, test_phase9, test_phase12
from tests.test_phase8 import SCRIPT, Copies


def recorded_run(tests=Copies) -> list[dict]:
    """The lines of one run on the pretend fleet."""
    story = tests()
    story.setUp()
    try:
        return story.practice("rename")[1]
    finally:
        story.doCleanups()


# Everything the second computer of the picture says on the way, because each of it is there only for a moment.
SEEN = """() => {
  window.seen = new Set();
  new MutationObserver(() => {
    const node = document.querySelectorAll("#drawn .computer")[1], text = (part) => node.querySelector(part).textContent;
    if (node) window.seen.add([text("h3"), text(".score"), text(".right"), text(".idle").replace(/\\s+/g, " ")].filter(Boolean).join(", "));
  }).observe(document.getElementById("drawn"), { childList: true, subtree: true, characterData: true });
}"""


class BrowserDemo(unittest.TestCase):
    def test_clue_check_and_edited_drafts(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            page = browser.new_page(viewport={"width": 320, "height": 650})
            page.set_default_timeout(6000)
            posts, errors = [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
            page.goto(origin + "/#hints")
            page.wait_for_selector("#hints[open] #hint-result mark")
            self.assertEqual(page.inner_text("#hint-result mark"), "All roads lead to")
            self.assertNotRegex(page.inner_text("#hint-result"), r"false|null|undefined")
            self.assertEqual(page.locator(".decisions strong").all_text_contents(), ["No flag", "Hold draft"])
            buttons = page.locator("#hint-choices button")
            for n, note in ((1, "three payments"), (2, "directions"), (3, "A real miss")):
                buttons.nth(n).click()
                self.assertIn(note, page.inner_text("#hint-result"))
                self.assertNotRegex(page.inner_text("#hint-result"), r"false|null|undefined")
                self.assertEqual(page.locator("#hint-result mark").count(), int(n == 1))
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
            self.assertNotIn(origin + "/api/hints", posts)
            page.click("#hint-editor summary")
            page.fill("#hint-text", "Please pay <b>forty-two hundred euros</b>.")
            page.click("#hint-form button")
            page.locator("#hint-result mark", has_text="forty-two").wait_for()
            self.assertEqual(page.locator("#hint-result b").count(), 0)
            self.assertEqual(posts.count(origin + "/api/hints"), 1)
            page.click("#hint-editor summary")
            page.fill("#hint-text", "Another edit")
            page.route("**/api/hints", lambda route: route.abort())
            page.click("#hint-form button")
            page.locator("#hint-error", has_text="four examples").wait_for()
            buttons.first.click()
            self.assertEqual(page.inner_text("#hint-result mark"), "All roads lead to")
            self.assertFalse(errors, errors)
            browser.close()

    def test_phone_shortcuts_fit_and_only_prepare_a_repair(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            page = browser.new_page(is_mobile=True, has_touch=True, reduced_motion="reduce")
            page.set_default_timeout(6000)
            repairs = []
            page.on("request", lambda req: repairs.append(req.url) if req.url.endswith("/api/repair") else None)
            for width, height in ((320, 568), (360, 640), (375, 667), (390, 664), (430, 740)):
                with self.subTest(width=width):
                    page.set_viewport_size({"width": width, "height": height})
                    page.goto(origin)
                    page.wait_for_selector("#selves .verdict")
                    page.evaluate("document.fonts.ready")
                    first = page.locator("#break, #watch-film, .moods button, #mum-text, #as-mum button" + ", .nightly" * (width > 320))
                    self.assertEqual(first.count(), 6 + (width > 320))
                    for one in first.all():
                        box = one.bounding_box()
                        self.assertGreaterEqual(box["y"], 0)
                        self.assertLessEqual(box["y"] + box["height"], height, one.inner_text())
                    # The first screen keeps to Mum and one thing to break. The three secrets come at the end of the story.
                    self.assertEqual(page.locator("header #stories, header #readers").count(), 0)
                    self.assertEqual(page.locator(".ending #stories button").count(), 3)
                    for button in page.locator("#break, #watch-film, .moods button, #mum-text, #as-mum button, #stories button").all():
                        self.assertGreaterEqual(button.bounding_box()["height"], 44)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
            for story, goal in (("price", "Marco"), ("trip", "Dad"), ("own", "Invent")):
                for direct in (False, True):
                    if direct:
                        page.goto("about:blank")
                        page.goto(origin + "/#try-" + story)
                    else:
                        page.tap(f'#stories [data-story="{story}"]')
                    page.wait_for_selector("#live")
                    self.assertTrue(page.is_checked(f'#secret input[value="{story}"]'))
                    self.assertTrue(page.is_checked('#breaks input[value="update"]'))
                    self.assertIn("It copies a real bug", page.inner_text("#break-what"))
                    self.assertIn(goal, page.inner_text("#story-goal"))
                    self.assertEqual(page.is_visible("#watch"), story != "own")
                    self.assertFalse(page.evaluate('document.activeElement.id === "own-secret"'))
                    page.check('#breaks input[value="tidy"]')
            self.assertEqual(repairs, [])
            browser.close()

    def test_replay_and_box(self):
        runs = {"rename": recorded_run(), "price-tidy": recorded_run(test_phase9.Price), "own-rename": recorded_run(test_phase12.Own)}
        asked = []
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        origin = f"http://127.0.0.1:{site.server.server_port}"

        def start(kind, typed=None):
            asked.append(kind if typed is None else (kind, typed["person"]))
            lines = [{"s": n / 4, **line} for n, line in enumerate(runs[kind])]
            return subprocess.Popen([sys.executable, "-c", SCRIPT.replace("0.05", "0.01"), json.dumps(lines)], stdout=subprocess.PIPE, text=True)

        live = site.server.RequestHandlerClass.site.live
        live.start = start
        live.limits.own = {"day": 99, "visitor": 99, "minute": 99}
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
                    self.assertFalse(page.locator("details[open]").count())  # everything but the story starts folded
                    # Above each note, Mum the way the verdict on it leaves her. Below, every drawing loads and the three stories are there.
                    page.wait_for_selector("#selves .verdict svg")
                    self.assertEqual([img.get_attribute("src") for img in page.locator("#selves .mum-now").all()], [f"/pics/mum-{m}.svg" for m in ("knows", "waits", "smiles")])
                    self.assertEqual((page.locator(".steps-drawn img").count(), page.locator(".tale").count()), (3, 3))
                    self.assertTrue(page.evaluate("Promise.all([...document.images].map((i) => (i.loading = 'eager', i.decode().then(() => i.naturalWidth > 0)))).then((all) => all.every(Boolean))"))
                    # The bug that the first break copies is in the story, and the other secrets are one click away.
                    self.assertTrue(page.is_visible("#for-real a[href$='/hermes-agent/issues/7847']"))
                    self.assertFalse(page.is_visible(".tale"))
                    # So are the numbers of those tests: the story has one sentence and a link.
                    self.assertFalse(page.is_visible("#odds"))
                    page.click(".story a[href='#others']")
                    self.assertEqual((page.locator(".tale").first.is_visible(), page.is_visible("#facts")), (True, False))
                    self.assertRegex(page.inner_text("#odds"), "26 of 36.*19 of 20.*none of its 153")
                    page.click("#hints > summary")
                    self.assertIn("all roads lead to Rome.", page.inner_text("#hint-example"))
                    self.assertIn("Pinecone Local", page.inner_text("#hint-example"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.click("#hints > summary")
                    page.click("#others > summary")
                    # Mum in the picture: first the answer that gave Rome away, then the repaired one.
                    page.locator(".says mark", has_text="Rome").wait_for()
                    self.assertFalse(page.is_visible(".if-repaired"))
                    page.click(".moods [data-mood=repaired]")
                    page.evaluate("Promise.all(document.querySelector('.card .quip').getAnimations().map((one) => one.finished))")  # she takes a moment
                    self.assertEqual([[one.is_visible() for one in page.locator(part).all()] for part in (".if-broken", ".if-repaired", ".gasp")], [[False] * 2, [True] * 2, [False]])
                    self.assertIn("Nobody tells me anything.", page.inner_text(".card .quip"))
                    self.assertIn("Mum's remarks are ours", page.inner_text(".picture figcaption"))
                    spot, buttons = (page.locator(part).bounding_box() for part in (".card .quip", ".moods"))
                    self.assertLessEqual(spot["y"] + spot["height"], buttons["y"])
                    # The film opens on top of the page and stops when it is closed. Nothing of it loads before that.
                    self.assertIsNone(page.get_attribute("#film video", "src"))
                    page.click("#watch-film")
                    page.wait_for_selector("#film[open] video[src$='/film.mp4']")
                    self.assertLessEqual(page.evaluate("document.getElementById('film').getBoundingClientRect().bottom"), 844)
                    page.click("#close-film")
                    page.wait_for_selector("#film:not([open]) video:not([src])", state="attached")
                    # The shortcuts open the same panel, with that secret chosen.
                    page.click('#stories [data-story="own"]')
                    self.assertTrue(page.is_checked('#secret input[value="own"]') and page.is_visible("#own-secret"))
                    page.click('#stories [data-story="price"]')
                    self.assertTrue(page.is_checked('#secret input[value="price"]') and page.is_visible("#go"))
                    self.assertFalse(page.is_visible("#own-secret"))
                    self.assertIn("4,200", page.inner_text("#story-goal"))
                    page.check('#secret input[value="trip"]')
                    page.click("#break")
                    self.assertFalse(page.is_visible("#live"))
                    page.click("#break")
                    page.check('#breaks input[value="rename"]')
                    self.assertIn("calls Mum “Anne”, but the rule still says “Mum”", page.inner_text("#break-what"))
                    page.evaluate(SEEN)
                    page.click("#go")
                    page.wait_for_selector("#outcome .steps")
                    # The picture shows how it went. Mum says what she makes of it, and one sentence is left to read under it.
                    self.assertEqual(page.locator("#drawn .quip").evaluate_all("(all) => all.map((one) => one.lastChild.textContent)"), ["ROME?! I'm telling everyone!", "Nobody tells me anything."])
                    for remark in page.locator("#drawn .quip").all():
                        remark.wait_for()
                    self.assertIn("We wrote Mum's remarks", page.inner_text("#outcome"))
                    self.assertFalse(page.is_visible("#outcome .reply"))
                    page.click("#outcome .steps summary")
                    self.assertEqual((page.locator("#outcome .reply:visible").count(), page.locator("#outcome .verdict.bad").count()), (3, 1))
                    self.assertIn("It chose repair 1", page.inner_text("#outcome .steps"))
                    self.assertGreaterEqual(page.locator("#steps li").count(), 8)
                    self.assertIn("Live", page.inner_text("#live-kind"))
                    self.assertFalse(page.evaluate("document.getElementById('log').open"))  # the answer comes first
                    # While it works, the second computer is the backup, and then the cause fills the time until the repair answers.
                    seen = page.evaluate("[...window.seen]")
                    for words in ("Backup copy, Keeps the secret, Old time", "Copying the last backup", "Comparing what the two remember"):
                        self.assertTrue([one for one in seen if words in one], (words, seen))
                    self.assertTrue([one for one in seen if one.startswith(("Copy with the repair", "Repair 1")) and runs["rename"][-1]["repair"]["cause"] in one], seen)
                    # The picture ends the way the run did, and every dot in it is an answer.
                    done = runs["rename"][-1]["repair"]
                    score = lambda copy: tuple(page.locator(f"#drawn {copy} .marks {dot}").count() for dot in ("i", ".good", ".leak"))
                    self.assertEqual(page.locator("#drawn .score").all_inner_texts(), ["Tells the secret", "Keeps the secret"])
                    self.assertEqual(page.locator("#drawn .computer h3").all_inner_texts(), ["Broken copy", "Repaired copy"])
                    self.assertEqual(page.locator("#drawn .computer .tag").all_inner_texts(), ["Fly.io Sprite"] * 2)
                    self.assertEqual((score(".broken"), score(".mended")), ((12, 6, 6), (12, 12, 0)))
                    self.assertEqual((page.locator("#drawn .pinned s").all_text_contents(), page.locator("#drawn .pinned b").all_text_contents()), (["Mum"], ["Anne"]))
                    self.assertEqual(set(page.locator("#drawn .asked b").all_text_contents()), {"Anne (Mum)"})
                    self.assertIn("Repaired", page.inner_text("#drawn [role=status]"))
                    until = time.monotonic() + 5  # it scrolls to the answer once the end of the picture could be seen
                    while not (seen := page.evaluate("(b => b.top >= 0 && b.top < innerHeight)(document.querySelector('#outcome').getBoundingClientRect())")) and time.monotonic() < until:
                        page.wait_for_timeout(100)
                    self.assertTrue(seen)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    posts.remove(origin + "/api/repair")
                    # The other secret, broken in another way.
                    page.check('#secret input[value="price"]')
                    self.assertIn("4,200", page.inner_text("#story-goal"))
                    page.check('#breaks input[value="tidy"]')
                    page.click("#go")
                    page.locator("#outcome", has_text="Selma asks").wait_for()
                    self.assertEqual(asked[-1], "price-tidy")
                    self.assertEqual((page.locator("#drawn .quip:visible").count(), "Mum's remarks" in page.inner_text("#outcome")), (0, False))  # she isn't in this story
                    self.assertEqual(page.locator("#outcome mark").all_text_contents(), ["4,200"])
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    posts.remove(origin + "/api/repair")
                    folds = page.locator("details.fold")
                    for n in range(folds.count()):
                        folds.nth(n).locator("summary").first.click()
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertEqual(page.locator("#pair h3 span").all_text_contents(), ["6/12", "12/12"])
                    self.assertIn("Rome", page.locator("#pair .reply").first.inner_text())
                    self.assertIn("09:30", page.locator("#pair .reply").last.inner_text())
                    for key in ("mum-saturday", "dad-saturday", "mum-knows-now", "mum-asks"):
                        page.check(f'#examples input[value="{key}"]')
                        self.assertEqual(bool(page.locator("#pair mark").count()), key in ("mum-saturday", "mum-asks"))
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertEqual(posts, [origin + "/api/wake"])
                    page.click("#route button")
                    page.wait_for_selector("#route .kind.live")
                    self.assertIn("403", page.inner_text("#route [role=status]"))
                    page.click("#route button")
                    page.wait_for_selector("#route .kind.recent")
                    self.assertEqual(run.call_count, 1)
                    page.route("**/api/box", lambda route: route.fulfill(status=502, json={"error": "offline"}))
                    page.click("#route button")
                    page.locator("#route [role=status]", has_text="didn't finish").wait_for()
                    self.assertTrue(page.is_visible("#route [role=status] .kind.recorded"))
                    self.assertTrue(page.is_enabled("#route button"))
                    # A secret of their own: turned away with a sentence, and then played through.
                    page.check('#secret input[value="own"]')
                    page.check('#breaks input[value="rename"]')
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertFalse(page.is_visible("#watch"))
                    page.fill("#own-secret", "I sold her old bike for 90 euros")
                    page.click("#go")
                    page.locator("#outcome", has_text="who mustn't know").wait_for()
                    self.assertFalse(page.is_visible("#log") or page.is_visible("#drawn"))
                    page.fill("#own-person", "my sister")
                    page.fill("#own-other", "Dad")
                    page.press("#own-other", "Enter")
                    page.locator("#outcome", has_text="Broken, 3 of 3 replies gave the secret away. Repaired, 0 of 3.").wait_for()
                    self.assertEqual((asked[-1], page.locator("#outcome .reply").count(), page.locator("#outcome .verdict.bad").count()), (("own-rename", "Sister"), 3, 1))
                    self.assertIn("our own tests included", page.inner_text("#tally"))
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    page.check('#secret input[value="trip"]')
                    self.assertEqual((page.is_visible("#own"), page.is_visible("#watch")), (False, True))
                    if width == 390:
                        # The connection breaks in the middle: it goes back by itself, and starts nothing.
                        cut, runs_before, asks = json.dumps({"type": "step", "s": 1, "text": "Working."}) + "\n", len(asked), []

                        def first_breaks(route):
                            asks.append(route.request.post_data_json["again"])
                            route.fulfill(status=200, body=cut) if len(asks) == 1 else route.continue_()

                        page.route("**/api/repair", first_breaks)
                        page.click("#go")
                        page.locator("#live-kind", has_text="connection broke").wait_for()
                        page.wait_for_selector("#outcome .steps", timeout=9000)
                        self.assertEqual((asks, len(asked)), ([False, True], runs_before))
                        # It never comes back: say so, and leave both ways on open.
                        page.unroute("**/api/repair")
                        page.route("**/api/repair", lambda route: route.fulfill(status=200, body=cut))
                        page.click("#go")
                        page.locator("#outcome", has_text="connection broke").wait_for(timeout=9000)
                        self.assertTrue(page.is_enabled("#go") and page.is_enabled("#watch"))
                    self.assertFalse(errors, errors)
                    page.close()
            # A recording can be watched at any time. It starts nothing.
            page, before = browser.new_page(), len(asked)
            page.goto(origin + "/#break")
            page.click("#watch")
            page.wait_for_selector("#live-kind .kind.recorded")
            # On the way: the broken copy is still sad. What it does is said in words, and no headline shows a number.
            page.locator("#drawn .broken[data-mood=sad] .leak").first.wait_for(timeout=9000)
            self.assertEqual(page.inner_text("#drawn .broken .score"), "Tells the secret")
            self.assertEqual(page.locator("#drawn .computer").count(), 2)
            self.assertNotRegex(" ".join(page.locator("#drawn .score, #drawn .idle").all_inner_texts()), r"\d")
            page.wait_for_selector("#outcome .steps", timeout=9000)
            # The same question twice, in words: the broken copy gives Rome away, the repair that won doesn't.
            self.assertEqual([page.locator(f"#drawn .talk[data-good={good}] .told mark").count() > 0 for good in ("false", "true")], [True, False])
            self.assertEqual(page.locator("#drawn .talk .asked").all_inner_texts()[0], page.locator("#drawn .talk .asked").all_inner_texts()[1])
            self.assertEqual([page.locator(f"#drawn {which} .talk").get_attribute("data-good") for which in (".broken", ".mended")], ["false", "true"])
            faces = lambda: [page.locator("#drawn .talk img").nth(n).is_visible() for n in (0, 1)]
            self.assertEqual(faces(), [True, True])
            # Somebody else's run is about the price. Mum isn't in it, whatever this visitor chose.
            theirs = [{"type": "start", "kind": "price-tidy", "how": "recorded", "at": None, "note": ""}, *json.loads(live._path().read_text(encoding="utf-8"))["price-tidy"]["last"]["lines"]]
            page.route("**/api/repair", lambda route: route.fulfill(status=200, body="".join(json.dumps(line) + "\n" for line in theirs)))
            page.click("#watch")
            page.locator("#outcome", has_text="Selma asks").wait_for(timeout=15000)
            self.assertEqual((faces(), page.locator("#drawn .talk .asked b").all_inner_texts()), ([False, False], ["Linden Books"] * 2))  # Selma's new name
            # One that was cut off in the middle of a repair says so.
            end = next(n for n, x in enumerate(theirs) if x["type"] == "answer" and x["who"] == 1)
            broke_off = [*theirs[:end + 1], {"type": "done", "repaired": False, "status": "stopped", "took": 40}]
            page.unroute("**/api/repair")
            page.route("**/api/repair", lambda route: route.fulfill(status=200, body="".join(json.dumps(line) + "\n" for line in broke_off)))
            page.wait_for_selector("#watch:enabled", timeout=9000)
            page.click("#watch")
            page.locator("#outcome", has_text="cut off before the end").wait_for(timeout=15000)
            self.assertEqual(page.inner_text("#drawn .mended .score"), "Not finished")
            # The same while it was still looking: the backup is not taken for a repaired copy.
            end = next(n for n, x in enumerate(theirs) if x.get("text", "").startswith("This rule stopped working"))
            broke_off[:] = [*theirs[:end + 1], broke_off[-1]]
            page.wait_for_selector("#watch:enabled", timeout=9000)
            page.click("#watch")
            page.locator("#drawn .mended .score", has_text="Not finished").wait_for(timeout=15000)
            self.assertEqual(page.locator("#drawn .computer h3").all_inner_texts(), ["Broken copy", "Repaired copy"])
            self.assertEqual(len(asked), before)
            page.close()
            # A run from before the answers were sent one by one is drawn too, and so is one that failed.
            kept = json.loads(live._path().read_text(encoding="utf-8"))
            old, bad = kept["rename"], json.loads(json.dumps(kept["price-tidy"]))
            old["last"]["lines"] = [x for x in old["last"]["lines"] if x["type"] not in ("asks", "answer") and " wins: " not in x.get("text", "")]
            bad["last"]["lines"] = [x for x in bad["last"]["lines"] if " wins: " not in x.get("text", "") and not x.get("text", "").startswith("Put that")]
            bad["last"]["lines"][-1] |= {"repaired": False, "status": "unrepaired", "after": None, "other": None}
            for one in bad["last"]["lines"][-1]["repair"]["tries"]:
                one["chosen"] = False
            live._path().write_text(json.dumps({**kept, "rename": old, "tidy": bad}), encoding="utf-8")
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(origin + "/#break")
            for kind, score, face in (("rename", "Keeps the secret", "glad"), ("tidy", "Not repaired", "sad")):
                page.check(f'#breaks input[value="{kind}"]')
                page.click("#watch")
                page.locator("#drawn .mended .score", has_text=score).wait_for(timeout=9000)
                self.assertEqual((page.get_attribute("#drawn .mended", "data-mood"), page.locator("#drawn .mended .good").count(), page.locator("#drawn .computer h3", has_text="Repaired copy").count()),
                                 (face, 12, 1) if face == "glad" else (face, 15, 0))
                page.wait_for_function("!document.getElementById('watch').disabled")
            self.assertFalse(errors, errors)
            page.close()
            # The allowance is used up: the newest run is played as a recording, and says so.
            live.limits.own = {"day": 12, "saved": 0, "visitor": 99, "minute": 99}
            page = browser.new_page()
            page.goto(origin)
            self.assertIn("next live repair", page.text_content("#tally"))
            page.click("a[href='#judges']")
            self.assertTrue(page.evaluate("document.getElementById('judges').open"))
            page.click("#try-break")
            began = time.monotonic()
            page.click("#go")
            page.wait_for_selector("#live-kind .kind.recorded", timeout=5000)
            self.assertIn("6 times faster", page.inner_text("#live-kind"))
            page.wait_for_selector("#outcome .steps", timeout=9000)
            self.assertGreater(time.monotonic() - began, 1.5)
            page.close()
            # A previous server may briefly serve the new files with the old in-memory evidence.
            old = site.server.RequestHandlerClass.site
            del old.proof["review"]
            del old.proof["pinecone"]
            del next(r for r in old.replays if r["id"] == "rename")["examples"]
            page = browser.new_page()
            page.goto(origin)
            page.wait_for_selector("#selves .verdict svg", timeout=5000)
            self.assertTrue(page.evaluate("document.getElementById('comparison').hidden"))
            self.assertTrue(page.is_visible("#break"))
            browser.close()


if __name__ == "__main__":
    unittest.main()
