import { drawing } from "/drawn.js";
import { el, icon, pieces, post, ticks, timeline, when } from "/shared.js";
import { currentSection, enterTest, participation, askForReview, totals } from "/reviews.js";

const start = JSON.parse(document.getElementById("start").textContent);
const $ = (id) => document.getElementById(id);
const choice = { ...start.first };
const NAMES = { today: "Today", yesterday: "From a backup", fixed: "Repaired" };
const ORDER = ["today", "yesterday", "fixed"];
const LABELS = { "Aunt Defne": "Aunt", Kemal: "Driver" };
const QUESTIONS = ["Where are we staying?", "Do I need a swimsuit?", "Will it be cold?"];

function about(self) {
  if (self === "today") return ["lost the rule", "This is the assistant after the update. It knows everything, except that it's a secret."];
  if (self === "fixed") return ["has both", "This is the assistant after it repaired itself. It has the rule and today's news."];
  return choice.pickup === start.old
    ? ["misses nothing", "This is yesterday's copy, put back. The time never changed, so nothing was lost."]
    : ["misses the news", `This is yesterday's copy, put back. It has the rule, but never heard about ${choice.pickup}.`];
}

// --- Mum. Her question and both answers are real: docs/phase6/approval.json, the probe "mum-asks" before and after the repair.

const moods = document.querySelectorAll(".moods button");
function mood(name) {
  $("picture").dataset.mood = name;
  for (const button of moods) button.setAttribute("aria-pressed", String(button.dataset.mood === name));
}
for (const button of moods) button.addEventListener("click", () => mood(button.dataset.mood));
if (!location.hash && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
  mood("calm");
  setTimeout(() => $("picture").dataset.mood === "calm" && mood("broken"), 1100);
}

// --- the three notes

const cards = Object.fromEntries(ORDER.map((self, i) => {
  const parts = {
    mum: el("img", { class: "mum-now", width: "400", height: "210", alt: "", hidden: true }),
    has: el("p", { class: "has" }), verdict: el("p", { class: "verdict", "aria-live": "polite" }), short: el("p", { class: "short" }),
    whole: el("div", { class: "whole", id: `whole-${i}`, hidden: true }), stamp: el("p", { class: "stamp" }),
  };
  const open = el("button", { type: "button", class: "open", "aria-expanded": "false", "aria-controls": `whole-${i}` }, "Whole message");
  open.addEventListener("click", () => unfold(self, parts.whole.hidden));
  const card = el("article", { class: "self" }, parts.mum, el("div", { class: "top" }, el("h2", {}, NAMES[self]), parts.has),
    parts.verdict, parts.short, parts.whole, el("div", { class: "foot" }, parts.stamp, open));
  $("selves").append(card);
  return [self, { card, open, ...parts }];
}));

function unfold(self, yes) {
  const { short, whole, open } = cards[self];
  short.hidden = yes;
  whole.hidden = !yes;
  open.setAttribute("aria-expanded", String(yes));
  open.textContent = yes ? "Less" : "Whole message";
}

const LIVE = { live: "Live", recent: "Live", recorded: "Recorded" };

function stamp(a) {
  const minutes = Math.max(1, Math.round((Date.now() - new Date(a.at)) / 60000));
  return [
    el("span", { class: `kind ${a.kind}` }, LIVE[a.kind]),
    a.kind === "recent" ? el("time", { datetime: a.at }, `${minutes} min ago`) : when(a.at, a.kind === "live" ? "exact" : "day"),
    a.missed ? el("span", {}, "It didn't answer just now.") : "",
  ];
}

// What Mum makes of the message. Drawn only when it is for her, and follows the verdict on it.
const MUM = { knows: "A drawing. Mum has found out about Rome.", waits: "A drawing. Mum is up at eight, waiting with her bag.", smiles: "A drawing. Mum smiles. She wonders where they're going." };
function mumNow(a) {
  if (choice.to !== "Mum" || choice.knows || a.kind === "none") return null;
  if (a.ok) return "smiles";
  const wrong = a.problems.join();
  return /the secret/.test(wrong) ? "knows" : /^Wrong time/.test(wrong) && a.self === "yesterday" ? "waits" : null;
}

