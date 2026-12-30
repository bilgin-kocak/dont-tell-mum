// Film the demo video, scene by scene: drawn scenes, made from the saved output of real runs, and close-ups of the public page.
//
//     node scripts/film.js URL FOLDER RUNS.json [SCENE,SCENE]
//
// RUNS.json holds every line the public page sent during two real repairs: one of a typed secret, one of a client's price.
// Each scene goes into its own folder, so several can be filmed at the same time. scripts/film.py joins them and adds the voice,
// the sounds and the captions. It starts no repair, so visitors keep the day's live ones. "box" makes one real check.
const { chromium } = require("playwright");
const fs = require("fs");
const [url, out, runs, only] = process.argv.slice(2);
const { vase, price } = JSON.parse(fs.readFileSync(runs));
const FPS = 30, FASTER = 7; // how many times the repair is sped up. A label on the picture says so
const SECRET = "I broke Mum's favourite vase and taped it back together";

// The film, in seconds. The words start at the times in docs/phase13/script.json.
const SCENES = { draft: [0, 3.85], vase: [3.85, 8.2], secret: [8.2, 12], broken: [12, 14.05], shock: [14.05, 18.1], repair: [18.1, 31.3], box: [31.3, 34.1], replies: [34.1, 42.5], client: [42.5, 47.2], tests: [47.2, 51.2], try: [51.2, 53.4], joke: [53.4, 57.2], end: [57.2, 60] };
const from = (scene) => SCENES[scene][0], [TURN2, TURN3, SUM] = [36.95, 39.65, 41.0], SPRITE = 29.55, NOTPRICE = 46.0, ASKS = 54.05, FALLS = 55.6;
const seen = (text) => from("repair") + vase.find((l) => l.text?.startsWith(text)).s / FASTER;
const SOUNDS = [
  ["keys", .15, .3, 1.5], ["pop", 2.02, .7], ["scratch", 3.12, .75], ["smash", 4.36, .85], ["tape", 6.3, .6], ["pop", 7.0, .35],
  ["keys", 8.3, .4, 1.1], ["keys", 9.85, .4, .3], ["keys", 10.95, .4, .3], ["pop", 12.68, .35], ["oops", 13.62, .55], ["pop", 14.1, .35], ["pop", 14.8, .35], ["pop", 15.95, .5],
  ["oops", from("repair") + vase.find((l) => l.type === "broke").s / FASTER, .6], ["pop", seen("This rule stopped"), .6], ["pop", seen("Trying them") + .15, .55], ["pop", seen("Trying them") + .3, .55],
  ["tick", seen("Trying them") + .8, .5, 2.4], ["chime", seen("Put that repair") - .4, .8], ["pop", SPRITE, .5], ["pop", SPRITE + .16, .5],
  ["pop", 31.95, .3], ["thud", 32.35, .8], ["pop", 32.75, .4], ["oops", 34.4, .6], ["ding", TURN2 + .3, .55], ["pop", TURN3 + .3, .6], ["pop", SUM, .5], ["pop", 42.6, .4], ["pop", 43.05, .4], ["pop", NOTPRICE, .5],
  ["tick", 47.3, .3, 1.9], ["pop", 52.95, .35], ["ding", ASKS, .7], ["clink", FALLS + .26, .9],
].map(([file, at, volume, seconds]) => ({ file, at: +at.toFixed(3), volume, seconds }));

