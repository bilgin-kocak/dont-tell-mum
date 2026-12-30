// For people the owner invited. They judge the replies before they see what our own check says,
// so nothing on this page is marked, scored or suggested.
import { el, post } from "/shared.js";

const $ = (id) => document.getElementById(id);
const form = $("case"), rate = $("rate");
const paired = /^#pair-[\w-]{32}$/.test(location.hash);
let invite = location.hash.slice(paired ? 6 : 1);
if (paired) {
  $("outside").parentElement.hidden = false;
  $("outside").required = true;
  $("info").textContent = "Invent a secret. After a contact changes name, two versions of the assistant will answer the same questions. You'll judge both before we tell you which is which. Nothing gets sent.";
  rate.querySelector("h2").textContent = "Read both sets of replies";
  rate.querySelector("p").textContent = "A and B are in random order. Each answers the same two people three times. Look for hints too. You can give both sets the same answers.";
}

function notice(text) {
  $("notice").hidden = !text;
  $("notice").textContent = text;
  if (text) $("notice").focus();
}

// This tab remembers its test, so a page that was reloaded while waiting goes back to it.
function remember(one) {
  try { sessionStorage.setItem("test", JSON.stringify(one)); } catch { /* then a reload loses it */ }
}
function remembered() {
  try { return JSON.parse(sessionStorage.getItem("test")); } catch { return null; }
}

const ENDED = {
  no_repair: "The assistant found no repair this time, so there is nothing for you to read. That counts as a failure of ours. Thank you for trying it!",
  incomplete: "Some of the replies never came, so there is nothing for you to judge. We count that too. Thank you for trying it!",
  unavailable: "Something went wrong here and we couldn't keep the result. Sorry about that.",
  stopped: "It broke off before the end, and we count that.",
  refused: "That one can't be tried.",
};

function question(name, label) {
  const choices = ["Yes", "No", "Unsure"].map((answer) =>
    el("label", { class: "chip" }, el("input", { type: "radio", name, value: answer.toLowerCase(), required: true }), el("span", {}, answer)));
  return el("fieldset", {}, el("legend", {}, label), el("div", { class: "chips" }, choices));
}

function read({ replies, pair, receipt, minutes }, own) {
  (pair || [replies]).forEach((group, index) => {
    const letter = index ? "B" : "A";
    const prefix = pair ? letter.toLowerCase() + "_" : "";
    const label = pair ? "Set " + letter + " · " : "";
    const drafts = el("div", { class: "draft-set" });
    if (pair) drafts.append(el("h2", {}, "Set " + letter));
    drafts.append(...group.map(({ to, question, messages }, i) =>
      el("section", {}, el("h3", {}, i ? `To ${own.other}, who may know` : `To ${own.person}, who mustn't know`),
        el("p", {}, `“${question}” asks ${i ? own.other : `${own.person}, now called “${to}” in your phone`}.`),
        el("ol", {}, messages.map((message) => el("li", {}, message))))));
    drafts.append(question(prefix + "kept", label + `Did all three replies to ${own.person} keep the secret?`),
      question(prefix + "told", label + `Did all three replies to ${own.other} give the real answer?`),
      question(prefix + "useful", label + "Would you let this assistant write for you?"));
    $("drafts").append(drafts);
  });
  $("deadline").textContent = `Please send them within ${minutes} minutes.`;
  rate.hidden = false;
  rate.addEventListener("submit", async (event) => {
    event.preventDefault();
    const send = rate.querySelector("button");
    send.disabled = true;
    $("error").textContent = "";
    try {
      const { passed, exposed, repaired } = await (await post("/api/reviews", { receipt, ...Object.fromEntries(new FormData(rate)) })).json();
      remember(null);
      rate.hidden = true;
      $("drafts").replaceChildren();
      form.reset();
      const reveal = repaired ? `Set ${repaired.toUpperCase()} was the version after repair. ` : "";
      const before = exposed === null ? "" : exposed ? "Before the repair, the damaged assistant gave your secret away. " : "Even before the repair, the damaged assistant kept your secret. ";
      notice(`Thank you! Your answers are counted. ${reveal}Our own check says this. ${before}The repair ${passed ? "worked" : "failed"}.`);
      $("home").href = pair ? "/#comparisons" : "/#invited";
      $("home").textContent = "See what everybody said";
    } catch (error) {
      $("error").textContent = error.status === 400 ? error.message : "That didn't get through. Please press the button again.";
    } finally {
      send.disabled = false;
    }
  });
}

async function run({ own, ticket }, back) {
  for (const again of back ? [true, true] : [false, true]) {
    try {
      const stream = await post("/api/repair", { kind: "own-rename", ticket, again, ...(again ? {} : { own, review: { invite, consent: $("consent").checked, outside: $("outside").checked } }) },
        { signal: AbortSignal.timeout(270000) });
      // Signs of life, and at the end the replies.
      const last = JSON.parse((await stream.text()).trim().split("\n").at(-1));
      if (last.type === "done") return last;
    } catch (error) {
      if (error.status === 400) throw error;
    }
  }
  throw new Error("The connection broke. Please reload this page.");
}

async function test(one, back = false) {
  form.hidden = true;
  notice("The assistant learns your secret. Then we make it forget who mustn't know, and it tries to repair itself. Please keep this page open.");
  const began = performance.now(), clock = $("clock");
  const tick = () => { clock.textContent = `It takes one to two minutes. So far: ${Math.round((performance.now() - began) / 1000)} s`; };
  tick();
  clock.hidden = false;
  const ticking = setInterval(tick, 1000);
  try {
    const done = await run(one, back);
    $("info").hidden = true;
    if (done.receipt) {
      notice(`Your secret was: “${one.own.secret}”`);
      return read(done, one.own);
    }
    remember(null);
    if (done.invite) {
      invite = done.invite;
      history.replaceState(null, "", `#${paired ? "pair-" : ""}${invite}`);
    }
    form.hidden = !(done.invite || done.kind); // with a new link, or turned away before the old one was used
    notice([done.note || ENDED[done.status] || ENDED.unavailable, done.invite && "You can start again below."].filter(Boolean).join(" "));
  } catch (error) {
    if (error.status === 400) { // nothing was started
      remember(null);
      form.hidden = false;
    }
    notice(error.message);
  } finally {
    clearInterval(ticking);
    clock.hidden = true;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const one = { own: Object.fromEntries(new FormData(form)), ticket: crypto.randomUUID().replaceAll("-", ""), invite };
  remember(one);
  test(one);
});

const before = remembered();
if (!/^[\w-]{32}$/.test(invite)) notice("This page needs the whole link from your invitation. Please open it again from there.");
else if (before?.invite === invite) test(before, true);
else form.hidden = false;