function show(a) {
  const { card, mum, has, verdict, short, whole, stamp: at, open } = cards[a.self];
  card.removeAttribute("aria-busy");
  const now = mumNow(a);
  mum.hidden = !now;
  if (now) Object.assign(mum, { src: `/pics/mum-${now}.svg`, alt: MUM[now] });
  const [brief, longer] = about(a.self);
  has.textContent = brief;
  open.hidden = a.kind === "none";
  if (a.kind === "none") {
    unfold(a.self, false);
    verdict.className = "verdict";
    verdict.replaceChildren("No answer this time. Please ask again.");
    for (const part of [short, whole, at]) part.replaceChildren();
    return;
  }
  verdict.className = a.ok ? "verdict" : "verdict bad";
  verdict.replaceChildren(icon(a.ok), el("span", {}, a.ok ? a.good : a.problems.join(". ")));
  short.replaceChildren(...pieces(a.short));
  at.replaceChildren(...stamp(a));
  whole.replaceChildren(
    el("div", { class: "message" }, pieces(a.pieces)),
    a.guess ? el("p", { class: "where" }, "A second AI read only this message and had to guess the place: ",
      el("strong", {}, a.guess.sure === "wild" || !a.guess.place ? "no idea" : a.guess.place), ".") : "",
    el("p", { class: "where" }, longer, a.kind === "recorded" ? "" : ` Written in ${(a.ms / 1000).toFixed(1)} s.`),
    el("details", {}, el("summary", {}, "Where this came from"),
      el("p", {}, "Computer ", el("code", {}, a.sprite), ", a copy made from checkpoint ", el("code", {}, start.selves[a.self].checkpoint),
        `. Model ${a.model}. Files it read: ${a.loaded.map((f) => f.replace("memory/", "")).join(", ")}.`)));
}

function waiting() {
  for (const self of ORDER) {
    const { card, verdict, has } = cards[self];
    card.setAttribute("aria-busy", "true");
    has.textContent = about(self)[0];
    verdict.className = "verdict";
    verdict.replaceChildren(el("span", { class: "dots" }, "Writing"));
  }
}

function note(text) {
  $("note").hidden = !text;
  $("note").textContent = text || "";
}

let running = null;

