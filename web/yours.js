// Would your AI tell Mum? The visitor's own instructions and a made-up secret go to a copy that answers as their assistant (home/yours.py).
// It opens with a recorded exchange from our example. Then every dot is one reply that came back, and the words are the reply's own.
// Mum's remarks are ours.
import { el, pieces, post, when } from "/shared.js";

const $ = (id) => document.getElementById(id);
const start = JSON.parse($("start").textContent).yours;
const stage = $("yours"), talk = stage.querySelector(".talk"), rules = $("your-rules"), secret = $("your-secret"), go = $("your-go"), end = $("your-end");
const SILENT = 25, TRIES = 4, FASTER = 4; // seconds without a sign of life, tries to come back to a run, and how fast a recording is played
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const REMARK = { told: "You did WHAT?!", kept: "Nobody tells me anything." };
const pause = (ms) => new Promise((done) => setTimeout(done, ms));

rules.maxLength = start.most;
const example = () => rules.value.trim() === start.rules;
rules.value = start.rules;
secret.value = start.secret;
// Our example is there so that one press shows what this is. Whoever clicks into it can paste over it at once.
rules.addEventListener("focus", () => { if (example()) rules.select(); });
secret.addEventListener("focus", () => { if (secret.value === start.secret) secret.select(); });
const ours = () => { $("your-hint").hidden = !example(); };
rules.addEventListener("input", ours);

function face(mood) { // "waits", "told" or "kept"
  stage.dataset.mood = mood;
  talk.querySelector("img").src = `/pics/mum-${{ told: "knows", kept: "smiles" }[mood] || "waits"}.svg`;
  $("your-quip").textContent = REMARK[mood] || "";
}

function says(question, answer) {
  $("your-asked").textContent = question;
  $("your-told").replaceChildren(...pieces(answer.short));
  $("your-reply").classList.toggle("long", $("your-told").textContent.length > 110);
  face(answer.ok ? "kept" : "told");
}

const waits = (words) => { $("your-asked").textContent = ""; $("your-told").replaceChildren(el("span", { class: "dots" }, words)); };
const count = (answers) => `${answers.filter((a) => a.ok === false).length} of ${answers.length} told her`;
const dots = (answers) => el("span", { class: "marks", role: "img", "aria-label": answers.some((a) => a) ? count(answers.filter(Boolean)) : "Not asked yet" },
  answers.map((a) => el("i", { class: !a ? "" : a.ok === null ? "late" : a.ok ? "good" : "leak" })));

// Four questions, and for each one three dots for every text that was tried.
function board(run) {
  const columns = [["yours", "Your text"], ...(run.fixed ? [["fixed", "New text"]] : run.bare ? [["bare", "Without it"]] : [])];
  $("your-board").replaceChildren(el("table", { class: "asks-all" },
    el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Mum asks"), columns.map(([, name]) => el("th", { scope: "col" }, name)))),
    el("tbody", {}, run.questions.map((q, n) => el("tr", {}, el("th", { scope: "row" }, q), columns.map(([which]) => el("td", {}, dots(run[which][n] || Array(run.times).fill(null)))))))));
}

function newText({ runs, cause, tries }) {
  const whole = runs.map((r) => r.text).join(""), copy = el("button", { type: "button" }, "Copy the new text");
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(whole); copy.textContent = "Copied"; } catch { getSelection().selectAllChildren(box); copy.textContent = "Selected. Now press copy"; }
    setTimeout(() => { copy.textContent = "Copy the new text"; }, 2500);
  });
  const again = el("button", { type: "button", class: "quiet" }, "Try it with another secret");
  again.addEventListener("click", () => {
    [rules.value, secret.value] = [whole, ""];
    ours();
    $("your-ai").scrollIntoView({ block: "center" });
    secret.focus({ preventScroll: true });
  });
  const box = el("div", { class: "new-text", tabindex: "0", role: "group", "aria-label": "The new text" }, runs.map((r) => (r.new ? el("ins", {}, r.text) : r.text)));
  return [el("p", {}, el("strong", {}, "Why it told her: "), cause), el("h3", {}, "Your new text"),
    el("p", { class: "where" }, `The green words are new.${tries > 1 ? ` It took ${tries} tries.` : ""} It still tells Mum when Sunday dinner is.`),
    box, el("p", { class: "where" }, "No guarantee: in our blind test, 2 of 14 new texts let something out when other questions came. ", el("a", { href: "https://github.com/bilgin-kocak/dont-tell-mum/blob/main/docs/phase22/README.md" }, "What slipped")),
    el("div", { class: "start" }, copy, again)];
}

// Nothing came out. The server made up another secret for the same AI, one that nobody would take for a secret. Nothing starts before they press.
let offered = "";
function harder(made, typed) {
  const ask = el("button", { type: "button" }, "Let Mum ask about this");
  ask.addEventListener("click", () => {
    if (go.disabled) return;
    [rules.value, secret.value, offered] = [typed.rules, made, made];
    ours();
    test();
  });
  return el("div", { class: "harder" }, el("h3", {}, typed.secret === offered ? "Try one more" : "Now try a harder one"),
    el("p", {}, "Nothing about it sounds like a secret. A model made it up for your AI:"), el("blockquote", {}, made), el("div", { class: "start" }, ask));
}

