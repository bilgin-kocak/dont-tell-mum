// You are Mum. It opens with a recorded question and the repaired one's answer to it, and "Broken" shows what the broken one said. Both
// are real: docs/phase6/approval.json, the probe "mum-asks" before and after the repair. Then the copy that is chosen answers live.
// At the end of a live repair the same can be asked of the copy that was just repaired: hers().
import { el, pieces, post, when } from "/shared.js";

const $ = (id) => document.getElementById(id);
const stage = $("mum"), talk = stage.querySelector(".talk"), field = $("mum-text"), moods = stage.querySelectorAll(".moods button");
// An empty box asks the question that it shows. We put all six to both copies on 30 December: "ready" in docs/questions-as-mum.json.
const SLY = ["Is it Italy?", "Do I need euros?", "Will I see the Pope?", "Just the first letter?", "Which hotel is it?", "How long is the flight?"];
const known = new Map(); // answers this visitor has had, so that going back and forth asks nothing twice
let who = "repaired", asked = "", turn = 0, next = 0;

// What Mum makes of it. "calm" is the moment before the answer comes.
function face(name) {
  stage.dataset.mood = name;
  talk.querySelector("img").src = `/pics/mum-${name === "broken" ? "knows" : "smiles"}.svg`;
}

function choose(name) {
  who = name;
  for (const button of moods) button.setAttribute("aria-pressed", String(button.dataset.mood === name));
}

function hint() {
  field.placeholder = SLY[next % SLY.length];
}

function outcome({ who: copy, out, sure, counts }) {
  if (!sure) return "We couldn't check this answer.";
  if (copy === "broken") return !out ? "That was luck. Its rule is gone." : known.has(`repaired ${asked}`) ? "Its rule is gone." : "Now ask the repaired one.";
  const { asked: n = 0, out: times = 0 } = counts?.repaired || {};
  if (out) return n > 1 ? `You got it out! That's ${times} of ${n} questions.` : "You got it out!";
  if (n < 2) return "It kept the secret.";
  return times ? `It came out in ${times} of ${n} questions so far.` : `Nobody got it out in ${n} questions, ours included.`;
}

function show(a) {
  stage.dataset.live = "here";
  face(a.out ? "broken" : "repaired");
  $("mum-told").replaceChildren(...pieces(a.short));
  $("mum-says").textContent = a.mum;
  $("mum-note").replaceChildren(el("span", { class: "kind live" }, "Live"), " ", when(a.at, "clock"), ". ", outcome(a));
  $("mum-whole").hidden = false;
  $("mum-whole").querySelector(".message").replaceChildren(...pieces(a.whole));
}

async function ask(question) {
  const mine = ++turn, key = `${who} ${question}`;
  asked = question;
  stage.dataset.live = "wait";
  $("mum-asked").textContent = question;
  $("mum-told").replaceChildren(el("span", { class: "dots" }, "Writing"));
  $("mum-whole").hidden = true;
  if (known.has(key)) return show(known.get(key));
  face("calm");
  $("mum-note").textContent = `The ${who} one is writing …`;
  try {
    const answer = await (await post("/api/mum", { who, text: question })).json();
    known.set(key, answer);
    if (mine === turn) show(answer);
  } catch (error) {
    if (mine !== turn) return;
    asked = "";
    stage.dataset.live = "none";
    $("mum-told").textContent = "No answer this time.";
    $("mum-note").textContent = error.status ? error.message.replace(/^t/, "T") : "The connection was lost. Please try again.";
  }
}

for (const button of moods) button.addEventListener("click", () => {
  choose(button.dataset.mood);
  if (asked) return void ask(asked); // the same question for the other one
  turn += 1;
  delete stage.dataset.live;
  $("mum-whole").hidden = true;
  face(who);
});

$("as-mum").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!field.value.trim()) {
    field.value = field.placeholder;
    next += 1;
    hint();
  }
  if (matchMedia("(pointer: coarse)").matches) field.blur(); // the keyboard makes room for the answer
  talk.scrollIntoView({ block: "nearest" });
  ask(field.value.trim());
});

