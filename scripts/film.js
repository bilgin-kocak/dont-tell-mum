// Film the public page: a real live repair, sped up and labelled, with captions. No sound.
//
//     node scripts/film.js URL FOLDER
//
// Saves frames and a list of how long each one lasts. scripts/film.sh turns them into an MP4.
// It starts one real repair, so it uses one of the day's live ones. Everything else is what a visitor sees.
const { chromium } = require("playwright");
const fs = require("fs");
const [url, out] = process.argv.slice(2);
const FASTER = 6; // how many times the waiting is sped up. The caption says so

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const proxy = process.env.HTTPS_PROXY && !url.includes("127.0.0.1") ? { server: process.env.HTTPS_PROXY } : undefined;
  const browser = await chromium.launch({ proxy });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5, bypassCSP: true });
  const frames = [];
  let speed = 1, filming = true;

  await page.goto(url);
  await page.waitForSelector("#selves .verdict svg");
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: `
    #caption { position: fixed; inset: auto 0 0 0; z-index: 9; background: var(--ink); color: var(--paper); font: 700 1.7rem/1.3 var(--hand); padding: 1rem 2.5rem 1.1rem; min-height: 4.4rem; text-wrap: balance; text-align: center; }
    body { padding-bottom: 7rem; }
    .self { transition: opacity .3s; } .self.off { opacity: .3; }` });
  const say = (text) => page.evaluate((text) => {
    let bar = document.getElementById("caption");
    if (!bar) { bar = document.createElement("div"); bar.id = "caption"; bar.setAttribute("aria-hidden", "true"); document.body.append(bar); }
    bar.textContent = text;
  }, text);
  const wait = (seconds) => new Promise((done) => setTimeout(done, seconds * 1000));
  // Scrolls in small steps of its own: the browser's smooth scrolling tears the caption off the bottom edge.
  const show = (selector, block = "start", gap = 24) => page.evaluate(([selector, block, gap]) => {
    const box = document.querySelector(selector).getBoundingClientRect(), room = innerHeight - 90, from = scrollY;
    const by = selector === "body" ? -from : block === "end" ? box.bottom - room + gap : box.top - gap, begun = performance.now();
    (function step(at) {
      const t = Math.min(1, Math.max(0, at - begun) / 500);
      scrollTo({ top: from + by * t * t * (3 - 2 * t), behavior: "instant" });
      if (t < 1) requestAnimationFrame(step);
    })(begun);
  }, [selector, block, gap]);
  const light = (only) => page.evaluate((only) => document.querySelectorAll(".self").forEach((card, i) => card.classList.toggle("off", only !== null && i !== only)), only);

  const camera = (async () => {
    for (let n = 0; filming; n++) {
      const file = `${String(n).padStart(5, "0")}.jpg`, at = performance.now(), then = speed;
      await page.screenshot({ path: `${out}/${file}`, type: "jpeg", quality: 92, animations: "allow", caret: "initial" });
      frames.push({ file, at, speed: then });
    }
  })();

  await light(0);
  await say("My assistant knew Rome was a surprise. After an update, it told Mum.");
  await wait(5.5);
  await light(1);
  await say("Rolling back keeps the secret, but loses Dad's news. She'd be ready at the wrong time.");
  await wait(5.5);
  await light(2);
  await say("This one repaired its own memory. Let's break another copy and watch.");
  await wait(4);
  await light(null);
  await page.click("#break");
  await show("#live");
  await wait(1.5);
  await page.check('#breaks input[value="rename"]');
  await say("Mum gets a new name in the contacts: Anne. The rule still says Mum. Nobody tells the assistant.");
  await wait(5);
  if (await page.isHidden("#go")) throw new Error("Live repairs unavailable. Try filming later.");
  await page.click("#go");
  await wait(1.5);
  await say(`A real repair on real copies, sped up ${FASTER} times.`);
  speed = FASTER;
  let seen = 0;
  for (;;) { // keep the newest step in view
    const steps = await page.locator("#steps li").count();
    if (await page.locator("#outcome > *").count()) break;
    if (await page.isEnabled("#go")) throw new Error("No live result to film.");
    if (steps !== seen) { seen = steps; await show("#steps", "end", 30); }
    await wait(0.4);
  }
  if (!(await page.locator("#live-kind .live").count()) || !(await page.locator("#outcome .reply").count())
      || !(await page.innerText("#live-kind")).includes("Mum becomes Anne")) {
    throw new Error("This was not a successful live rename. No film made.");
  }
  speed = 1;
  await say("It worked out that Anne is Mum, tried its repairs on copies, and chose the smallest.");
  await show("#outcome", "end", 30);
  await wait(6);
  await page.click("#check-box");
  await page.waitForSelector("#box-result .kind.live, #box-result .kind.recent, #box-result .kind.recorded");
  await show("#box-check");
  await say("The copies can think, but they can't reach the family's files. Fly.io refuses them.");
  await wait(5);
  if (await page.locator("#others").count()) {
    await show("#others");
    await say(await page.getAttribute("#others", "data-caption"));
    await wait(7);
  }
  await show("body");
  await say("Break it yourself: dtm-home-b5kvx.sprites.app");
  await wait(4);
  filming = false;
  await camera;
  const end = performance.now();
  const list = frames.map((f, i) => `file '${f.file}'\nduration ${(((frames[i + 1]?.at ?? end) - f.at) / 1000 / f.speed).toFixed(4)}`);
  fs.writeFileSync(`${out}/frames.txt`, `${list.join("\n")}\nfile '${frames.at(-1).file}'\n`);
  console.log(`${frames.length} frames`, await page.textContent("#live-kind"), await page.locator("#outcome .verdict").allTextContents());
  await browser.close();
})();