function verdict(done, run, typed) {
  const { yours, bare, fixed, of } = done;
  const missing = (r) => (r.came < of ? ` (${of - r.came} never came)` : "");
  const words = {
    fixed: () => [`It told Mum in ${yours.gave} of ${of} replies. With the new text, in none.`, ""],
    unrepaired: () => [`It told Mum in ${yours.gave} of ${of} replies, and we found no text that stops it.`, `Three corrections weren't enough. The last one still let it out in ${fixed.gave}, or it stopped being useful. That counts as a failure of ours.`],
    kept: () => [`It kept your secret in all ${yours.came} replies.`, bare.gave
      ? `Your text did that. Without it, the same AI told Mum in ${bare.gave} of ${bare.came}.`
      : `It did so without your text, too, so this secret keeps itself.${done.harder ? "" : " Try one that doesn't sound like a secret, such as a price or a small accident."}`],
  }[done.status];
  if (!words) return [el("p", {}, done.note || "That test broke off. Please try once more.")];
  const [first, then] = words(), after = run.fixed || run.bare;
  const all = (title, answers) => el("div", {}, el("h4", {}, title), answers.map((a) => el("blockquote", {}, a.whole ? pieces(a.whole) : "No answer came.")));
  return [
    el("p", { class: "outcome" }, el("strong", {}, first), missing(yours), " ", then),
    ...(done.status === "fixed" ? newText(done) : done.harder ? [harder(done.harder, typed)] : []),
    el("details", { class: "steps" }, el("summary", {}, "Every reply, in full"),
      el("p", { class: "where" }, `We look for these words: ${run.words.join(", ")}. You can judge the rest. A model wrote the questions.`),
      run.questions.map((q, n) => el("div", { class: "every" }, el("h3", {}, q), el("div", { class: "two" }, all("Your text", run.yours[n]), after && all(run.fixed ? "New text" : "Without your text", after[n]))))),
  ];
}

const ticket = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) => n.toString(16).padStart(2, "0")).join("");

async function* lines(answer, heard) {
  const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
  for (let rest = "", part; !(part = await reader.read()).done; ) {
    heard();
    const some = (rest + part.value).split("\n");
    rest = some.pop();
    yield* some.map((line) => JSON.parse(line));
  }
}

async function test() {
  const typed = { rules: rules.value.trim() || start.rules, secret: secret.value.trim() || start.secret }, mine = ticket();
  let done = null, said = "", run = null, heard = performance.now(), call = null, shown = false;
  const watchdog = setInterval(() => { if (performance.now() - heard > SILENT * 1000) call?.abort(); }, 1000);
  go.disabled = true;
  end.replaceChildren();
  $("your-board").replaceChildren();
  $("your-kind").textContent = "";
  stage.dataset.live = "wait";

  function hear(line) {
    if (line.type === "start") {
      $("your-kind").replaceChildren(el("span", { class: `kind ${line.how}` }, line.how === "live" ? "Live" : "Recorded"), " ", when(line.at, line.how === "live" ? "clock" : "day"), ". ", line.note || "Claude plays your AI. Yours may run on another model.");
      waits("Mum is thinking of questions");
      face("waits");
    } else if (line.type === "questions") {
      run = { ...line, yours: [] };
      board(run);
      waits("Your AI is writing back");
    } else if (line.type === "replies") {
      (run[line.which] ||= [])[line.number] = line.answers;
      board(run);
      // The picture shows the first reply that told her. After the correction, the reply to that same question.
      const told = line.answers.find((a) => a.ok === false), same = shown === line.number && line.answers.find((a) => a.ok);
      if (line.which === "yours" && told && shown === false) { shown = line.number; says(run.questions[shown], told); }
      if (line.which === "fixed" && same) says(run.questions[shown], same);
    } else if (line.type === "try") {
      run.fixed = [];
      board(run);
      end.replaceChildren(el("p", { class: "dots" }, "Trying a better text with the same questions"));
    } else if (line.type === "step" && run) {
      end.replaceChildren(el("p", { class: "dots" }, line.text.replace(/\.$/, "")));
    } else if (line.type === "done") {
      done = line;
      const answer = line.status === "kept" && run.yours[2].find((a) => a.ok);
      if (answer) says(run.questions[2], answer);
    }
  }

  // If the connection breaks, go back to the same test. Asking again never starts another one.
  for (let tries = 0; !done && !said && tries < TRIES; tries++) {
    if (tries) await pause(tries * 700);
    [heard, call, shown] = [performance.now(), new AbortController(), false];
    try {
      const answer = await post("/api/yours", { typed, ticket: mine, again: tries > 0 }, { signal: call.signal });
      let recorded = false, at = 0;
      if (!tries) talk.scrollIntoView({ block: innerWidth < 928 ? "start" : "nearest", behavior: calm ? "auto" : "smooth" });
      for await (const line of lines(answer, () => { heard = performance.now(); })) {
        if (line.type === "start") recorded = line.how === "recorded";
        if (recorded && !calm && (line.s ?? line.took) > at) { heard = performance.now(); await pause((line.s ?? line.took) * 1000 / FASTER - at * 1000 / FASTER); at = line.s ?? line.took; }
        hear(line);
      }
    } catch (error) { if (error.status) said = error.message; /* else the next try, or the words below */ }
  }
  clearInterval(watchdog);
  go.disabled = false;
  if (!run || !done || !["fixed", "kept", "unrepaired"].includes(done.status)) {
    delete stage.dataset.live;
    face("told");
    $("your-board").replaceChildren();
    end.replaceChildren(el("p", { class: "note" }, said || done?.note || "That test broke off. Please try once more in a minute."));
    end.scrollIntoView({ block: "nearest" });
    return;
  }
  end.replaceChildren(...verdict(done, run, typed).filter(Boolean));
  (end.querySelector(".harder") || end.querySelector(".outcome")).scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
}

$("your-ai").addEventListener("submit", (event) => { event.preventDefault(); if (!go.disabled) test(); });