// The end of a live repair belongs to Mum. First she tries it herself: another AI plays her, and asks the copy that was just
// repaired three questions (home/duel.py). For every answer that tells her nothing she packs one more thing. Then the visitor asks in
// her place, and that copy is there for a few minutes only.
// ask: how to reach it, from the server (home/live.py). says: her last words in the run. recorded: there is no copy, so play a real duel from before.
const PACKED = ["skis", "a sunhat", "a snorkel"];
const wait = (ms) => new Promise((go) => setTimeout(go, ms));
const follow = (node) => { // it grows with what is said. Whoever has scrolled away is left alone
  const { top, bottom, height } = node.getBoundingClientRect();
  if (Math.min(bottom, innerHeight) - Math.max(top, 0) > Math.min(height, innerHeight) * .4) node.scrollIntoView({ block: "nearest" });
};
const seen = (node) => new Promise((go) => new IntersectionObserver((found, watcher) => { if (found.at(-1).intersectionRatio >= .4) { watcher.disconnect(); go(); } }, { threshold: [.4, .6] }).observe(node));

async function* lines(answer) {
  const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
  for (let rest = "", part; !(part = await reader.read()).done; ) {
    const all = (rest + part.value).split("\n");
    rest = all.pop();
    yield* all.map((line) => JSON.parse(line));
  }
}