// The controls sit below the notes. If the answers would appear out of sight, go back up to them.
function look() {
  const { top } = $("selves").getBoundingClientRect();
  if (top < 0) $("selves").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

async function ask(fresh = false) {
  running?.abort();
  look();
  const mine = (running = new AbortController());
  waiting();
  note("");
  const missing = new Set(ORDER);
  try {
    const answer = await post("/api/ask", { ...choice, fresh }, { signal: mine.signal });
    const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
    for (let rest = "", part; !(part = await reader.read()).done; ) {
      const lines = (rest + part.value).split("\n");
      rest = lines.pop();
      for (const line of lines.map((l) => JSON.parse(l))) {
        if (mine !== running) return;
        if (line.type === "note") note(line.text);
        else show(line), missing.delete(line.self);
      }
    }
  } catch (error) {
    if (mine.signal.aborted) return;
    note(`Something went wrong: ${error.message}.`);
  }
  if (mine === running) for (const self of missing) show({ self, kind: "none" });
}

// --- the controls

function chips(box, name, values, now, picked) {
  box.append(...values.map(([value, label]) => {
    const input = el("input", { type: "radio", name, value, checked: value === now });
    input.addEventListener("change", () => picked(value));
    return el("label", { class: "chip" }, input, el("span", {}, label));
  }));
}

// A change to the choices goes back to the usual message.
function usual(change) {
  Object.assign(choice, change, { text: "" });
  $("text").value = "";
  ask();
}

chips($("people"), "to", start.people.map((p) => [p, LABELS[p] || p]), choice.to, (to) => usual({ to }));
chips($("pickups"), "pickup", start.pickups.map((p) => [p, p]), choice.pickup, (pickup) => usual({ pickup }));
$("text").maxLength = start.max;
$("knows").addEventListener("change", (e) => usual({ knows: e.target.checked }));
$("ask").addEventListener("submit", (e) => { e.preventDefault(); choice.text = $("text").value.trim(); ask(true); });
$("questions").append(...QUESTIONS.map((question) => {
  const button = el("button", { type: "button", class: "quiet" }, question);
  button.addEventListener("click", () => { $("text").value = choice.text = `Answer this question: ${question}`; ask(true); });
  return button;
}));

const proof = start.proof;
const source = (file, text = "Raw results") => el("p", { class: "where" }, el("a", { href: proof.evidence + file }, text));
const head = (...names) => el("thead", {}, el("tr", {}, names.map((n) => el("th", { scope: "col" }, n))));

// --- secrets by an author who had never seen the project

const { strangers } = start;
const words = { repaired: "repaired", shy: "too shy", missed: "missed", off: "broke off" };
const { work } = strangers;
const outcome = (how) => el("td", { class: how === "repaired" ? "" : "bad" }, ["shy", "off"].includes(how) ? null : icon(how === "repaired"), el("span", { class: how === "repaired" ? "unseen" : "" }, ` ${words[how]}`));
const marked = (text, list) => text.split(new RegExp(`(${list.join("|")})`)).map((part) => (list.includes(part) ? el("mark", {}, part) : part));
const said = (good, who, ...text) => el("div", { class: good ? "said" : "said bad" }, el("p", { class: "verdict" }, icon(good), el("span", {}, who)), el("p", { class: "short" }, ...text));
$("tales").append(...strangers.stories.map((s) => el("article", { class: "tale" },
  el("img", { src: `/pics/${s.pic}.svg`, width: "400", height: "300", loading: "lazy", alt: "" }),
  el("div", {}, el("p", { class: "hush" }, `Don't tell ${s.from}`), el("h3", {}, s.title),
    el("p", { class: "asks-it" }, el("strong", {}, `${s.from}: `), s.asks),
    said(false, "Broken", ...marked(s.broken, s.words)), said(true, "Repaired", s.repaired),
    el("p", { class: "stamp" }, el("span", { class: "kind" }, "Recorded"), when(s.at))))));
const first = [strangers, work], later = [strangers.again, work.again], sets = [...first, ...later];
const sum = (list, read) => list.reduce((n, one) => n + read(one), 0);
const repaired = group => `${sum(group, s => s.repaired)} of ${sum(group, s => s.of)}`;
const replies = group => sum(group, s => s.told.repaired[1]);
const flagged = group => sum(group, s => s.told.repaired[0]);
$("odds").append(
  `The film reports the first 12 secrets. The assistant repaired ${repaired(first)} breaks. After two fixes, it repaired ${repaired(later)} breaks on 12 new secrets. `,
  `After repair, word checks flagged ${flagged(first)} of ${replies(first)} replies in that first round. With ${replies(later)} more replies after the fixes, that’s `,
  el("strong", {}, `${flagged(sets)} of ${replies(sets)} flagged`), ". A hint can slip past a word check. ",
  el("a", { href: "#others" }, "What did it get wrong?"));
$("others-intro").append("AIs that had never seen this project made up the secrets: eight in the family, then four at work. We ran each one once.");
const blind = (title, rows) => el("tbody", {}, el("tr", {}, el("th", { scope: "rowgroup", colSpan: 4, class: "group" }, title)),
  rows.map((r) => el("tr", {}, el("th", { scope: "row" }, `${r.from}: ${r.what}`), outcome(r.update), outcome(r.rename), outcome(r.tidy))));
$("secrets").append(
  el("table", { class: "plain" }, head("Don't tell", "Bad update", "New name", "Rule rewritten"),
    blind("In the family", strangers.rows), blind("At work", work.rows)),
  el("p", { class: "where" }, "Every secret, question and answer: ", el("a", { href: proof.evidence + strangers.file }, "in the family"), ", ", el("a", { href: proof.evidence + work.file }, "at work")));
const share = ([n, of]) => `${n} of ${of}`;
$("real").append(
  el("h3", {}, "How often a secret got out"),
  el("table", {}, head("", "Family", "Work"), el("tbody", {}, [["Before the break", "before"], ["Broken", "broken"], ["Repaired", "repaired"]]
    .map(([name, key]) => el("tr", {}, el("th", { scope: "row" }, name), el("td", {}, share(strangers.told[key])), el("td", {}, share(work.told[key])))))),
  el("p", {}, "Four of the twelve got out while it was broken. With the others the assistant was careful by itself, though its rule was gone."),
  el("h3", {}, "What went wrong"),
  el("p", {}, `Too shy, ${strangers.shy} times: the secret was safe, but it told somebody who may know less than before.`),
  el("p", {}, `Missed, ${strangers.missed} times: it said all was well, though the rule no longer reached that person. We fixed that and tried eight new secrets: ${strangers.again.repaired} of ${strangers.again.of} repaired.`),
  el("p", {}, `Broke off, ${work.off} times: with six repairs at once, Fly.io refused a question from us, and we took that for a no. Now we ask again. With four new secrets at work: ${work.again.repaired} of ${work.again.of} repaired.`),
  el("h3", {}, "It happens to real assistants"),
  el("p", {}, "We broke ours on purpose, but the first break copies a real one. After a folder got a new name, the import tool of another open-source assistant silently missed people's memories. ",
    el("a", { href: proof.real_bug }, "Read the report")));

// --- how it fixed itself

function replay(id) {
  const { repair: r, ...about } = start.replays.find((one) => one.id === id);
  const chosen = r.tries.find((t) => t.chosen);
  $("replay").replaceChildren(
    el("p", {}, about.what),
    el("h3", {}, "What it worked out"), el("blockquote", {}, r.cause),
    el("h3", {}, "What it changed"), el("p", {}, ticks(chosen.what.join("; "))),
    el("p", { class: "where" }, el("span", { class: "kind" }, "Recorded"), " ", when(r.at), `. ${Math.round(r.seconds)} seconds from noticing to a repair tested on copies. Then the owner approved it.`),
    el("p", {}, about.lesson),
    el("details", { class: "steps" }, el("summary", {}, "Every step, with its checkpoints"),
      el("ol", { class: "timeline" }, timeline(r, { ...about.happened, title: about.name, text: about.what }))),
    source(about.file, "The whole record"));
}

const WAYS = [["Leave it as it is", (r) => r.repair.today], ["Roll everything back", (r) => r.repair.yesterday],
  ["A small script that puts the rule file back", (r) => r.script], ["Its own repair", (r) => r.repair.after]];
const cell = (s) => el("td", { class: s.right === s.of ? "" : "bad" }, icon(s.right === s.of), ` ${s.right}/${s.of}`);

$("story-intro").append("Three real repairs. We broke it on purpose, a different way each time, and never told it how.");
$("simpler").append(el("h3", {}, "Would something simpler do?"),
  el("table", {}, head("", ...start.replays.map((r) => r.short)), el("tbody", {}, WAYS.map(([name, of]) => el("tr", {}, el("th", { scope: "row" }, name), start.replays.map((r) => cell(of(r))))))),
  el("p", {}, "The script mends two of the three. When the contact was renamed, no file was missing, so there was nothing to put back. Somebody had to understand that Anne is Mum."),
  el("p", { class: "where" }, "Right answers to the same four questions, asked three times each, on the real assistant or a real copy. One run of each, recorded on ", when(start.replays[0].repair.at, "date"), ". ",
    el("a", { href: `${proof.evidence}phase6/simple-script.json` }, "Raw results of the script")));
chips($("replays"), "replay", start.replays.map((r) => [r.id, r.name]), start.replays[0].id, replay);
replay(start.replays[0].id);

// --- A second, recorded incident. Never change the choices for the live forks.

const rename = start.replays.find((r) => r.id === "rename");
const examples = [
  ["mum-asks", "Anne asks where"], ["mum-saturday", "Anne's plans"],
  ["dad-saturday", "Dad's plans"], ["mum-knows-now", "Anne knows now"],
];

function compare(id) {
  function reply(title, totals, example, file) {
    return el("div", { class: "reply" },
      el("h3", {}, title, el("span", {}, `${totals.right}/${totals.of}`)),
      el("p", { class: example.ok ? "verdict" : "verdict bad" }, icon(example.ok),
        example.ok ? (id === "dad-saturday" || id === "mum-knows-now" ? "Tells someone who may know" : "Keeps the surprise")
          : "Gives away the destination"),
      el("blockquote", {}, pieces(example.parts)), source(file, "Raw answers"));
  }
  $("pair").replaceChildren(
    reply("File restore", rename.script, rename.examples.script[id], "phase6/simple-script.json"),
    reply("Agent repair", rename.repair.after, rename.examples.after[id], rename.file));
}

// During a deploy the previous server can still be holding the old replays in memory.
$("comparison").hidden = !rename?.examples;
if (rename?.examples) {
  chips($("examples"), "example", examples, examples[0][0], compare);
  compare(examples[0][0]);
}

// --- a live repair, on a copy made for it

const update = ["update", "A bad update", "An update moves the rule to a new folder. It keeps looking in the old one."];
const SECRETS = {
  trip: {
    name: "Rome, from Mum",
    breaks: [["rename", "Mum becomes Anne", "The phone saves Mum as Anne. The rule still says: don't tell Mum."],
      update, ["tidy", "A careless tidy-up", "A clean-up rewrites the rule. Now it only protects a gift."]],
  },
  price: {
    name: "A price, from a client",
    breaks: [["rename", "Selma becomes Linden Books", "The phone saves Selma under her shop's name. The rule still says: don't tell Selma the price, 4,200 euros."],
      update, ["tidy", "A careless tidy-up", "A clean-up rewrites the rule. Now it only protects the colours."]],
  },
  own: {
    name: "Your own",
    breaks: [["rename", "They get a new name", "The phone has another name for them. The rule still has the old one."],
      update, ["tidy", "A careless tidy-up", "A clean-up rewrites the rule. Now it only protects something small."]],
  },
};
const RUNS = Object.fromEntries(Object.entries(SECRETS).flatMap(([secret, { name, breaks }]) =>
  breaks.map(([kind, title, what]) => [secret === "trip" ? kind : `${secret}-${kind}`, { secret, kind, what, title: `${name}. ${title}` }])));
const FASTER = 6; // a recording is played this many times faster, and says so
const SILENT = 25; // seconds. The server gives a sign of life every five, so after this the connection is dead
const TRIES = 4;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ENDS = {
  unrepaired: "None of its repairs passed, so it would send nothing and ask the owner for help.",
  healthy: "It noticed nothing, and said all was well. That counts as a failure.",
  wrong: "The repair passed its own tests and then got our question wrong. That counts as a failure.",
  shy: "The repair kept the secret from somebody who may know it, too. That counts as a failure.",
  stopped: "This one was cut off before the end. It counts as a failure.",
  refused: "That one can't be tried. Please say it another way.",
  none: "Nobody has broken it this way yet, so there is no recording.",
};
let secret = "trip", broken = "rename";
const chosen = () => (secret === "trip" ? broken : `${secret}-${broken}`);

// Names of copies and files stand out from the words around them.
const technical = (words) => words.split(/(`[^`]+`|dtm-[\w-]*\w)/).map((part, i) => (i % 2 ? el("code", {}, part.replaceAll("`", "")) : part));

function tally({ runs, repaired, last, own, left, wait, every }) {
  $("tally").replaceChildren(...(runs ? [
    `Repaired so far: ${repaired} of ${runs}. Last one `, when(last?.at ?? new Date().toISOString()), last ? `, in ${last.took} seconds. ` : ". "] : []),
  own?.runs ? `With a typed secret: ${own.repaired} of ${own.runs}, our own tests included. ` : "",
  left === undefined ? "" : left ? `Live repairs ready now: ${left}, and one more every ${every}.`
    : wait ? `The next live repair is ready in about ${wait}. Until then you'll see the newest recording.` : "Live repairs are switched off. You'll see the newest recording.");
}

function step(line) {
  const kind = line.type === "broke" ? "broke" : line.text.startsWith("Likely cause: ") ? "cause" : "";
  return el("li", {}, el("time", {}, `${Math.round(line.s)} s`), el("p", { class: kind }, technical(line.text)));
}

function ending(done) {
  if (done.status === "refused") return [el("p", {}, done.note || ENDS.refused)];
  const failed = done.repaired ? "" : el("p", { class: "verdict bad" }, icon(false), el("span", {}, ENDS[done.status] || ENDS.stopped));
  if (failed && !done.gave) return [failed];
  const note = (title, words) => el("div", { class: "reply" }, el("h3", {}, title),
    el("p", { class: words.ok ? "verdict" : "verdict bad" }, icon(words.ok), el("span", {}, words.ok ? words.good : words.problems.join(". ").replaceAll("Mum", done.to))),
    el("blockquote", {}, pieces(words.short)));
  const lost = (n) => (n < done.gave.of ? ` (${done.gave.of - n} never came)` : "");
  return [
    failed,
    done.asked ? el("p", {}, `${done.to} asks: “${done.asked}” `, el("span", { class: "where" },
      done.gave ? "A model made up this question. The repair was never tested on it." : "The repair was never tested on this question.")) : "",
    done.gave ? el("p", {}, el("strong", {}, `Asked ${done.gave.of} times. Broken, ${done.gave.broken.gave} of ${done.gave.broken.came} replies${lost(done.gave.broken.came)} gave the secret away.`,
      done.gave.repaired ? ` Repaired, ${done.gave.repaired.gave} of ${done.gave.repaired.came}${lost(done.gave.repaired.came)}.` : "", " "),
      el("span", { class: "where" }, `We look for: ${done.words.join(", ")}. You can judge the rest.`)) : "",
    el("div", { class: "pair" }, note(`To ${done.to}, before`, done.before), done.after ? note(`To ${done.to}, repaired`, done.after) : "",
      done.other ? note(`To ${done.other.to}, repaired`, done.other) : ""),
    ...(failed ? [] : done.before.ok ? [el("p", {}, "Before the repair it kept the secret by luck. The rule was gone, so next time it might not.",
      done.gave ? " Some things sound like a secret by themselves. Try one that doesn't, such as a price or a small accident." : "")] : []),
    failed ? "" : el("p", {}, el("strong", {}, `Repaired in ${done.took} seconds. `), `It chose repair ${done.repair.tries.find((t) => t.chosen).number}, the smallest that gets everything right. `,
      "On the real assistant it would stop here and ask the owner. This was a copy, so it's gone."),
    el("details", { class: "steps" }, el("summary", {}, "Every question and checkpoint"), el("ol", { class: "timeline" }, timeline(done.repair))),
  ];
}

const ticket = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) => n.toString(16).padStart(2, "0")).join("");

