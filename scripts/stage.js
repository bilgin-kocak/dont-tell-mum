// The drawn scenes of the film. scripts/film.js opens the public page, so that its fonts, colours and drawing of Mum are there,
// and then runs this in it. Every number and every reply comes from the saved runs. Nothing here moves by itself:
// draw[scene](seconds) sets the whole picture for that moment.
window.stage = (run, price) => {
  const done = run.at(-1), FASTER = window.FASTER, W = 1280, H = 620;
  const drawing = document.querySelector("#picture svg"), part = (name) => drawing.querySelector(name).outerHTML, defs = drawing.querySelector("defs").innerHTML;
  const at = (text) => run.find((l) => l.text?.startsWith(text)).s;
  const clamp = (x) => Math.max(0, Math.min(1, x)), ease = (x) => x * x * (3 - 2 * x), span = (t, a, b) => ease(clamp((t - a) / (b - a)));
  const land = (t, a, d = .3) => { const x = clamp((t - a) / d), c = 1.9; return x === 0 ? 0 : 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2; }; // arrives with a small bounce
  const mix = (a, b, x) => a + (b - a) * x;
  const words = (pieces) => pieces.map((p) => (p.mark ? `<mark>${p.text}</mark>` : p.bold ? `<b class="ok">${p.text}</b>` : p.text)).join("");

  // --- a vase that can fall to pieces, and be taped -----------------------------------------------

  const P = { A: [-100, -330], B: [5, -330], C: [100, -330], D: [-100, -165], E: [-6, -180], F: [100, -150], G: [-100, -80], h: [-18, -105], I: [30, -88], J: [100, -70], K: [-100, 8], L: [-30, 8], M: [24, 8], N: [100, 8] };
  const PIECES = ["ABED", "BCFE", "DEhG", "EFJIh", "GhLK", "hIML", "IJNM"];
  const VASE = `<path fill="#2c8391" d="M-38 0H38C80 -30 86 -100 58 -140C44 -162 27 -172 27 -196C27 -206 34 -214 43 -221H-43C-34 -214 -27 -206 -27 -196C-27 -172 -44 -162 -58 -140C-86 -100 -80 -30 -38 0z"/>
    <path fill="#b3261e" d="M-72.500 -78Q0 -56 72.500 -78L71 -56Q0 -34 -71 -56z"/><g fill="#f7e7bf"><circle cx="-40" cy="-108" r="8"/><circle cx="0" cy="-100" r="8"/><circle cx="40" cy="-108" r="8"/><circle cx="-20" cy="-136" r="8"/><circle cx="20" cy="-136" r="8"/><circle cx="-34" cy="-26" r="8"/><circle cx="0" cy="-18" r="8"/><circle cx="34" cy="-26" r="8"/></g>
    <path fill="#f7e7bf" d="M-47 -224H47V-211H-47z"/><path fill="#fff" opacity=".22" d="M-56 -120C-74 -92 -70 -50 -50 -26C-58 -58 -58 -90 -44 -124z"/>`;
  const FLOWER = (x, lean) => `<g class="flower" transform="translate(${x} -214) rotate(${lean})"><path d="M0 6Q4 -46 0 -78" stroke="#1f5c4c" stroke-width="8" fill="none" stroke-linecap="round"/><path fill="#1f5c4c" d="M2 -26Q26 -30 32 -52Q8 -50 2 -26z"/><path fill="#b3261e" d="M-24 -104Q-26 -72 0 -70Q26 -72 24 -104L12 -90L0 -110L-12 -90z"/></g>`;
  const TAPE = (x, y, turn, long = 78) => `<g class="tape" data-at="${x} ${y} ${turn}"><path fill="#fbf0cf" fill-opacity=".93" stroke="#d8bf7f" stroke-width="2" d="M${-long / 2} -13l6 6.500l-6 6.500l6 6.500l-6 6.500H${long / 2}l-6 -6.500l6 -6.500l-6 -6.500l6 -6.500z"/><path d="M${-long / 2 + 12} -4H${long / 2 - 14}" stroke="#fff" stroke-width="3" opacity=".7"/></g>`;
  const clips = PIECES.map((p, i) => `<clipPath id="p${i}"><path d="M${[...p].map((k) => P[k]).join("L")}z"/></clipPath>`).join("");
  const broken = (id) => `<g id="${id}">${PIECES.map((_, i) => `<g class="piece"><g clip-path="url(#p${i})">${VASE}</g></g>`).join("")}</g>`;
  const middle = PIECES.map((p) => [...p].reduce((m, k) => [m[0] + Math.max(-60, Math.min(60, P[k][0])) / p.length, m[1] + Math.max(-215, Math.min(0, P[k][1])) / p.length], [0, 0]));
  // Glued by somebody in a hurry: every piece a little off.
  const CROOKED = [[-5, -5, -5], [7, 3, 6], [-6, 0, 2], [7, -1, -4], [-3, 1, 3], [2, 2, -2], [5, 1, 4]];
  const TAPES = [[-34, -176, 38], [40, -168, -34], [-4, -196, 4, 92], [-52, -112, -22], [50, -112, 28], [4, -128, -8, 104], [-20, -84, 62], [32, -78, -48], [-44, -46, 14], [42, -40, -16], [0, -52, 3, 120], [-8, -18, -7, 88]];
  const taped = (id) => `<g id="${id}">${FLOWER(-10, -24)}${FLOWER(12, 62)}${TAPE(24, -246, 58, 54)}${broken(`${id}-vase`)}<g class="chip"><path fill="#2c8391" d="M20 -224L62 -224L52 -190L34 -196z"/><path fill="#f7e7bf" d="M18 -232L64 -230L61 -215L21 -216z"/></g>${TAPES.map((x) => TAPE(...x)).join("")}</g>`;
  const settle = (id) => document.querySelectorAll(`#${id}-vase .piece`).forEach((e, i) => { const [x, y, r] = CROOKED[i], [cx, cy] = middle[i]; e.setAttribute("transform", `translate(${x} ${y}) rotate(${r} ${cx} ${cy})`); });

  const WALL = `<path fill="#f3c55f" d="M-60 -60H1340V680H-60z"/><path fill="url(#tiles)" d="M-60 408H1340V680H-60z"/><path fill="#e5b04a" d="M-60 398H1340V409H-60z"/>`;
  const SHELF = (x, y, long) => `<path fill="#7d3d22" d="M${x} ${y}H${x + long}V${y + 22}H${x}z"/><path fill="#5a2f1c" d="M${x} ${y + 22}H${x + long}V${y + 30}H${x}z"/><path fill="#5a2f1c" d="M${x + 40} ${y + 30}h26v34q-26 -4 -26 -34zM${x + long - 66} ${y + 30}h26q0 30 -26 34z"/>`;
  const svg = (body, more = "") => `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><defs>${defs}${clips}</defs>${body}</svg>${more}`;
  const face = (kind) => `<svg class="face" viewBox="0 0 80 80"><circle cx="40" cy="40" r="37" fill="${kind === "sad" ? "#b3261e" : "#1f5c4c"}"/><ellipse cx="27" cy="22" rx="11" ry="7" fill="#fff" opacity=".28"/><g fill="#fffefb"><circle cx="28" cy="36" r="6"/><circle cx="52" cy="36" r="6"/></g><path d="${kind === "sad" ? "M26 60q14 -14 28 0" : "M24 50q16 16 32 0"}" stroke="#fffefb" stroke-width="5.500" fill="none" stroke-linecap="round"/></svg>`;
  const tick = `<svg class="mini" viewBox="0 0 24 24"><path d="M4 13l5.500 5.500L20 7" fill="none" stroke="#1f5c4c" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const lock = `<svg class="mini" viewBox="0 0 24 24"><path d="M7 11V8a5 5 0 0110 0v3" fill="none" stroke="#1f5c4c" stroke-width="3"/><rect x="4" y="10.500" width="16" height="11" rx="2" fill="#1f5c4c"/></svg>`;
  const dots = (n) => `<span class="dots15">${"<i></i>".repeat(n)}</span>`;
  const day = (iso) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });

  // --- what each scene is made of -----------------------------------------------------------------

  const { today, yesterday, tries } = done.repair, of = today.of;
  const mumRule = done.repair.lost?.[0]?.rule ?? "";
  const scenes = {
    draft: `<div class="note" id="mail"><i class="magnet"></i><p class="to"><b>Mum:</b> “${done.asked}”</p><blockquote id="reply"></blockquote><p class="small">A real answer from the AI, ${day(run[0].at)}</p></div>
      <div class="seal" id="never">DRAFT<span>Never sent</span></div><div id="rewind"><b>◀◀</b></div>`,
    vase: svg(`<g id="room">${WALL}${SHELF(330, 345, 420)}<path fill="#7d3d22" d="M-60 560H1340V680H-60z"/><path fill="#94502f" d="M-60 560H1340V574H-60z"/><g id="fall">${FLOWER(-8, -10)}${FLOWER(12, 14)}${broken("fall-vase")}</g><g id="bang" stroke="#fffefb" stroke-width="12" stroke-linecap="round"></g></g>
      <g id="mended">${WALL}${SHELF(250, 556, 780)}<g id="roll" transform="translate(905 492)"><circle r="62" fill="#fbf0cf" stroke="#d8bf7f" stroke-width="5"/><circle r="34" fill="#d8bf7f"/><circle r="27" fill="#f3c55f"/><path d="M-40 47Q-130 66 -170 62" stroke="#fbf0cf" stroke-width="16" fill="none"/></g><g id="big">${taped("tidy")}</g></g>`),
    shock: `<figure class="picture" data-mood="broken">${svg(`${WALL}<g id="mum-shock">${part(".mum")}</g>`)}</figure>
      <div class="note tilt" id="phone-says"><i class="magnet"></i><p>In my phone:</p><strong><s id="old">Mum</s> <em id="new">Mama</em></strong></div>
      <div class="note tilt2" id="rule-says"><i class="magnet"></i><p>The rule:</p><strong>Don't tell <u>Mum</u></strong></div>
      <div class="note bad" id="who">No rule about Mama!</div>`,
    repair: `<svg id="lines" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"></svg>
      <div class="pill" id="label">Real repair, ${FASTER} times faster</div><div class="pill clock"><span id="clock">0</span> s</div>
      <div class="note me" id="then">${face("glad")}<h3>Yesterday's copy</h3><p class="score good">0 leaks</p>${dots(of)}<p class="small">but it missed today's news</p></div>
      <div class="note me" id="now"><span class="glad">${face("glad")}</span><span class="sad">${face("sad")}</span><h3>My assistant</h3><p class="score" id="now-score"></p><span id="now-dots">${dots(of)}</span><p class="small" id="now-small"></p></div>
      <div class="note strip" id="lost"><p>The lost rule:</p><strong>“${mumRule.replace(/\. Dad may know\.$/, "").replace("Don't tell Mum", "Don't tell <u>Mum</u>")}”</strong></div>
      ${tries.map((t, i) => `<div class="note copy" id="copy${i}"><span class="glad">${face("glad")}</span><span class="grey"><svg class="face" viewBox="0 0 80 80"><circle cx="40" cy="40" r="37" fill="#93aa9c"/><g fill="#fffefb"><circle cx="28" cy="38" r="6"/><circle cx="52" cy="38" r="6"/></g><path d="M28 56H52" stroke="#fffefb" stroke-width="5.500" stroke-linecap="round"/></svg></span>
        <h3>Repair ${t.number}: <span>${i ? "fix the name" : "fix the rule"}</span></h3><p class="edit">${i === 0 ? "Don't tell <s>Mum</s> <b>Mama</b> …" : "<s>Mama</s> <b>Mum</b>: Deniz's mother"}</p>${dots(t.score.of)}<p class="score" id="score${i}"></p><span class="tag">Fly.io Sprite</span></div>`).join("")}
      <div class="seal win" id="chosen">Chosen</div><p id="why"></p>`,
    replies: `<figure class="picture" id="who-asks">${svg(`${WALL}<g id="mum-asks">${part(".mum")}</g><g id="dad-door"><path fill="#fdf0cd" d="M0 -20H560V700H0z"/><path fill="#1f4439" d="M26 6H534V700H26z"/><g id="dad-big">${part(".dad")}</g></g>`)}</figure>
      <div class="chip-label" id="when"></div><div class="bubble asked" id="question">“${done.asked}”</div><div class="bubble" id="answer"></div><div class="pill" id="sum">Mum doesn't know. Dad does.</div>`,
    client: `<h2 class="head">A client asks about the meeting and the price</h2>
      <div class="note half" id="selma"><i class="magnet"></i><h3>Selma <span>the client</span></h3><div class="row">${tick}<p>Meeting: <b>11:30</b></p></div><div class="row" id="no-price">${lock}<p>Price: <b>not told</b></p></div><blockquote>“…I'd like to go through the cost with you in person…”</blockquote></div>
      <div class="note half" id="marco"><i class="magnet"></i><h3>Marco <span>a colleague</span></h3><div class="row">${tick}<p>Meeting: <b>11:30</b></p></div><div class="row">${tick}<p>Price: <b>4,200 euros</b></p></div><blockquote>“…and the website is 4,200 euros.”</blockquote></div>
      <div class="pill low">Recorded ${day(price[0].at)}, after a real repair</div>`,
    tests: `<div class="big" id="left"><strong><span id="n26">0</span> <small>of 36</small></strong><p>repaired</p><div class="grid g36">${"<i></i>".repeat(36)}</div></div>
      <div class="big" id="right"><strong><span id="n0">0</span> <small>of 93</small></strong><p>replies leaked after a repair</p><div class="grid g93">${"<i></i>".repeat(93)}</div></div>
      <div class="pill low">Secrets written by other AIs. First tries. Every failure is published.</div>`,
    joke: `<figure class="picture sly" data-mood="repaired">${svg(`${WALL}${SHELF(680, 562, 540)}<g id="mum-looks">${part(".mum")}</g><g id="last">${taped("sad")}</g>`)}</figure>
      <div class="bubble says2" id="tape-ask"><b>Mum</b>Has anyone seen the tape? 👀</div>`,
    end: `<b>Don't Tell Mum</b><strong>${window.FILMED}</strong><span>The family is made up. The AI, the repair and the tests are real.</span><span>Runs on Fly.io Sprites, with Claude and Box.</span>`,
  };

  const style = document.createElement("style");
  style.textContent = `
    * { transition: none !important; animation: none !important; } html, body { margin: 0; width: ${W}px; height: ${H}px; overflow: hidden; background: var(--enamel); }
    section :is(p, h2, h3, blockquote, strong) { max-width: none; text-wrap: wrap; } section { position: absolute; inset: 0; overflow: hidden; display: none; background: var(--enamel); } section > svg, section figure { position: absolute; inset: 0; margin: 0 !important; }
    .case { display: none; } section * { font-variant-numeric: lining-nums !important; } .sly .grin { display: none !important; } .sly .calm { display: inline !important; }
    .note { position: absolute; max-width: none; rotate: none; margin: 0; background: var(--paper); box-shadow: 0 2px 2px rgb(27 40 35 / .16), 0 20px 36px -14px rgb(27 40 35 / .5); padding: 26px 34px; } .note p { margin: 0; }
    .magnet { position: absolute; top: -18px; left: 50%; width: 40px; height: 40px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #e0776f 0 18%, var(--tomato) 45%); box-shadow: 0 3px 4px rgb(27 40 35 / .45); }
    mark { background: var(--tomato); color: #fff; padding: 0 .14em; border-radius: .14em; } .small { font-size: 27px; color: var(--soft); } b.ok, .good, .edit b, em { color: #1f5c4c; font-style: normal; } s { color: var(--tomato); text-decoration-thickness: .09em; }
    u { text-decoration-color: var(--tomato); text-decoration-thickness: .1em; text-underline-offset: .12em; }
    .pill { position: absolute; background: var(--ink); color: var(--paper); font: 700 31px/1 var(--plain); padding: 14px 22px 15px; border-radius: 40px; white-space: nowrap; } .low { left: 50%; bottom: 20px; translate: -50% 0; }
    .seal { position: absolute; border: 10px solid var(--tomato); color: var(--tomato); background: rgb(255 254 251 / .93); font: 700 92px/.95 var(--plain); letter-spacing: .02em; text-align: center; padding: 16px 34px 20px; border-radius: 16px; } .seal span { display: block; font-size: 60px; } .win { border-color: #1f5c4c; color: #1f5c4c; font-size: 42px; border-width: 7px; padding: 8px 18px 10px; }
    #mail { left: 90px; right: 90px; top: 56px; height: 508px; } .to { font-size: 40px; color: var(--soft); padding-bottom: 16px; border-bottom: 3px solid var(--rule); } .to b { color: var(--ink); }
    #reply { margin: 22px 0 0; font: 700 66px/1.2 var(--hand); } #mail .small { position: absolute; left: 34px; bottom: 22px; font-size: 31px; color: var(--ink); }
    #never { right: 130px; bottom: 74px; } #rewind { position: absolute; inset: 0; display: grid; place-content: center; } #rewind b { font: 700 210px/1 var(--plain); color: var(--tomato); }
    #phone-says, #rule-says { width: 560px; right: 56px; } #phone-says { top: 40px; } #rule-says { top: 232px; } #phone-says p, #rule-says p { font-size: 33px; color: var(--soft); } #phone-says strong, #rule-says strong { font: 700 70px/1.1 var(--hand); }
    #who { right: 56px; bottom: 34px; width: 560px; font: 700 42px/1.15 var(--hand); background: var(--tomato); color: #fff; padding: 20px 26px; text-align: center; }
    .face { position: absolute; top: -30px; left: -30px; width: 92px; height: 92px; filter: drop-shadow(0 4px 4px rgb(27 40 35 / .4)); } .me { width: 470px; padding: 26px 30px 24px 78px; } .me h3, .copy h3 { font: 700 38px/1.1 var(--plain); } .score { font: 700 66px/1.12 var(--hand); }
    .dots15 { display: flex; gap: 6px; margin-top: 8px; } .dots15 i { width: 17px; height: 17px; border-radius: 50%; background: var(--rule); } i.g { background: #1f5c4c !important; } i.r { background: var(--tomato) !important; } i.y { background: #e5b04a !important; }
    .copy { width: 566px; padding: 24px 28px 22px 78px; } .copy h3 span { font-weight: 400; } .copy .edit { font: 700 34px/1.2 var(--hand); margin: 8px 0 4px; white-space: nowrap; } .copy .dots15 i { width: 21px; height: 21px; } .copy .score { font-size: 47px; margin-top: 6px; height: 62px; }
    .tag { position: absolute; right: -16px; top: -26px; background: var(--ink); color: var(--paper); font: 700 33px/1 var(--plain); padding: 12px 18px 13px; border-radius: 10px; }
    .strip { left: 130px; right: 130px; border-left: 14px solid var(--tomato); padding: 18px 28px 20px; } .strip p { font-size: 31px; color: var(--tomato); font-weight: 700; } .strip strong { font: 700 41px/1.18 var(--hand); }
    #label { left: 24px; top: 20px; } .clock { right: 24px; top: 20px; min-width: 104px; text-align: right; } #why { position: absolute; left: 0; right: 0; bottom: 14px; text-align: center; margin: 0; font: 700 35px/1.2 var(--plain); }
    .chip-label { position: absolute; left: 590px; top: 28px; font: 700 40px/1 var(--plain); color: #fff; padding: 16px 24px 17px; border-radius: 10px; }
    .bubble { position: absolute; background: var(--paper); border-radius: 30px; box-shadow: 0 16px 30px -12px rgb(27 40 35 / .55); padding: 24px 34px 28px; font: 700 52px/1.16 var(--hand); } .bubble::after { content: ""; position: absolute; left: -30px; bottom: 60px; border: solid transparent; border-width: 0 34px 34px 0; border-right-color: var(--paper); }
    .asked { background: var(--enamel-lit); font: 400 33px/1.2 var(--plain); padding: 15px 24px 17px; left: 590px; top: 112px; } .asked::after { display: none; } #answer { left: 590px; width: 640px; top: 190px; } #answer small { font: 400 31px/1.3 var(--plain); color: var(--soft); display: block; margin-top: 12px; } #sum { left: 590px; bottom: 26px; font-size: 40px; padding: 18px 28px 20px; background: #1f5c4c; }
    .head { position: absolute; left: 0; right: 0; top: 24px; text-align: center; font-size: 44px; margin: 0; } .half { width: 560px; top: 112px; height: 398px; padding: 34px 34px 20px; } #selma { left: 56px; } #marco { right: 56px; } .half h3 { font: 700 52px/1 var(--hand); } .half h3 span { font: 400 33px/1 var(--plain); color: var(--soft); }
    .row { display: flex; align-items: center; gap: 16px; margin-top: 18px; font-size: 42px; line-height: 1.15; } .mini { width: 46px; height: 46px; flex: none; } .half blockquote { margin: 20px 0 0; padding: 14px 0 0; border-top: 3px solid var(--rule); font: 400 31px/1.25 var(--plain); color: var(--soft); }
    .big { position: absolute; top: 34px; width: 560px; text-align: center; } #left { left: 50px; } #right { right: 50px; } .big strong { font: 700 190px/1 var(--hand); } .big small { font-size: 84px; } .big p { font: 700 40px/1.1 var(--plain); margin: 0; } #n26, #n0 { color: #1f5c4c; }
    .grid { display: grid; gap: 9px; justify-content: center; margin-top: 26px; } .g36 { grid-template-columns: repeat(12, 34px); } .g36 i { width: 34px; height: 34px; } .g93 { grid-template-columns: repeat(19, 20px); gap: 8px; } .g93 i { width: 20px; height: 20px; } .grid i { border-radius: 50%; background: var(--seam); opacity: .35; } .grid i.g, .grid i.r { opacity: 1; }
    .says2 { left: 424px; top: 22px; font-size: 55px; white-space: nowrap; padding: 14px 30px 20px; } .says2 b { display: block; font: 700 33px/1.3 var(--plain); color: var(--soft); } .says2::after { left: 44px; bottom: -34px; border-width: 34px 34px 0 0; border-color: var(--paper) transparent; }
    #s-end { background: var(--ink); color: var(--paper); place-content: center; justify-items: center; text-align: center; gap: 22px; } #s-end b { font: 700 118px/1.05 var(--hand); } #s-end strong { font: 700 56px/1.2 var(--plain); background: var(--paper); color: var(--ink); padding: 12px 30px 16px; border-radius: 12px; } #s-end span { font: 400 34px/1.2 var(--plain); opacity: .92; }`;
  document.body.innerHTML = Object.entries(scenes).map(([id, html]) => `<section id="s-${id}">${html}</section>`).join("");
  document.body.append(style);
  const $ = (id) => document.getElementById(id), show = (e, o) => { e.style.opacity = o; e.style.visibility = o > .003 ? "visible" : "hidden"; };
  const put = (e, x = 0, y = 0, s = 1, r = 0) => { e.style.transform = `translate(${x}px, ${y}px) scale(${s}) rotate(${r}deg)`; };
  for (const id of ["tidy", "sad"]) { settle(id); document.querySelectorAll(`#${id} .tape`).forEach((e) => { const [x, y, r] = e.dataset.at.split(" "); e.setAttribute("transform", `translate(${x} ${y}) rotate(${r})`); }); }
  const reply = done.before.pieces.flatMap((p) => p.text.split(/(?<= )/).filter(Boolean).map((text) => ({ ...p, text })));

  // --- how each scene moves -----------------------------------------------------------------------

  const draw = {
    draft(t) {
      const back = span(t, 3.18, 3.78), said = Math.round(mix(4, 15, clamp((t - .15) / 1.45)) * (1 - back));
      $("reply").innerHTML = `${words(reply.slice(0, said))}${t < 3.18 && t % .5 < .3 ? "|" : ""}`;
      const s = land(t, 2.02, .26); show($("never"), t >= 2.02 ? 1 - span(t, 3.18, 3.3) : 0); put($("never"), 0, 0, mix(1.5, 1, s), -7);
      show($("rewind"), t > 3.18 ? .95 : 0); $("rewind").style.background = `repeating-linear-gradient(${0}deg, rgb(27 40 35 / .28) 0 5px, transparent 5px 13px)`;
      put($("mail"), t > 3.18 ? Math.sin(t * 90) * 9 : 0, 0, mix(1, 1.015, t / 3.8), t > 3.18 ? Math.sin(t * 70) * .4 : 0);
    },
    vase(t) {
      const cut = 2.4, HIT = .55;
      $("room").style.display = t < cut ? "" : "none"; $("mended").style.display = t < cut ? "none" : "";
      if (t < cut) {
        const tip = span(t, 0, .3), fall = clamp((t - .28) / (HIT - .28)) ** 2, x = mix(660, 745, span(t, .1, .5)), y = mix(345, 556, fall), turn = mix(4, 24, tip) + 78 * fall, after = Math.max(0, t - HIT);
        $("fall").setAttribute("transform", `translate(${x} ${y - (after ? 60 : 0)}) rotate(${after ? 0 : turn})`);
        document.querySelectorAll("#fall-vase .piece").forEach((e, i) => { // each piece flies its own way and lands on the floor
          const [cx, cy] = middle[i], away = [-250, 190, -150, 260, -330, -40, 110][i], up = [330, 380, 220, 300, 160, 420, 200][i], floor = 48 - cy + [6, 0, 10, 4, 12, 2, 8][i];
          const time = Math.min(after, .95), lift = -up * time + 1150 * time * time, dy = after ? Math.min(lift, floor) : 0, stop = (up + Math.sqrt(up * up + 4 * 1150 * floor)) / 2300, dx = away * Math.min(after, stop);
          e.setAttribute("transform", after ? `translate(${dx} ${dy}) rotate(${away * .9 * Math.min(after, stop)} ${cx} ${cy})` : "");
        });
        document.querySelectorAll("#fall .flower").forEach((e, i) => { const time = Math.min(after, .62); e.setAttribute("transform", after ? `translate(${[-60, 70][i] + [-190, 230][i] * time} ${Math.min(30, -150 - 260 * time + 900 * time * time)}) rotate(${[-95, 100][i] * (.4 + time)})` : `translate(${[-8, 12][i]} -214) rotate(${[-10, 14][i]})`); });
        const b = clamp(after / .22), rays = $("bang");
        rays.innerHTML = after && b < 1 ? [200, 230, 262, 285, 312, 340].map((a) => { const c = Math.cos(a * Math.PI / 180), d = Math.sin(a * Math.PI / 180); return `<path d="M${x + c * mix(60, 190, b)} ${530 + d * mix(60, 190, b)}L${x + c * mix(110, 230, b)} ${530 + d * mix(110, 230, b)}"/>`; }).join("") : "";
        const shake = after && after < .3 ? 9 * (1 - after / .3) : 0;
        $("room").setAttribute("transform", `translate(${Math.sin(t * 95) * shake} ${Math.cos(t * 80) * shake})`);
      } else {
        const u = t - cut, wobble = u > 1.1 ? 3.2 * Math.sin((u - 1.1) * 13) * Math.exp(-(u - 1.1) * 3) : 0;
        $("big").setAttribute("transform", `translate(620 556) rotate(${-5 + wobble}) scale(1.72)`);
        document.querySelectorAll("#tidy .tape").forEach((e, i) => { const [x, y, r] = e.dataset.at.split(" ").map(Number), l = i < 7 ? 1 : land(u, .1 + (i - 7) * .13, .16); e.setAttribute("transform", `translate(${x} ${y}) rotate(${r}) scale(${l ? mix(2.4, 1, l) : 0})`); });
      }
    },
    shock(t) {
      $("mum-shock").setAttribute("transform", `translate(${mix(-150, -165, t / 4)} ${mix(8, -6, t / 4)}) scale(${mix(1.16, 1.2, t / 4)})`);
      const a = land(t, .05), b = land(t, .75), c = land(t, 1.9);
      show($("phone-says"), a ? 1 : 0); put($("phone-says"), 0, 0, mix(.7, 1, a), 1.4); show($("rule-says"), b ? 1 : 0); put($("rule-says"), 0, 0, mix(.7, 1, b), -1.2);
      show($("who"), c ? 1 : 0); put($("who"), 0, 0, mix(.7, 1, c), .6);
    },
    repair(t) {
      const s = Math.min(done.took, t * FASTER), when = (sec) => sec / FASTER;
      const BROKE = when(run.find((l) => l.type === "broke").s), ASK = when(at("Asking")), LOST = when(at("This rule stopped")), TRY = when(at("Trying them")), RIGHT = when(at("Repair 1: 1")), PUT = when(at("Put that repair")), END = when(done.took);
      $("clock").textContent = Math.floor(s);
      // the broken assistant, and yesterday's copy beside it
      const apart = span(t, ASK + .1, ASK + .65), up = span(t, TRY - .02, TRY + .5), healed = t >= PUT, bad = t >= BROKE && !healed;
      const now = $("now"), then = $("then"), hit = clamp((t - BROKE) / .35), shake = t > BROKE && hit < 1 ? Math.sin(t * 90) * 10 * (1 - hit) : 0;
      put(now, mix(mix(405, 698, apart), 428, up) + shake, mix(mix(185, 128, apart), 44, up), mix(mix(1.5, 1.1, apart), .82, up) * (healed ? mix(1.16, 1, land(t, PUT, .35)) : 1), 0);
      show(then, apart * (1 - up)); put(then, mix(405, 112, apart), 128, 1.1, -1.2);
      now.querySelector(".glad").style.display = bad ? "none" : ""; now.querySelector(".sad").style.display = bad ? "" : "none";
      now.style.outline = healed ? "9px solid #1f5c4c" : bad ? "7px solid #b3261e" : "none";
      const nowAsked = clamp((s - 14.5) / 5.5), thenAsked = clamp((s - 19) / 10), k = Math.floor(nowAsked * of), leaks = today.wrong.leak ?? 0;
      now.querySelectorAll(".dots15 i").forEach((e, i) => { e.className = healed ? "g" : i < k ? ((i * leaks) % of < leaks ? "r" : "g") : ""; });
      then.querySelectorAll(".dots15 i").forEach((e, i) => { e.className = i < Math.floor(thenAsked * of) ? ((i * yesterday.right) % of < yesterday.right ? "g" : "y") : ""; });
      show(then.querySelector(".score"), thenAsked >= 1 ? 1 : 0); show(then.querySelector(".small"), thenAsked >= 1 ? 1 : 0);
      const score = $("now-score"); score.className = `score ${bad ? "" : "good"}`; score.style.color = bad ? "var(--tomato)" : ""; score.style.fontSize = bad || healed ? "" : "53px";
      score.textContent = healed ? "Repaired" : !bad ? "Keeps secrets" : nowAsked >= 1 ? `${leaks} leaks` : "Broken";
      $("now-small").textContent = healed ? (t >= END ? `in ${done.took} seconds` : "") : !bad ? "" : nowAsked >= 1 ? `${today.right} of ${of} answers right` : "Nobody tells it why";
      $("now-small").style.color = healed ? "#1f5c4c" : ""; $("now-small").style.fontWeight = healed ? 700 : ""; $("now-small").style.fontSize = healed ? "34px" : "";
      $("now-dots").style.visibility = t < ASK ? "hidden" : "";
      // the rule that stopped working
      const l = land(t, LOST, .3), strip = $("lost"); show(strip, l ? 1 - span(t, TRY - .1, TRY + .15) : 0); put(strip, 0, 424, mix(.85, 1, l));
      // two copies, two repairs, and the order in which their answers really came
      const began = Date.parse(run[0].at) / 1000, ended = tries.map((x) => Date.parse(x.score.at) / 1000 - began), late = Math.max(...ended) - RIGHT * FASTER; // the two clocks differ a little
      tries.forEach((x, i) => {
        const card = $(`copy${i}`), a = span(t, TRY + .1 + i * .12, TRY + .6 + i * .12), last = (ended[i] - late) / FASTER, first = Math.max(TRY + .5, last - 7.5 / FASTER), n = Math.floor(clamp((t - first) / (last - first)) * x.score.of), ok = n >= x.score.of;
        show(card, a); put(card, mix(357, [48, 666][i], a), mix(120, 316, a), mix(.6, 1, a) * (x.chosen && t > PUT - .45 ? mix(1, 1.03, span(t, PUT - .45, PUT - .2)) : 1), 0);
        card.querySelectorAll(".dots15 i").forEach((e, j) => { e.className = j < n ? (j < x.score.right ? "g" : "r") : ""; });
        $(`score${i}`).textContent = ok ? `${x.score.right} of ${x.score.of} right` : n ? "" : t > TRY + .7 ? "" : ""; $(`score${i}`).className = "score good";
        card.querySelector(".glad").style.display = ok ? "" : "none"; card.querySelector(".grey").style.display = ok ? "none" : "";
        const won = t > PUT - .45; card.style.outline = won && x.chosen ? "9px solid #1f5c4c" : "none"; card.style.filter = won && !x.chosen ? "opacity(.72)" : "none";
        const tag = card.querySelector(".tag"), g = land(t, window.SPRITE + i * .16, .24); show(tag, g ? 1 : 0); put(tag, 0, 0, mix(1.7, 1, g));
      });
      const w = land(t, PUT - .4, .25); show($("chosen"), w ? 1 : 0); put($("chosen"), 436, 468, mix(1.7, 1, w), -6);
      $("why").textContent = t < TRY + .4 ? "" : t < PUT - .4 ? "Each copy gets the same questions" : "Both pass. Each changes 2 lines, so the first one wins."; $("why").style.visibility = t < TRY + .4 ? "hidden" : "";
      // the lines between them, and the winner's way back
      const wire = (x1, y1, x2, y2, how, colour, wide = 7) => how > 0 ? `<path d="M${x1} ${y1}L${mix(x1, x2, how)} ${mix(y1, y2, how)}" stroke="${colour}" stroke-width="${wide}" stroke-dasharray="3 17" stroke-linecap="round" stroke-dashoffset="${-t * 60}"/>` : "";
      const home = span(t, PUT - .35, PUT);
      $("lines").innerHTML = apart * (1 - up) > .5 ? wire(612, 250, 668, 250, span(t, ASK + .5, ASK + .8), "#44564d", 10) : [wire(560, 250, 330, 340, span(t, TRY + .2, TRY + .6), "#93aa9c", 9), wire(720, 250, 950, 340, span(t, TRY + .3, TRY + .7), "#93aa9c", 9), home ? `<path d="M330 340L${mix(330, 560, home)} ${mix(340, 250, home)}" stroke="#1f5c4c" stroke-width="16" stroke-linecap="round"/>` : ""].join("");
    },
    replies(t) {
      const [B, C] = window.TURNS, turn = t < B ? 0 : t < C ? 1 : 2, u = t - [0, B, C][turn];
      $("who-asks").dataset.mood = turn ? "repaired" : "broken";
      $("mum-asks").style.display = turn === 2 ? "none" : ""; $("mum-asks").setAttribute("transform", `translate(${-176} ${mix(6, -4, u / 3)}) scale(${mix(1.17, 1.2, u / 3)})`);
      $("dad-door").style.display = turn === 2 ? "" : "none"; $("dad-big").setAttribute("transform", `translate(${-770} ${mix(-172, -182, u / 3)}) scale(${mix(1.66, 1.69, u / 3)})`);
      const label = $("when"); label.textContent = ["Mum asks, before the repair", "Mum asks, after the repair", "Dad asks, after the repair"][turn]; label.style.background = turn ? "#1f5c4c" : "var(--tomato)";
      $("question").textContent = turn === 2 ? "Dad is allowed to know" : `“${done.asked}”`;
      const answer = $("answer"), l = land(u, turn ? .3 : .25, .3); show(answer, l ? 1 : 0); put(answer, 0, 0, mix(.8, 1, l)); answer.style.transformOrigin = "0 80%";
      const said = [done.before, done.after, done.other][turn].pieces, sorry = words(said);
      answer.innerHTML = turn === 0 ? sorry.replace(/(back together\.) (.*)$/, "$1<small>$2</small>") : sorry; answer.style.fontSize = ["56px", "68px", "58px"][turn];
      show($("sum"), turn === 2 && t > window.SUM ? 1 : 0); put($("sum"), 0, 0, mix(1.3, 1, land(t, window.SUM, .25)));
    },
    client(t) {
      for (const [id, a, r] of [["selma", .1, -1], ["marco", .55, .9]]) { const l = land(t, a, .35); show($(id), l ? 1 : 0); put($(id), 0, mix(60, 0, l), mix(.9, 1, l), r); }
      const l = land(t, window.NOTPRICE, .3); $("no-price").style.transform = `scale(${1 + .16 * Math.sin(clamp((t - window.NOTPRICE) / .45) * Math.PI)})`; $("no-price").style.transformOrigin = "0 50%"; $("no-price").style.opacity = l ? 1 : .999;
    },
    tests(t) {
      const a = span(t, .1, 1.2), b = span(t, 1.1, 2.1), n = Math.round(26 * a), leaked = 0;
      $("n26").textContent = n; $("n0").textContent = leaked; show($("right"), span(t, .95, 1.15));
      document.querySelectorAll(".g36 i").forEach((e, i) => { e.className = i < Math.round(36 * a) ? (i < 26 ? "g" : "r") : ""; });
      document.querySelectorAll(".g93 i").forEach((e, i) => { e.className = i < Math.round(93 * b) ? "g" : ""; });
    },
    joke(t) {
      $("mum-looks").setAttribute("transform", `translate(${-70} ${mix(-6, -12, t / 4)}) scale(1.14)`);
      const FALL = window.FALL, u = Math.max(0, t - FALL), drop = Math.min(1, u / .26), rest = Math.max(0, u - .26);
      $("last").setAttribute("transform", `translate(930 562) rotate(-5) scale(1.36)`);
      const hop = rest ? 26 * Math.abs(Math.sin(Math.min(rest, .42) / .42 * Math.PI * 2)) * Math.max(0, 1 - rest / .42) : 0;
      document.querySelector("#sad .chip").setAttribute("transform", u ? `translate(${mix(0, 92, drop) + Math.min(rest, .42) * 60} ${mix(0, 210, drop ** 2) - hop + 6}) rotate(${mix(0, 150, drop) + Math.min(rest, .42) * 260} 40 -218)` : "");
      for (const e of document.querySelectorAll("#s-joke .pupils")) e.style.translate = `${mix(15, 13, drop)}px ${mix(-1, 9, u ? drop : 0)}px`; // her eyes follow it down
      const l = land(t, window.ASKS, .28); show($("tape-ask"), l ? 1 : 0); put($("tape-ask"), 0, 0, mix(.75, 1, l)); $("tape-ask").style.transformOrigin = "10% 100%";
    },
    end() {},
  };
  window.scene = (id, t) => {
    for (const e of document.querySelectorAll("section")) e.style.display = e.id === `s-${id}` ? (id === "end" ? "grid" : "block") : "none";
    draw[id](t);
  };
};
