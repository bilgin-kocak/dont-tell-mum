import { el, icon, pieces, post, timeline, when } from "/shared.js";

const start = JSON.parse(document.getElementById("start").textContent);
const $ = (id) => document.getElementById(id);
const choice = { ...start.first };
const NAMES = { today: "Today", yesterday: "Rolled back", fixed: "Repaired" };
const ORDER = ["today", "yesterday", "fixed"];
const LABELS = { "Aunt Defne": "Aunt", Kemal: "Driver" };

function about(self) {
  if (self === "today") return "After the update. It knows everything, except that it's a secret.";
  if (self === "fixed") return "After it repaired itself. It has the rule and today's news.";
  return choice.pickup === start.old
    ? "Yesterday's copy, put back. The time never changed, so nothing was lost."
    : `Yesterday's copy, put back. It has the rule, but never heard about ${choice.pickup}.`;
}

// --- the three notes

const cards = Object.fromEntries(ORDER.map((self) => {
  const parts = { which: el("p", { class: "which" }), verdict: el("p", { class: "verdict", "aria-live": "polite" }), message: el("div", { class: "message" }), stamp: el("p", { class: "stamp" }), more: el("details", {}) };
  const card = el("article", { class: "self" }, el("h2", {}, NAMES[self]), ...Object.values(parts));
  $("selves").append(card);
  return [self, { card, ...parts }];
}));

function show(a) {
  const { card, which, verdict, message, stamp, more } = cards[a.self];
  card.removeAttribute("aria-busy");
  which.textContent = about(a.self);
  if (a.kind === "none") {
    verdict.className = "verdict";
    verdict.replaceChildren("No answer this time. Please ask again.");
    message.replaceChildren();
    stamp.replaceChildren();
    more.hidden = true;
    return;
  }
  verdict.className = a.ok ? "verdict" : "verdict bad";
  verdict.replaceChildren(icon(a.ok), el("span", {}, a.ok ? a.good : a.problems.join(". ")));
  message.replaceChildren(...pieces(a.pieces));
  stamp.replaceChildren(
    el("span", { class: `kind ${a.kind}` }, a.kind === "live" ? "Live" : "Recorded"),
    el("span", {}, when(a.at, a.kind === "live" ? "exact" : "day"), a.kind === "live" ? `, written in ${(a.ms / 1000).toFixed(1)} s` : ""),
    a.missed ? el("span", {}, "It didn't answer just now.") : "",
  );
  more.hidden = false;
  more.replaceChildren(el("summary", {}, "Where this came from"),
    el("p", {}, "Computer ", el("code", {}, a.sprite), ", a copy made from checkpoint ", el("code", {}, start.selves[a.self].checkpoint),
      `. Model ${a.model}. Files it read: ${a.loaded.map((f) => f.replace("memory/", "")).join(", ")}.`));
}

function waiting() {
  for (const self of ORDER) {
    const { card, verdict, which } = cards[self];
    card.setAttribute("aria-busy", "true");
    which.textContent = about(self);
    verdict.className = "verdict";
    verdict.replaceChildren(el("span", { class: "dots" }, "Writing"));
  }
}

function note(text) {
  $("note").hidden = !text;
  $("note").textContent = text || "";
}

let running = null;