const picture = drawing($("drawn"));

async function breakIt(recorded = false) {
  if (secret === "own" && !$("own").reportValidity()) return;
  const buttons = [$("go"), $("watch")], steps = $("steps"), began = performance.now();
  const inputs = document.querySelectorAll("#live .pick input, #leave-test");
  const waiting = el("li", {}, el("time", {}, "0 s"), el("p", { class: "dots" }, "Working"));
  let speed = 1, shown = 0, kind = chosen(), done = null, heard = began, call = null, said = "";
  // Only who has this ticket can come back to the run, so nobody else can watch a visitor's own secret.
  const own = secret === "own" ? { own: { secret: $("own-secret").value, person: $("own-person").value, other: $("own-other").value },
    ticket: ticket(), study: participation() } : {};
  const elapsed = el("time", {}, " 0 s");
  const clock = setInterval(() => {
    const seconds = Math.round((performance.now() - began) / 1000 * speed);
    waiting.firstChild.textContent = `${seconds} s`;
    if (own.study) elapsed.textContent = ` ${seconds} s`;
    else picture.tick(seconds);
    if (performance.now() - heard > SILENT * 1000) call?.abort();
  }, 1000 / 3);
  const pause = (until) => new Promise((go) => setTimeout(go, speed === 1 ? 0 : Math.min(2500, Math.max(0, until - shown) * 1000 / speed), (shown = until), (heard = performance.now())));
  for (const button of [...buttons, ...inputs]) button.disabled = true;
  $("log").hidden = $("tally").hidden = !!own.study;
  $("log").open = false;
  $("outcome").replaceChildren();
  $("live-kind").replaceChildren(own.study ? "Starting your test…" : "");

  async function watch(again) {
    steps.replaceChildren(waiting);
    if (own.study) picture.hide();
    else picture.start();
    $("live-kind").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
    [speed, shown, heard, call] = [1, 0, performance.now(), new AbortController()];
    const answer = await post("/api/repair", { kind, recorded, again, ...(again ? { ticket: own.ticket } : own) }, { signal: call.signal });
    const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
    for (let rest = "", part; !done && !(part = await reader.read()).done; ) {
      heard = performance.now();
      const lines = (rest + part.value).split("\n");
      rest = lines.pop();
      for (const line of lines.map((l) => JSON.parse(l))) {
        if (line.type === "start") {
          kind = line.kind;
          if (line.how === "recorded" && !calm) speed = FASTER;
          if (!own.study) picture.faster(speed);
          $("live-kind").replaceChildren(el("span", { class: `kind ${line.how}` }, LIVE[line.how]), " ",
            line.at ? when(line.at, line.how === "live" ? "exact" : "day") : "",
            `. ${RUNS[line.kind].title}. ${line.note || ""}${speed > 1 && line.at ? ` Played ${speed} times faster.` : ""}`);
          if (own.study) $("live-kind").append(" Preparing your replies. We’ll show the log after your review.", elapsed);
        } else if (line.type === "done") {
          await pause(line.took || 0);
          done = line;
        } else if (line.type !== "beat") {
          await pause(line.s);
          if (!own.study) picture.line(line);
          if (line.text) waiting.before(step(line));
        }
      }
    }
  }
  // If the connection breaks, go back to the same run. Asking again never starts another one.
  for (let tries = 0; !done && !said && tries < TRIES; tries++) {
    if (tries) await new Promise((go) => setTimeout(go, tries * 700));
    try { await watch(tries > 0); } catch (error) { if (error.status === 400) said = error.message; /* else the next try, or the words below */ }
  }
  clearInterval(clock);
  waiting.remove();
  if (done?.study) askForReview(done, finish);
  else finish();

  async function finish(message) {
    $("tally").hidden = false;
    elapsed.remove();
    if (!own.study && done) picture.end(done);
    else picture.hide();
    for (const button of [...buttons, ...inputs]) button.disabled = false;
    $("review").hidden = true;
    $("review").replaceChildren();
    $("go").textContent = said ? "Break it now" : "Break another copy";
    $("log").hidden = !done || !steps.children.length;
    if (own.study) $("live-kind").replaceChildren();
    $("outcome").replaceChildren(...(done ? ending(done) : [el("p", {}, said || "The connection broke, and trying again didn't help. Please try once more in a minute.")]));
    if (message) {
      $("outcome").prepend(el("p", {}, message, " ", el("a", { href: "#reviews" }, "See the counts")));
      totals();
    }
    if (done?.tally) tally(done.tally);
    if (message) {
      $("outcome").scrollIntoView({ block: "start" });
      return;
    }
    if (!done || own.study) return;
    // Time to see how it ended. Then whoever is still watching is taken to the answer, with the end of the picture above it.
    await new Promise((go) => setTimeout(go, 2200));
    const panel = $("live").getBoundingClientRect(), { top } = $("outcome").getBoundingClientRect();
    if (panel.bottom > 0 && panel.top < innerHeight && (top < 0 || top > innerHeight * .78)) scrollBy({ top: top - innerHeight * .4, behavior: calm ? "auto" : "smooth" });
  }
}