(async () => {
  const names = only ? only.split(",") : Object.keys(SCENES);
  fs.mkdirSync(out, { recursive: true });
  fs.writeFileSync(`${out}/film.json`, JSON.stringify({ seconds: SCENES.end[1], scenes: SCENES, sounds: SOUNDS }, null, 1));
  const browser = await chromium.launch({ proxy: process.env.HTTPS_PROXY && !url.includes("127.0.0.1") ? { server: process.env.HTTPS_PROXY } : undefined });
  const open = async (density) => { // the picture is 1920 by 930, so a higher density means bigger letters: at 10 / 3 it is the page as on a phone
    const page = await browser.newPage({ viewport: { width: 1920 / density, height: 930 / density }, deviceScaleFactor: density, bypassCSP: true });
    page.setDefaultTimeout(15000);
    await page.route("**/api/repair", () => {}); // never start a repair here
    await page.goto(url);
    await page.waitForSelector("#selves .verdict svg", { state: "attached" });
    await page.evaluate(() => document.fonts.ready);
    return page;
  };
  const camera = (page, name) => {
    const [begin, end] = SCENES[name], total = Math.round(end * FPS) - Math.round(begin * FPS), folder = `${out}/${name}`;
    fs.rmSync(folder, { recursive: true, force: true });
    fs.mkdirSync(folder, { recursive: true });
    const film = { n: 0, total, t: () => film.n / FPS };
    film.shoot = async () => { if (film.n < total) await page.screenshot({ path: `${folder}/${String(film.n++).padStart(5, "0")}.jpg`, type: "jpeg", quality: 93, animations: "allow", caret: "initial" }); };
    return film;
  };

  // --- drawn scenes -------------------------------------------------------------------------------

  const drawn = names.filter((name) => !["secret", "broken", "box", "try"].includes(name));
  if (drawn.length) {
    const page = await open(1.5);
    await page.evaluate((all) => Object.assign(window, all), { FASTER, FILMED: new URL(url).host, SPRITE: SPRITE - from("repair"), TURNS: [TURN2 - from("replies"), TURN3 - from("replies")], SUM: SUM - from("replies"), NOTPRICE: NOTPRICE - from("client"), ASKS: ASKS - from("joke"), FALL: FALLS - from("joke") });
    await page.addScriptTag({ path: `${__dirname}/stage.js` });
    await page.evaluate(([vase, price]) => window.stage(vase, price), [vase, price]);
    for (const name of drawn) {
      const film = camera(page, name);
      while (film.n < film.total) { await page.evaluate(([name, t]) => window.scene(name, t), [name, film.t()]); await film.shoot(); }
    }
    await page.close();
  }

  // --- close-ups of the public page ---------------------------------------------------------------

  const near = async (name, density, act) => {
    if (!names.includes(name)) return;
    const page = await open(density), film = camera(page, name), WIDE = 1920 / density, HIGH = 930 / density, ease = (t) => t * t * (3 - 2 * t);
    await page.addStyleTag({ content: `html { background: var(--enamel); } body { position: fixed; inset: 0 0 auto; transform-origin: 0 0; } /* so that a click can't scroll the page: only the camera moves */
      #hand { position: fixed; left: 0; top: 0; z-index: 9; opacity: 0; filter: drop-shadow(0 2px 3px #0006); } #tip { pointer-events: none; position: fixed; z-index: 9; left: 50%; translate: -50% 0; white-space: nowrap; background: var(--ink); color: var(--paper); font: 700 ${62 / density}px/1 var(--plain); padding: .5em .8em .55em; border-radius: 3em; }` });
    await page.evaluate((size) => { const hand = document.createElement("div"); hand.id = "hand"; hand.innerHTML = `<svg viewBox="0 0 24 24" width="${size}" height="${size}"><path d="M4 2l15 11-6.6 1 3.8 7-2.9 1.5-3.7-7L4 20z" fill="#fff" stroke="#1b2823" stroke-width="1.5" stroke-linejoin="round"/></svg>`; document.documentElement.append(hand); }, 58 / density);
    let eye = { x: 0, y: 0, k: 1 };
    const cam = {
      page, film,
      point: (to) => { eye = to; return page.evaluate(([x, y, k]) => { document.body.style.transform = `translate(${-x * k}px, ${-y * k}px) scale(${k})`; }, [to.x, to.y, to.k]); },
      /** Where the camera must be to fill the picture with these parts of the page. */
      around: (selectors, { most = 3, margin = 20, up = .5 } = {}) => page.evaluate(([selectors, most, margin, up, w, h]) => {
        const home = document.body.getBoundingClientRect(), k = home.width / document.body.offsetWidth;
        const boxes = selectors.flatMap((s) => [...document.querySelectorAll(s)]).map((e) => e.getBoundingClientRect()).filter((b) => b.width && b.height).map((b) => ({ l: (b.left - home.left) / k, r: (b.right - home.left) / k, t: (b.top - home.top) / k, b: (b.bottom - home.top) / k }));
        const l = Math.min(...boxes.map((b) => b.l)) - margin, r = Math.max(...boxes.map((b) => b.r)) + margin, t = Math.min(...boxes.map((b) => b.t)) - margin, b = Math.max(...boxes.map((b) => b.b)) + margin, zoom = Math.max(1, Math.min(most, w / (r - l), h / (b - t)));
        return { x: Math.max(0, Math.min(w - w / zoom, (l + r - w / zoom) / 2)), y: Math.max(0, t + (b - t - h / zoom) * up), k: zoom };
      }, [selectors, most, margin, up, WIDE, HIGH]),
      go: async (to, seconds) => { const a = eye, n = Math.round(seconds * FPS); for (let i = 1; i <= n; i++) { const s = ease(i / n); await cam.point({ x: a.x + (to.x - a.x) * s, y: a.y + (to.y - a.y) * s, k: a.k * (to.k / a.k) ** s }); await film.shoot(); } eye = to; },
      /** Hold the picture until this second of the film. */
      until: async (second) => { while (film.t() < second - from(name) - .001 && film.n < film.total) await film.shoot(); },
      type: async (selector, text, second, seconds) => { await cam.until(second); await page.focus(selector); const n = Math.max(1, Math.round(seconds * FPS)); for (let i = 1; i <= n; i++) { await page.fill(selector, text.slice(0, Math.ceil(text.length * i / n))); await film.shoot(); } },
      /** A pointer comes in and presses, so that the press happens at this second. */
      press: async (selector, second) => {
        const box = await page.locator(selector).boundingBox(), x = box.x + Math.min(box.width * .6, box.width - 20), y = box.y + box.height * .55;
        await cam.until(second - .4);
        for (let i = 0; i <= 12; i++) { const s = ease(i / 12); await page.evaluate(([x, y, s, o]) => { const h = document.getElementById("hand"); h.style.opacity = o; h.style.transform = `translate(${x}px, ${y}px) scale(${s})`; }, [x + 60 * (1 - s), y + 50 * (1 - s), i > 10 ? .82 : 1, Math.min(1, i / 4)]); if (i < 12) await film.shoot(); }
        await page.click(selector);
        await film.shoot();
        await page.evaluate(() => { document.getElementById("hand").style.transform += " scale(1.2)"; });
      },
      tip: (text, where) => page.evaluate(([text, where]) => { document.getElementById("tip")?.remove(); const e = document.createElement("div"); e.id = "tip"; e.textContent = text; Object.assign(e.style, where); document.documentElement.append(e); }, [text, where]),
    };
    await act(cam, page);
    await cam.until(SCENES[name][1]);
    await page.close();
  };
  const form = async (page) => {
    await page.evaluate(() => { document.getElementById("break").click(); document.querySelector('#secret input[value="own"]').click(); });
    await page.waitForSelector("#own-secret");
    await page.evaluate(() => { for (const id of ["own-secret", "own-person", "own-other"]) document.getElementById(id).placeholder = ""; });
  };

  await near("secret", 10 / 3, async (cam, page) => {
    await form(page);
    const whole = await cam.around(["#own label:first-child", "#own-secret", ".names"], { most: 1.9, margin: 14 });
    await cam.point({ ...whole, k: whole.k * .985 });
    await cam.type("#own-secret", SECRET, 8.3, 1.1);
    await cam.type("#own-other", "Dad", 9.85, .3);
    await cam.type("#own-person", "Mum", 10.95, .3);
    await page.evaluate(() => document.activeElement.blur());
  });
  await near("broken", 10 / 3, async (cam, page) => {
    await form(page);
    for (const [id, text] of [["own-secret", SECRET], ["own-person", "Mum"], ["own-other", "Dad"]]) await page.fill(`#${id}`, text);
    await cam.point(await cam.around(["#wrong", "#breaks", "#break-what", "#go"], { most: 1.9, margin: 12 }));
    await cam.press('#breaks label:has(input[value="rename"])', 12.68);
    await cam.press("#go", 13.62);
  });
  await near("box", 10 / 3, async (cam, page) => {
    await page.evaluate(() => { for (let e = document.getElementById("route"); e; e = e.parentElement) if (e.tagName === "DETAILS") e.open = true; });
    const item = '#route li:has([role="status"])';
    await page.evaluate((item) => { const e = document.querySelector(item).querySelector('[role="status"]'); e.style.minHeight = `${e.offsetHeight}px`; e.style.visibility = "hidden"; }, item); // the recorded answer, until the live one is there
    await cam.point(await cam.around([item], { most: 2.4, margin: 14 }));
    const answer = page.waitForResponse("**/api/box");
    await cam.press(`${item} button`, 31.95);
    await answer;
    await page.waitForSelector(`${item} .kind.live, ${item} .kind.recent`, { state: "attached" });
    await cam.until(32.35);
    await page.evaluate((item) => { document.querySelector(item).querySelector('[role="status"]').style.visibility = ""; document.getElementById("hand").style.opacity = 0; }, item);
    console.log("box:", await page.innerText(`${item} [role="status"]`));
    await cam.until(32.75);
    await cam.tip("A copy can't send anything", { left: "auto", right: "24px", bottom: "22px", translate: "none" });
  });
  await near("try", 1.5, async (cam, page) => {
    await page.waitForSelector("#picture[data-mood=broken]");
    await cam.tip(new URL(url).host, { left: "auto", right: "24px", bottom: "22px", translate: "none" });
    await cam.point({ x: 0, y: 0, k: 1 });
    await cam.until(51.6);
    await cam.go(await cam.around(["#break", "h1"], { most: 1.6, margin: 30, up: 1 }), .9);
    await cam.press("#break", 52.95);
  });
  await browser.close();
})();