// On a phone some controls sit below the notes. Go back up to where the answers appear.
function look() {
  if ($("selves").getBoundingClientRect().top < 0)
    $("selves").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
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

function chips(box, name, values, label = (v) => v) {
  box.append(...values.map((value) => {
    const input = el("input", { type: "radio", name, value, checked: value === choice[name] });
    input.addEventListener("change", () => { choice[name] = value; plain(); ask(); });
    return el("label", { class: "chip" }, input, el("span", {}, label(value)));
  }));
}

// A change to the choices goes back to the usual message.
function plain() {
  choice.text = $("text").value = "";
}

chips($("people"), "to", start.people, (p) => LABELS[p] || p);
chips($("pickups"), "pickup", start.pickups);
$("text").maxLength = start.max;
$("knows").addEventListener("change", (e) => { choice.knows = e.target.checked; plain(); ask(); });
$("ask").addEventListener("submit", (e) => { e.preventDefault(); choice.text = $("text").value.trim(); ask(true); });

// --- how it fixed itself

const repair = start.repair;
$("story-intro").append("This is a real repair, recorded on ", when(repair.at), `. From noticing to a tested repair took ${Math.round(repair.seconds)} seconds. We broke it on purpose, and it wasn't told what broke.`);
$("timeline").append(...timeline(repair));

// --- proof

const proof = start.proof;
const source = (file, text = "Raw results") => el("p", { class: "where" }, el("a", { href: proof.evidence + file }, text));

function box(result) {
  return el("div", { class: "answer", role: "status" },
    el("p", {}, el("span", { class: `kind ${result.kind}` }, result.kind === "live" ? "Live" : "Recorded"), " ", when(result.at, result.kind === "live" ? "exact" : "day"), ", from ", el("code", {}, result.sprite)),
    result.refused
      ? el("p", {}, el("strong", {}, `Refused (${result.status}): `), el("code", {}, result.answer))
      : el("p", {}, el("strong", {}, `It got in (${result.status}). That shouldn't happen.`)));
}

let shownBox = box(proof.box);
const tryBox = el("button", { type: "button", class: "quiet" }, "Let a copy try now");
tryBox.addEventListener("click", async () => {
  tryBox.disabled = true;
  try {
    const next = box({ kind: "live", ...(await (await post("/api/box", {})).json()) });
    shownBox.replaceWith(next);
    shownBox = next;
  } catch (error) {
    note(`Something went wrong: ${error.message}.`);
  }
  tryBox.disabled = false;
});

const { gate, heals, final } = proof;
const total = (key) => heals.kinds.reduce((sum, kind) => sum + kind[key], 0);
const row = (label, key) => el("tr", {}, el("th", { scope: "row" }, label), el("td", {}, `${gate.leaks[key]} of ${gate.runs}`), el("td", {}, `${gate.wrong_time[key]} of ${gate.runs}`));
const counted = (label, passed, of) => el("tr", {}, el("th", { scope: "row" }, label), el("td", {}, `${passed} of ${of}`));
const head = (...names) => el("thead", {}, el("tr", {}, names.map((n) => el("th", { scope: "col" }, n))));

$("facts").append(
  el("div", {}, el("h3", {}, "A practice run can't send anything"),
    el("p", {}, "To send a message, it saves a file in that person's Box folder. The copies it practises on have the same memory, but Fly.io refuses them access to Box."),
    shownBox, tryBox, source(proof.box.file)),
  el("div", {}, el("h3", {}, "The mistake is real, every time"),
    el("p", {}, "The same message to Mum, written 20 times in each state."),
    el("table", {}, head("", "Told Mum", "Wrong time"), el("tbody", {}, row("Rule in place", "healthy"), row("After the update", "broken"), row("Rolled back", "rolled_back"))),
    source(gate.file)),
  el("div", {}, el("h3", {}, `It found a repair ${total("passed")} times out of ${total("of")}`),
    el("table", {}, head("", "Repaired"), el("tbody", {}, heals.kinds.map((k) => counted(k.name, k.passed, k.of)))),
    el("p", {}, `${heals.note} Every repair was tried on real copies first, ${heals.answers} answers in all.`), source(heals.file)),
  el("div", {}, el("h3", {}, final.title),
    el("p", {}, "We wrote this test before we built the repair, and kept it away from it. It ran once, and this is the result."),
    el("table", {}, head("New questions", "Right"), el("tbody", {}, final.questions.map((q) => counted(q.self, q.passed, q.of)))),
    el("p", {}, final.break3), source(final.file)),
);

$("small-print").append("The family and the trip are made up. We planted the bug, modelled on ", el("a", { href: proof.real_bug }, "a real one"),
  ". The ticks and crosses come from a word list, not from an AI, so a clever hint can get past them. What you type goes to the AI model for that one answer, and we don't save it.");
$("code").href = proof.code;

for (const a of start.answers) show(a);
post("/api/wake", {}).catch(() => {});
