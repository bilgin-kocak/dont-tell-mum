// Film the public page to a voice: close-ups in time with the words, and a real live repair, sped up and labelled.
//
//     node scripts/film.js URL FOLDER SCRIPT.json
//
// SCRIPT.json is the narration, one entry for each line, with the second at which every word is said (docs/phase10/script.json).
// Saves frames, how long each one lasts, and film.json: when each line has to start. scripts/film.py adds the voice and the captions.
// It starts one real repair, so it uses one of the day's live ones. Everything else is what a visitor sees, only closer.
const { chromium } = require("playwright");
const fs = require("fs");
const [url, out, script] = process.argv.slice(2);
const lines = Object.fromEntries(JSON.parse(fs.readFileSync(script)).lines.map((line) => [line.id, { ...line, words: line.captions.flat() }]));
const FASTER = 6; // how many times the waiting is sped up. A label on the picture says so
const WIDE = 1280, HIGH = 620, FPS = 30; // the captions go under the picture, so they never cover the page

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const proxy = process.env.HTTPS_PROXY && !url.includes("127.0.0.1") ? { server: process.env.HTTPS_PROXY } : undefined;
  const browser = await chromium.launch({ proxy });
  const page = await browser.newPage({ viewport: { width: WIDE, height: HIGH }, deviceScaleFactor: 1.5, bypassCSP: true });
  const frames = [], starts = {};
  let clock = 0, camera = { x: 0, y: 0, k: 1 };

  await page.goto(url);
  await page.waitForSelector("#selves .verdict svg");
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: `
    html { background: var(--enamel); }
    body { position: fixed; inset: 0 0 auto; transform-origin: 0 0; } /* so that a click can't scroll the page: only the camera moves */
    .steps-live { max-width: 38rem; } /* leaves room for the label */
    .self, .reply { transition: none; } .off { opacity: .25; }
    #hand { position: fixed; left: 0; top: 0; z-index: 9; width: 34px; height: 34px; opacity: 0; filter: drop-shadow(0 2px 3px #0006); }
    #badge { position: fixed; right: 24px; top: 20px; z-index: 9; background: var(--ink); color: var(--paper); font: 700 1.35rem/1 var(--plain); padding: .7rem 1rem; border-radius: 2rem; }
    #end { position: fixed; inset: 0; z-index: 10; background: var(--ink); color: var(--paper); display: grid; place-content: center; justify-items: center; text-align: center; gap: 1.1rem; }
    #end b { font: 700 5.4rem/1.05 var(--hand); } #end strong { font: 700 2.5rem/1.2 var(--plain); background: var(--paper); color: var(--ink); padding: .5rem 1.4rem .6rem; border-radius: .5rem; }
    #end span { font: 400 1.3rem/1.5 var(--plain); opacity: .85; }` });
  await page.evaluate(() => { // on <html>, so that they stay put when the camera moves the body
    const hand = document.createElement("div");
    hand.id = "hand";
    hand.innerHTML = '<svg viewBox="0 0 24 24" width="34" height="34"><path d="M4 2l15 11-6.6 1 3.8 7-2.9 1.5-3.7-7L4 20z" fill="#fff" stroke="#1b2823" stroke-width="1.5" stroke-linejoin="round"/></svg>';
    document.documentElement.append(hand);
  });

  // --- the picture. Nothing moves by itself, so every frame is drawn, then photographed ------------

  const shoot = async (seconds) => {
    const file = `${String(frames.length).padStart(5, "0")}.jpg`;
    await page.screenshot({ path: `${out}/${file}`, type: "jpeg", quality: 93, animations: "allow", caret: "initial" });
    frames.push({ file, seconds });
    clock += seconds;
  };
  const point = ({ x, y, k }) => page.evaluate(([x, y, k]) => { document.body.style.transform = `translate(${-x * k}px, ${-y * k}px) scale(${k})`; }, [x, y, k]);
  /** Where the camera must be to fill the picture with these parts of the page. With `text`, only as wide as their words. */
  const around = (selectors, { most = 3, margin = 26, up = 0.5, text = false } = {}) => page.evaluate(([selectors, most, margin, up, text, w, h]) => {
    const home = document.body.getBoundingClientRect(), k = home.width / document.body.offsetWidth;
    const words = (e) => { const found = [], walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), range = document.createRange(); while (walk.nextNode()) { range.selectNodeContents(walk.currentNode); found.push(...range.getClientRects()); } return found; };
    const boxes = selectors.flatMap((s) => [...document.querySelectorAll(s)]).flatMap((e) => (text ? words(e) : [e.getBoundingClientRect()])).filter((b) => b.width && b.height).map((b) => ({ l: (b.left - home.left) / k, r: (b.right - home.left) / k, t: (b.top - home.top) / k, b: (b.bottom - home.top) / k }));
    const l = Math.min(...boxes.map((b) => b.l)) - margin, r = Math.max(...boxes.map((b) => b.r)) + margin, t = Math.min(...boxes.map((b) => b.t)) - margin, b = Math.max(...boxes.map((b) => b.b)) + margin;
    const zoom = Math.max(1, Math.min(most, w / (r - l), h / (b - t)));
    return { x: Math.max(0, Math.min(w - w / zoom, (l + r - w / zoom) / 2)), y: Math.max(0, t + (b - t - h / zoom) * up), k: zoom };
  }, [selectors, most, margin, up, text, WIDE, HIGH]);
  const ease = (t) => t * t * (3 - 2 * t);
  const between = (a, b, t) => { const k = a.k * (b.k / a.k) ** t, s = Math.abs(b.k - a.k) < .01 ? t : (1 / a.k - 1 / k) / (1 / a.k - 1 / b.k); return { x: a.x + (b.x - a.x) * s, y: a.y + (b.y - a.y) * s, k }; };
  const go = async (to, seconds = 0.6) => {
    const from = camera, n = Math.round(seconds * FPS);
    for (let i = 1; i <= n; i++) { await point(between(from, to, ease(i / n))); await shoot(1 / FPS); }
    camera = to;
    await point(to);
  };
  /** Hold the picture until this second of the film. */
  const until = async (second) => { if (second > clock) await shoot(second - clock); };
  const light = (selector, only) => page.evaluate(([selector, only]) => document.querySelectorAll(selector).forEach((e, i) => e.classList.toggle("off", only !== null && i !== only)), [selector, only]);
  const press = async (selector) => { // a pointer, so that people see what is clicked
    const box = await page.locator(selector).boundingBox(), x = box.x + box.width * .62, y = box.y + box.height * .6;
    for (let i = 0; i <= 13; i++) {
      const t = ease(i / 13), s = i > 11 ? .8 : 1;
      await page.evaluate(([x, y, s, o]) => { const h = document.getElementById("hand"); h.style.opacity = o; h.style.transform = `translate(${x}px, ${y}px) scale(${s})`; }, [x + 130 * (1 - t), y + 110 * (1 - t), s, Math.min(1, i / 4)]);
      await shoot(1 / FPS);
    }
    await page.click(selector);
  };
  const away = () => page.evaluate(() => { document.getElementById("hand").style.opacity = 0; });

  // --- the voice ----------------------------------------------------------------------------------

  const say = (id) => { starts[id] = clock; };
  const at = (id, word) => { const line = lines[id], w = line.words.find((w) => w.text.toLowerCase().replace(/[^a-z0-9']/g, "") === word); if (!w) throw new Error(`No "${word}" in ${id}`); return starts[id] + w.start - line.start; };
  const end = (id) => starts[id] + lines[id].end - lines[id].start;

  // --- the film -----------------------------------------------------------------------------------

  const [today, backup, repaired] = [1, 2, 3].map((n) => `.self:nth-child(${n})`);
  await light(".self", 0);
  camera = await around([`${today} .short`, `${today} .verdict`], { most: 3.2 });
  await point(camera);
  say("told");
  await until(at("told", "it") - .1);
  await go(await around([today], { most: 2.4 }), .7);
  await until(end("told") + .25);

  say("forgot");
  await light(".self", null);
  await go(await around(["h1"], { most: 2.4, margin: 40, text: true }), .7);
  await until(end("forgot") + .35);

  say("backup");
  await light(".self", 1);
  await go(await around([backup], { most: 2.4 }), .8);
  await until(at("backup", "heard") - .1);
  await go(await around([`${backup} h2, ${backup} h3`, `${backup} .verdict`, `${backup} .short`], { most: 3.2, margin: 18 }), .6);
  await until(end("backup") + .3);

  say("repaired");
  await light(".self", 2);
  await go(await around([repaired], { most: 2.4 }), .7);
  await until(end("repaired") + .3);

  say("break");
  await light(".self", null);
  await go({ x: 0, y: 0, k: 1 }, .6);
  await until(at("break", "break") - .3);
  await press("#break");
  await page.waitForSelector("#live:not([hidden])");
  await away();
  await go(await around(["#live-title", "#secret", "#breaks", "#secret-what", "#break-what", "#go"], { most: 1.6, text: true }), .6);
  await until(at("break", "work") - .45);
  await press('#secret label:has(input[value="price"])');
  await shoot(.25);
  await away();
  await go(await around(["#whose", "#secret", "#secret-what"], { most: 2.3, margin: 60, text: true }), .6);
  await until(end("break") + .3);

  say("rename");
  await go(await around(["#wrong", "#break-what", "#breaks label:first-child", "#go"], { most: 2, margin: 48, text: true }), .6);
  await until(end("rename") - .1);
  await press("#go");
  await away();

  say("works");
  await page.evaluate((n) => { const b = document.createElement("div"); b.id = "badge"; b.textContent = `Sped up ${n} times`; document.documentElement.append(b); }, FASTER);
  await page.waitForSelector("#steps li");
  // This part can't be drawn frame by frame: the page is filmed as it changes, and the camera follows the newest step.
  let seen = 0, last = performance.now(), from = camera, to = camera, since = last;
  while (!(await page.locator("#outcome > *").count())) {
    const steps = await page.locator("#steps li").count(), now = performance.now();
    if (steps !== seen) {
      seen = steps;
      from = camera; since = now;
      const low = await around(["#live-kind", "#steps"], { most: 1.42, margin: 18 });
      const box = await around(["#steps li:last-child"], { most: 1.42, margin: 18 });
      to = { x: Math.max(0, low.x), k: 1.42, y: Math.max(low.y, box.y) };
      const bottom = await page.evaluate(() => { const home = document.body.getBoundingClientRect(), k = home.width / document.body.offsetWidth; return (document.querySelector("#steps").getBoundingClientRect().bottom - home.top) / k; });
      const top = await page.evaluate(() => { const home = document.body.getBoundingClientRect(), k = home.width / document.body.offsetWidth; return (document.querySelector("#live-kind").getBoundingClientRect().top - home.top) / k; });
      to.y = Math.max(top - 14, bottom + 26 - HIGH / to.k);
    }
    camera = between(from, to, ease(Math.min(1, (now - since) / 1000 / FASTER / .45)));
    await point(camera);
    await shoot(0);
    const then = performance.now();
    frames.at(-1).seconds = (then - last) / 1000 / FASTER;
    clock += frames.at(-1).seconds;
    last = then;
  }
  if ((await page.textContent("#live-kind")).includes("Recorded")) throw new Error("That was a recording, not a live repair. Film again later");
  await go(await around(["#steps li:nth-last-child(-n+6)"], { most: 1.5 }), .5);
  await until(end("works") + .25);
  await page.evaluate(() => document.getElementById("badge").remove());

  say("look");
  await go(await around(["#outcome > :first-child", "#outcome .pair"], { most: 1.6 }), .5);
  await until(at("look", "before") - .15);
  await light("#outcome .reply", 0);
  await go(await around(["#outcome .reply:nth-child(1)"], { most: 2.3 }), .5);
  await until(at("look", "after") - .15);
  await light("#outcome .reply", 1);
  await go(await around(["#outcome .reply:nth-child(2)"], { most: 2.3 }), .5);
  await until(end("look") + .3);

  await light("#outcome .reply", null);
  await page.evaluate(() => document.getElementById("check-box").click());
  await page.waitForSelector("#box-result .kind.live, #box-result .kind.recent, #box-result .kind.recorded");
  say("box");
  camera = await around(["#box-check"], { most: 1.8, text: true });
  await point(camera);
  await until(at("box", "but") - .1);
  await go(await around(["#box-result"], { most: 2.1, margin: 40, text: true }), .6);
  await until(end("box") + .3);

  say("blind");
  camera = await around(["#others-title", "#others-intro", "#secrets"], { most: 1.25, up: 0 });
  await point(camera);
  await until(at("blind", "didn't") - .25);
  await go(await around(["#secrets thead", "#secrets tbody:first-of-type tr:nth-child(-n+9)"], { most: 1.9, margin: 16, up: 0 }), .6);
  await until(at("blind", "but") - .2);
  await go(await around(["#real > h3:first-child", "#real > table:first-of-type"], { most: 2.1, margin: 16, up: 0 }), .8);
  await until(end("blind") + .35);

  say("mum");
  camera = { x: 0, y: 0, k: 1 };
  await point(camera);
  await until(at("mum", "just") - .15);
  await page.evaluate((address) => {
    const card = document.createElement("div");
    card.id = "end";
    for (const [tag, text] of [["b", "Don't Tell Mum"], ["strong", address], ["span", "The family is made up. The AI, the repair and the tests are real."], ["span", "Runs on Fly.io Sprites, with Claude and Box. My voice, made with ElevenLabs."]]) { const e = document.createElement(tag); e.textContent = text; card.append(e); }
    document.documentElement.append(card);
  }, new URL(url).host);
  await shoot(end("mum") + 3 - clock);

  fs.writeFileSync(`${out}/frames.txt`, `${frames.map((f) => `file '${f.file}'\nduration ${f.seconds.toFixed(4)}`).join("\n")}\nfile '${frames.at(-1).file}'\n`);
  fs.writeFileSync(`${out}/film.json`, JSON.stringify({ seconds: clock, starts }, null, 1));
  console.log(`${frames.length} frames, ${clock.toFixed(1)} s`, await page.textContent("#live-kind"), await page.locator("#outcome .verdict").allTextContents());
  await browser.close();
})();