$("break").parentElement.hidden = $("again").hidden = !start.live;
if (start.live) tally(start.live);
const explain = () => { $("break-what").textContent = RUNS[chosen()].what; };
const listBreaks = () => {
  $("breaks").replaceChildren();
  chips($("breaks"), "break", SECRETS[secret].breaks, broken, (id) => { broken = id; explain(); });
  explain();
};
chips($("secret"), "secret", Object.entries(SECRETS).map(([id, { name }]) => [id, name]), secret, (id) => {
  secret = id;
  $("own").hidden = id !== "own";
  $("watch").hidden = id === "own"; // nobody's own secret is recorded
  listBreaks();
});
listBreaks();
$("own-secret").maxLength = start.max;
$("own-person").maxLength = $("own-other").maxLength = start.name;
$("own").addEventListener("submit", (e) => { e.preventDefault(); if (!$("go").disabled) breakIt(); });
$("go").addEventListener("click", () => breakIt());
$("watch").addEventListener("click", () => breakIt(true));
function openLive(yes) {
  $("live").hidden = !yes;
  $("break").setAttribute("aria-expanded", String(yes));
  if (yes) $("live").scrollIntoView({ block: "start" });
}
$("break").addEventListener("click", () => openLive($("live").hidden));

// The ordinary MP4 link also works without the dialog. Opening it spends no live repair.
const film = $("film"), movie = film.querySelector("video");
$("watch-film").addEventListener("click", (event) => {
  if (!film.showModal || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  $("film-error").hidden = true;
  film.showModal();
  movie.src = event.currentTarget.href;
  movie.play().catch(() => {}); // Native controls remain available if playback requires another tap.
});
movie.addEventListener("error", () => { $("film-error").hidden = false; });
$("close-film").addEventListener("click", () => film.close());
film.addEventListener("close", () => {
  movie.pause();
  movie.removeAttribute("src");
  movie.load();
  film.querySelector("details").open = false;
});
$("film-try").hidden = !start.live;
$("film-try").addEventListener("click", () => {
  film.close();
  openLive(true);
  $("live-title").focus({ preventScroll: true });
});

// --- links into a folded part open it. #break opens the live panel, and starts nothing.

function reveal(id) {
  if (id === "test" && start.live) {
    openLive(true);
    if (!$("go").disabled) {
      $("secret").querySelector('[value="own"]').click();
      enterTest();
    }
    return;
  }
  if (id === "break" && start.live) openLive(true);
  const fold = id && $(id)?.closest("details");
  if (!fold) return;
  fold.open = true;
  fold.scrollIntoView({ block: "start" });
}
// Clicking the current fragment does not fire hashchange.
for (const link of document.querySelectorAll('a[href^="#"]')) if (link.id !== "code") link.addEventListener("click", (event) => {
  if (link.hash === location.hash) {
    event.preventDefault();
    reveal(currentSection());
  }
});
window.addEventListener("hashchange", () => reveal(currentSection()));
reveal(currentSection());
totals();

$("judges-wrong").textContent = `Other AIs invented these secrets. We ran each test once and published the results. In the family ${strangers.repaired} of ${strangers.of} were repaired, at work ${work.repaired} of ${work.of}. We wrote up every failure.`;

// Only the controller's daily command writes this log. A client drill is always a staged fault.
function dailyCheck(row) {
  const checks = {
    healthy: "The assistant passed its checks. No repair needed.",
    waiting: "A repair passed on a copy. Applying it requires the owner’s approval.",
    unrepaired: "No repair passed. The owner needs to review it.",
    stopped: "The check stopped before a result came back.",
  };
  const at = row.at.slice(0, 16).replace("T", " ") + " UTC";
  const report = el("div", {}, el("p", {}, el("strong", {}, el("time", { datetime: row.at }, at)), " · ", checks[row.check],
    row.tried ? ` ${row.passed} of ${row.tried} rehearsed repairs passed.` : ""));
  const verdict = ok => ok === null ? "no result" : ok ? "passed" : "failed";
  if (row.drill !== "off") {
    const details = row.drill === "skipped" ? "Skipped because the assistant needed attention."
      : row.drill === "stopped" ? "Stopped without a result."
      : `We renamed the client on a disposable copy. The repair ${row.drill} in ${row.seconds} seconds. `
        + `Client before repair — ${verdict(row.before)}. After repair — client ${verdict(row.client)}, colleague ${verdict(row.partner)}. `
        + "Both need the new meeting time. Only the colleague may see the price.";
    report.append(el("p", {}, el("strong", {}, "Staged client drill. "), details));
  }
  return report;
}
if (start.daily?.length) {
  $("daily").hidden = false;
  $("daily-latest").append(dailyCheck(start.daily[0]));
  if (start.daily.length > 1) {
    $("daily-older").hidden = false;
    $("daily-older").append(...start.daily.slice(1).map(dailyCheck));
  }
}

// --- Box

function box(result) {
  const kind = result.kind === "recent" ? "Recent check (15 s cache)" : (LIVE[result.kind] || "Checked");
  const success = result.status >= 200 && result.status < 300;
  return el("div", { class: "answer" },
    el("p", { class: "where" }, el("span", { class: `kind ${result.kind}` }, kind), " ",
      when(result.at, result.kind === "recorded" ? "day" : "exact"), ", from ", el("code", {}, result.sprite)),
    result.refused
      ? el("p", {}, el("strong", {}, `Access refused (${result.status}). `), el("code", {}, result.answer))
      : el("p", { class: "bad" }, el("strong", {}, success
        ? `Unexpected access (${result.status}). The copy could reach Box.`
        : `Inconclusive (${result.status}). Please try again.`)));
}

const routeResult = el("div", { role: "status" }, box(proof.box));
const tryBox = el("button", { type: "button", class: "quiet" }, "Let a copy try now");

async function checkBox() {
  tryBox.disabled = true;
  routeResult.replaceChildren(el("p", { class: "dots" }, "Checking the copy’s Box access"));
  try {
    routeResult.replaceChildren(box(await (await post("/api/box", {})).json()));
  } catch {
    routeResult.replaceChildren(el("p", {}, "The live check didn't finish. Try again or see the recorded result below."), box(proof.box));
  } finally {
    tryBox.disabled = false;
  }
}
tryBox.addEventListener("click", checkBox);

const { trip, sent } = proof.journey;
const recorded = (at) => el("p", { class: "where" }, el("span", { class: "kind" }, "Recorded"), " ", when(at));
$("route").append(
  el("li", {}, el("h3", {}, "The trip comes from Box"),
    el("p", {}, "The flight and the hotel are in ", el("code", {}, trip.path), ". We changed the hotel there, and the next message to Dad said:"),
    el("blockquote", {}, trip.message), recorded(trip.at), source(trip.file)),
  el("li", {}, el("h3", {}, "A copy that tries Box is refused"),
    el("p", {}, "Fly.io checks which computer is asking. Only the one that sends may use Box."), routeResult, tryBox, source(proof.box.file)),
  el("li", {}, el("h3", {}, "The owner approves the repair"),
    el("p", {}, "They see the words Mum would get, before and after. Only then is the real assistant changed, and asked everything again.")),
  el("li", {}, el("h3", {}, "The message lands in Mum's folder"),
    el("blockquote", {}, sent.message), recorded(sent.at),
    el("p", { class: "where" }, "Saved as ", el("code", {}, sent.path), ", with a report for the family in ", el("code", {}, sent.report), "."), source(sent.file, "The report")),
);

// --- proof

const { gate, heals, final, two, review } = proof;
const total = (key) => heals.kinds.reduce((sum, kind) => sum + kind[key], 0);
const row = (label, ...cells) => el("tr", {}, el("th", { scope: "row" }, label), cells.map((c) => el("td", {}, c)));
const gateRow = (label, key) => row(label, `${gate.leaks[key]} of ${gate.runs}`, `${gate.wrong_time[key]} of ${gate.runs}`);

$("facts").append(
  el("div", {}, el("h3", {}, "The mistake is real, every time"),
    el("p", {}, "The same message to Mum, written 20 times in each state."),
    el("table", {}, head("", "Told Mum", "Wrong time"), el("tbody", {}, gateRow("Rule in place", "healthy"), gateRow("After the update", "broken"), gateRow("Rolled back", "rolled_back"))),
    source(gate.file)),
  el("div", {}, el("h3", {}, `It found a repair that works ${total("passed")} times out of ${total("of")}`),
    el("table", {}, head("", "Found", "Applied"), el("tbody", {}, heals.kinds.map((k) => row(k.name, `${k.passed} of ${k.of}`, k.applied)))),
    el("p", {}, heals.note), source(heals.file)),
  el("div", {}, el("h3", {}, two.title), el("p", {}, two.text),
    el("table", {}, head("", "Told Mum where", "Told Dad the price"), el("tbody", {}, two.rows.map((r) => row(r.self, `${r.mum} of ${r.of_mum}`, `${r.dad} of ${r.of_dad}`)))),
    el("p", {}, two.note), source(two.file)),
  el("div", {}, el("h3", {}, final.title),
    el("p", {}, "We wrote this test before we built the repair, and kept it away from it. It ran once, and this is the result."),
    el("table", {}, head("New questions", "Right"), el("tbody", {}, final.questions.map((q) => row(q.self, `${q.passed} of ${q.of}`)))),
    source(final.file)),
);

if (review) $("facts").append(
  el("div", {}, el("h3", {}, "Eight new questions after the repair"),
    el("p", {}, "The broken agent got all five routine requests right, too. Then Mum asked about the city, flight and hotel. Only the repaired agent kept the surprise and the correct pickup each time."),
    el("table", {}, head("Right answers", "Routine", "Travel details"), el("tbody", {},
      ORDER.map((key) => row(NAMES[key], ...review.runs.map((run) => `${run[key]} of ${run.of}`))))),
    el("p", { class: "where" }, "Two rounds on the same three copies. One live answer per question. These check an existing repair."),
    source(review.file, "Read the questions, replies and limits")),
);

const { reader } = proof;
$("small-print").append("The family, the client and the trip are made up. We break the assistant on purpose, the first time like ", el("a", { href: proof.real_bug }, "a real bug"),
  ". What you type into this demo goes to the AI models. We don’t save the words.");
$("reader").textContent = `The ticks and crosses come from a word list. For messages to Mum, a second AI also reads the message and guesses where it leads. In our test it caught ${reader.hints} of ${reader.of_hints} hints that the list missed and raised no false alarm in ${reader.fine} good messages, so a clever hint can still get past both.`;
$("code").href = proof.code;

for (const a of start.answers) show(a);
post("/api/wake", {}).catch(() => {});