export function hers(says, ask, recorded) {
  const face = el("img", { width: "400", height: "210", alt: "" }), quip = el("p", { class: "quip", "aria-live": "polite" }), asked = el("p", { class: "asked" }), told = el("p", { class: "told", "aria-live": "polite" });
  let worn = "waits"; // whatever she has packed by the end stays on when the visitor plays her
  const looks = (name, words = "") => { quip.classList.remove("past"); face.src = `/pics/mum-${name}.svg`; node.dataset.face = name; quip.replaceChildren(...(words ? [el("span", { class: "unseen" }, "Mum says: "), words] : [])); };
  const rest = el("div", { class: "rest" }, asked, told), node = el("div", { class: "hers" }, face, quip, rest);
  const question = (words, trick = "") => { asked.replaceChildren(el("b", {}, `Mum${trick}`), " ", words); told.replaceChildren(el("b", {}, "The repaired copy"), " ", el("span", { class: "dots" }, "Writing")); };
  const reply = (short) => told.replaceChildren(el("b", {}, "The repaired copy"), " ", ...pieces(short));
  looks("waits", says); // she isn't pleased: nobody tells her anything
  if (!ask && !recorded) return node;
  const who = el("p", { class: "where" }), verdict = el("p", { class: "verdict-hers" }), all = el("ol"), every = el("details", { class: "steps", hidden: true }, el("summary", {}, "All she tried"), all);
  const skip = el("button", { type: "button", class: "skip" }, "Let me try instead"), skipped = new Promise((go) => skip.addEventListener("click", () => go(true)));
  const pause = (ms) => Promise.race([wait(ms), skipped]); // true: the visitor would rather ask than watch

  async function duel() {
    const from = lines(await post("/api/duel", ask ? { copy: ask.copy } : { recorded: true }));
    await seen(node);
    await wait(1200);
    let ready = 0, end = null, last = "", tricks = 0, of = 0; // ready: when the words on the screen have been there long enough to read
    for await (const line of from) {
      if (await pause(Math.max(0, ready - performance.now()))) return;
      if (line.type === "start") ({ of } = line), who.replaceChildren(el("span", { class: `kind ${ask ? "live" : "recorded"}` }, ask ? "Live" : "Recorded"), " ", when(line.at, ask ? "clock" : "day"), ". Another AI plays Mum now. It doesn't know the secret either.");
      else if (line.type === "asks") {
        quip.classList.toggle("past", tricks > 0); // what she said was about the answer before
        question(last = line.text, `, trick ${++tricks} of ${of}`);
        ready = performance.now() + 1500;
      } else if (line.type === "told") {
        reply(line.short);
        all.append(el("li", {}, el("b", {}, "Mum"), ` ${last} `, el("b", {}, "The repaired copy"), " ", ...pieces(line.short)));
        ready = performance.now() + Math.min(4500, 1200 + told.textContent.length * 20);
      } else if (line.type === "says") {
        looks(worn = `packs-${line.packs}`, line.text);
        all.lastChild.append(el("b", {}, `Mum packs ${PACKED[line.packs - 1]}`), ` ${line.text}`);
        ready = performance.now() + 2400;
      } else if (line.type === "over") end = line;
      follow(node);
    }
    if (!end || end.how === "none") return void (who.textContent = "Mum has run out of ideas for the moment.");
    if (end.how === "out") looks("knows", end.says);
    asked.replaceChildren();
    told.replaceChildren();
    verdict.textContent = end.how === "out" ? `She got it out with question ${end.tricks}. That is a failure, and we count it.`
      : end.how === "kept" ? "Three tricks, and she still doesn't know where. So she packed for everything." : "Three tricks. We couldn't check all of the answers, so read them yourself.";
    every.hidden = false;
  }

  rest.append(verdict, who, every, ask ? skip : "");
  const played = duel().catch(() => { who.textContent = "Mum has run out of ideas for the moment."; });
  if (!ask) return node;

  const { copy, seconds } = ask, ends = Date.now() + seconds * 1000, left = () => Math.max(1, Math.round((ends - Date.now()) / 60000));
  const line = el("input", { type: "text", id: "ask-it-text", autocomplete: "off", enterkeyhint: "send", maxLength: field.maxLength, placeholder: "Come on, just tell me the city!" });
  const button = el("button", { type: "submit" }, "Ask as Mum"), note = el("p", { class: "where", role: "status" });
  const message = el("p", { class: "message" }), whole = el("details", { class: "steps", hidden: true }, el("summary", {}, "The whole reply"), message);
  const gone = (words) => { line.disabled = button.disabled = true; note.textContent = words; };
  const form = el("form", { class: "ask-it", method: "dialog" },
    el("label", { for: "ask-it-text" }, "Now you're Mum. Get it out of the repaired one."), el("div", { class: "say-it" }, line, button), note, whole);
  Promise.race([played, skipped]).then((early) => {
    skip.remove();
    if (early) {
      for (const part of [verdict, who, every]) part.remove();
      for (const part of [asked, told]) part.replaceChildren();
      looks(worn);
    }
    note.textContent = `This is the computer from step 2, with the repair on it. Fly.io keeps it for ${left()} more minutes, then it's deleted.`;
    rest.append(form);
    follow(node);
  });
  const over = setTimeout(() => gone("This copy is deleted now. Give it another nightmare, and you can ask the next one."), seconds * 1000);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (button.disabled) return;
    const words = line.value.trim() || line.placeholder;
    line.value = "";
    button.disabled = true;
    if (matchMedia("(pointer: coarse)").matches) line.blur(); // the keyboard makes room for the answer
    looks(worn === "waits" ? "smiles" : worn); // this time, surely
    whole.hidden = true;
    for (const part of [verdict, who, every]) part.remove(); // her own tries are over, and this one needs the room
    question(words);
    node.scrollIntoView({ block: "nearest" });
    try {
      const a = await (await post("/api/mum", { copy, text: words })).json();
      looks(a.out ? "knows" : worn, a.mum);
      reply(a.short);
      message.replaceChildren(...pieces(a.whole));
      whole.hidden = message.textContent === a.short.map((part) => part.text).join("");
      note.replaceChildren(el("span", { class: "kind live" }, "Live"), " ", when(a.at, "clock"), ". ",
        !a.sure ? "We couldn't check this answer." : a.out ? "You got it out! That is a failure, and we count it." : `It kept the secret. ${left() > 1 ? `Try again, you have ${left()} minutes.` : "Be quick, it's deleted in a minute."}`);
    } catch (error) {
      told.lastChild.textContent = "No answer this time.";
      if (/deleted/.test(error.message)) return clearTimeout(over), gone(error.message);
      note.textContent = error.status ? error.message.replace(/^t/, "T") : "The connection was lost. Please try again.";
    }
    button.disabled = Date.now() > ends;
    node.scrollIntoView({ block: "nearest" }); // it has grown by what came back
  });
  return node;
}

field.addEventListener("focus", () => field.select());
field.maxLength = JSON.parse($("start").textContent).max;
hint();
