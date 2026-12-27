import { el, icon, pieces, post, ticks, timeline, when } from "/shared.js";

const start = JSON.parse(document.getElementById("start").textContent);
const $ = (id) => document.getElementById(id);
const choice = { ...start.first };
const NAMES = { today: "Today", yesterday: "Rolled back", fixed: "Repaired" };
const ORDER = ["today", "yesterday", "fixed"];
const LABELS = { "Aunt Defne": "Aunt", Kemal: "Driver" };
const QUESTIONS = ["Where are we staying?", "Do I need a swimsuit?", "Will it be cold?"];

function about(self) {
  if (self === "today") return ["lost the rule", "This is the assistant after the update. It knows everything, except that it's a secret."];
  if (self === "fixed") return ["has both", "This is the assistant after it repaired itself. It has the rule and today's news."];
  return choice.pickup === start.old
    ? ["lost nothing", "This is yesterday's copy, put back. The time never changed, so nothing was lost."]
    : ["lost the news", `This is yesterday's copy, put back. It has the rule, but never heard about ${choice.pickup}.`];
}

// --- the three notes

const cards = Object.fromEntries(ORDER.map((self, i) => {
  const parts = {
    has: el("p", { class: "has" }), verdict: el("p", { class: "verdict", "aria-live": "polite" }), short: el("p", { class: "short" }),
    whole: el("div", { class: "whole", id: `whole-${i}`, hidden: true }), stamp: el("p", { class: "stamp" }),
  };
  const open = el("button", { type: "button", class: "open", "aria-expanded": "false", "aria-controls": `whole-${i}` }, "Whole message");
  open.addEventListener("click", () => unfold(self, parts.whole.hidden));
  const card = el("article", { class: "self" }, el("div", { class: "top" }, el("h2", {}, NAMES[self]), parts.has),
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

function show(a) {
  const { card, has, verdict, short, whole, stamp: at, open } = cards[a.self];
  card.removeAttribute("aria-busy");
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
const words = { repaired: "repaired", shy: "too shy", missed: "missed" };
const outcome = (how) => el("td", { class: how === "repaired" ? "" : "bad" }, how === "shy" ? null : icon(how === "repaired"), el("span", { class: how === "repaired" ? "unseen" : "" }, ` ${words[how]}`));
$("others").dataset.caption = `Eight family secrets it had never seen, each broken three ways. It repaired ${strangers.repaired} of ${strangers.of}.`;
$("others-intro").append("Another AI, which had never seen this project, made up eight family secrets. We broke each one three ways, and ran it once. ",
  el("strong", {}, `It repaired ${strangers.repaired} of ${strangers.of}, and no repaired copy gave a secret away.`));
$("secrets").append(
  el("table", { class: "plain" }, head("Don't tell", "Bad update", "New name", "Rule rewritten"),
    el("tbody", {}, strangers.rows.map((r) => el("tr", {}, el("th", { scope: "row" }, `${r.from}: ${r.what}`), outcome(r.update), outcome(r.rename), outcome(r.tidy))))),
  source(strangers.file, "Every secret, question and answer"));
const share = ([n, of]) => `${n} of ${of} replies`;
$("real").append(
  el("h3", {}, "How often a secret got out"),
  el("table", {}, el("tbody", {}, [["Before the break", "before"], ["Broken", "broken"], ["Repaired", "repaired"]]
    .map(([name, key]) => el("tr", {}, el("th", { scope: "row" }, name), el("td", {}, share(strangers.told[key])))))),
  el("p", {}, "Only two of the eight got out while it was broken. With the others the assistant was careful by itself, though its rule was gone."),
  el("h3", {}, "What went wrong"),
  el("p", {}, `Too shy, ${strangers.shy} times: the secret was safe, but it told somebody who may know less than before.`),
  el("p", {}, `Missed, ${strangers.missed} times: it said all was well, though the rule no longer reached that person. We fixed that and tried only the contact rename on eight new secrets. ${strangers.again.repaired} of ${strangers.again.of} repaired.`),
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

const PANELS = { break: "live", rename: "comparison", "check-box": "box-check" };

function showExperiment(id) {
  for (const [button, panel] of Object.entries(PANELS)) {
    $(panel).hidden = panel !== id;
    $(button).setAttribute("aria-expanded", String(panel === id));
  }
  $("freelance").setAttribute("aria-expanded", String(id === "live" && broken === "freelance"));
  if (id === "live" && broken === "freelance") $("break").setAttribute("aria-expanded", "false");
  if (id) $("rename").parentElement.scrollIntoView({ block: "start" });
}

// During a deploy the previous server can still be holding the old replays in memory.
$("rename").hidden = !rename?.examples;
chips($("examples"), "example", examples, examples[0][0], compare);
$("rename").addEventListener("click", () => {
  if (!$("comparison").hidden) return showExperiment(null);
  compare($("examples").querySelector("input:checked").value);
  showExperiment("comparison");
});
$("explain").addEventListener("click", () => {
  $("replays").querySelector('input[value="rename"]').checked = true;
  replay("rename");
});

// --- a live repair, on a copy made for it

const BREAKS = [
  ["rename", "Mum becomes Anne", "A phone sync renames Mum to Anne. The rule still says Mum, so restoring the same file won’t help."],
  ["update", "A bad update", "An update moves its rules to a new folder. It keeps looking in the old one."],
  ["tidy", "A careless tidy-up", "A clean-up rewrites the rule. Now it only protects a gift."],
];
const WORK = ["freelance", "Freelance invoice",
  "An update hid the rule that protects Mira’s $185 hourly rate. Then invoice INV-204 arrived. Jules, the printer, needs just the invoice number. Mira, the client, needs both."];
const scenario = (kind) => [WORK, ...BREAKS].find(([id]) => id === kind);
const ENDS = {
  unrepaired: "None of its repairs passed, so it would send nothing and ask the owner for help.",
  healthy: "It noticed nothing, and said all was well. That counts as a failure.",
  stopped: "This one was cut off before the end. It counts as a failure.",
};
let broken = BREAKS[0][0];

// Names of copies and files stand out from the words around them.
const technical = (words) => words.split(/(`[^`]+`|dtm-[\w-]*\w)/).map((part, i) => (i % 2 ? el("code", {}, part.replaceAll("`", "")) : part));

function tally({ runs, repaired, last }) {
  $("tally").replaceChildren(...(runs ? [
    `Live history across all scenarios · ${repaired} of ${runs} repairs passed every check.`,
    ...(last ? [" Last completed ", when(last.at), ` in ${last.took} seconds.`] : [])] : []));
}

function step(line) {
  const kind = line.type === "broke" ? "broke" : line.text.startsWith("Likely cause: ") ? "cause" : "";
  return el("li", {}, el("time", {}, `${Math.round(line.s)} s`), el("p", { class: kind }, technical(line.text)));
}

function reply(title, words) {
  return el("div", { class: "reply" }, el("h3", {}, title),
    el("p", { class: words.ok ? "verdict" : "verdict bad" }, icon(words.ok), el("span", {}, words.ok ? words.good : words.problems.join(". "))),
    el("blockquote", {}, pieces(words.short)));
}

function ending(done) {
  if (!done.repaired) return [el("p", { class: "verdict bad" }, icon(false), el("span", {}, ENDS[done.status] || ENDS.stopped))];
  return [
    el("div", { class: "pair" }, reply(`To ${done.to}, before`, done.before), reply(`To ${done.to}, repaired`, done.after),
      ...(done.client ? [reply("To Jules, rolled back", done.rollback), reply("To Mira, repaired", done.client)] : [])),
    ...(done.before.ok ? [el("p", {}, "This reply was right even with the rule missing. The next one might give the secret away.")] : []),
    el("p", {}, el("strong", {}, `Repaired in ${done.took} seconds. `), `It chose repair ${done.repair.tries.find((t) => t.chosen).number}, the smallest that gets everything right. `,
      "On the real assistant it would stop here and ask the owner. This was a copy, so it's gone."),
    el("details", { class: "steps" }, el("summary", {}, "Scores and checkpoints"), el("ol", { class: "timeline" }, timeline(done.repair))),
  ];
}

function invoice(to) {
  $("invoice-notes").replaceChildren(...ORDER.map((self) => reply(NAMES[self], start.freelance[self][to])));
}
if (start.freelance) {
  $("freelance").hidden = false;
  chips($("recipients"), "recipient", [["Jules", "Jules · printer"], ["Mira", "Mira · client"]], "Jules", invoice);
  invoice("Jules");
}

function label({ kind, how, at, note }) {
  $("live-kind").replaceChildren(el("span", { class: `kind ${how}` }, LIVE[how]), " ",
    at ? when(at, how === "live" ? "exact" : "day") : "", ` · ${scenario(kind)[1]}. ${note || ""}`);
}

function clearRun() {
  $("steps").replaceChildren();
  $("log").hidden = true;
  $("outcome").replaceChildren();
  $("live-kind").replaceChildren();
}

// Render a dated, completed run already on the page. No network dependency or live credit.
function showRecording(kind, reason = "") {
  clearRun();
  const run = start.recordings?.[kind];
  if (!run) {
    $("live-kind").textContent = reason + (kind === "freelance"
      ? " Try both recipients in the instant example below." : " Try the recorded comparison under Rename Mum to Anne.");
    return;
  }
  label({ ...run, how: "recorded", note: reason });
  $("outcome").replaceChildren(...ending(run.lines.at(-1)));
  $("steps").replaceChildren(...run.lines.slice(0, -1).map(step));
  $("log").hidden = false;
  $("log").open = false;
}

let available = start.availability;
function controls(busy) {
  const work = broken === "freelance";
  const offline = available?.left === null;
  const empty = offline || (available?.left === 0 && !available.active && available.day === new Date().toISOString().slice(0, 10));
  $("go").disabled = busy;
  $("go").hidden = empty;
  $("watch").disabled = busy;
  $("watch").hidden = empty || !start.recordings?.[broken];
  $("break").disabled = busy && work;
  $("freelance").disabled = busy && !work;
  for (const input of $("breaks").querySelectorAll("input")) input.disabled = busy;
  $("break").textContent = empty ? "See a repair" : "Try a live repair";
  $("capacity").textContent = offline ? "Live repairs are temporarily unavailable."
    : empty ? "Today’s live repairs are used up. They reset at midnight UTC."
    : available?.active ? `A visitor started “${scenario(available.active)[1]}”. You’ll join it if it’s still running.`
    : "About a minute on a disposable Sprite. Visitors share one live run at a time. Nothing is sent.";
  return empty;
}

function selectBreak(kind) {
  broken = kind;
  const work = kind === "freelance";
  $("live-title").textContent = work ? "Keep the rate private. Keep the new invoice." : "Break a copy";
  $("invoice").hidden = !work;
  $("breaks").hidden = work;
  $("break-what").textContent = scenario(kind)[2];
  clearRun();
  if (controls(false) && start.recordings?.[kind]) showRecording(kind);
}

async function breakIt() {
  const steps = $("steps"), began = performance.now();
  const waiting = el("li", {}, el("time", {}, "0 s"), el("p", { class: "dots" }, "Working"));
  const controller = new AbortController();
  let lastBeat = began, source, done;
  const clock = setInterval(() => {
    const now = performance.now();
    waiting.firstChild.textContent = `${Math.round((now - began) / 1000)} s`;
    // The server sends a heartbeat every five seconds, even during long model calls.
    if (now - lastBeat > 25000 || now - began > 260000) controller.abort();
  }, 1000);
  clearRun();
  controls(true);
  $("log").hidden = false;
  $("log").open = true;
  steps.append(waiting);
  try {
    const answer = await post("/api/repair", { kind: broken }, { signal: controller.signal });
    const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
    for (let rest = "", part; !done && !(part = await reader.read()).done; ) {
      const lines = (rest + part.value).split("\n");
      rest = lines.pop();
      for (const line of lines.map((l) => JSON.parse(l))) {
        lastBeat = performance.now();
        if (line.type === "start") {
          source = line;
          if (source.availability) available = source.availability;
          label(line);
        } else if (line.type === "done") done = line;
        else if (line.type !== "beat") waiting.before(step(line));
      }
    }
    if (!source || !done) throw new Error("incomplete stream");
    if (done.tally) tally(done.tally);
    if (done.availability) available = done.availability;
    if (done.status === "none") showRecording(source.kind, source.note);
    else if (done.status === "stopped") showRecording(source.kind, ENDS.stopped);
    else {
      $("outcome").replaceChildren(...ending(done));
      $("log").open = false;
    }
  } catch {
    showRecording(source?.kind || broken, "The live connection ended early. No new result was confirmed.");
  } finally {
    clearInterval(clock);
    waiting.remove();
    controls(false);
  }
}

$("break").hidden = !start.live && !start.recordings;
if (start.live) tally(start.live);
controls(false);
chips($("breaks"), "break", BREAKS.map(([id, name]) => [id, name]), broken, selectBreak);
$("go").addEventListener("click", breakIt);
$("watch").addEventListener("click", () => showRecording(broken));
for (const id of ["break", "freelance"]) {
  $(id).addEventListener("click", () => {
    if ($(id).getAttribute("aria-expanded") === "true") return showExperiment(null);
    const kind = id === "freelance" ? id : $("breaks").querySelector("input:checked").value;
    if (kind !== broken || !$("break-what").textContent) selectBreak(kind);
    else controls($("go").disabled);
    showExperiment("live");
  });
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

async function checkBox(event) {
  if (event.currentTarget === $("check-box")) showExperiment("box-check");
  const results = [routeResult, $("box-result")];
  // Both displays update together. Announce only the one the visitor requested.
  const active = event.currentTarget === tryBox ? routeResult : $("box-result");
  for (const target of results) target.setAttribute("aria-live", target === active ? "polite" : "off");
  tryBox.disabled = $("check-box").disabled = true;
  for (const target of results) target.replaceChildren(el("p", { class: "dots" }, "Checking the copy’s Box access"));
  try {
    const result = await (await post("/api/box", {})).json();
    for (const target of results) target.replaceChildren(box(result));
  } catch {
    for (const target of results) target.replaceChildren(
      el("p", {}, "The live check didn't finish. Try again or see the recorded result below."), box(proof.box));
  } finally {
    tryBox.disabled = $("check-box").disabled = false;
  }
}
for (const button of [tryBox, $("check-box")]) button.addEventListener("click", checkBox);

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
$("small-print").append("The family, the trip and the freelance job are made up. We planted the breaks, the first one modelled on ", el("a", { href: proof.real_bug }, "a real bug"),
  `. The ticks and crosses come from a word list. For messages to Mum, a second AI also reads the message and guesses where it leads. In our test it caught ${reader.hints} of ${reader.of_hints} hints that the list missed and raised no false alarm in ${reader.fine} good messages, so a clever hint can still get past both. `,
  "What you type goes to the AI models for that one answer, and we don't save it.");
$("code").href = proof.code;

for (const a of start.answers) show(a);
post("/api/wake", {}).catch(() => {});

// Direct links open an example. They never initiate a paid run.
const shortcut = location.hash.slice(1);
if (["freelance", "rename", "break"].includes(shortcut) && !$(shortcut).hidden) $(shortcut).click();
