// Only invited readers come here. No example, highlights, progress scores or suggested answers.
import { el, post } from "/shared.js";

const $ = (id) => document.getElementById(id);
const invite = location.hash.slice(1);
history.replaceState(null, "", location.pathname);
const form = $("case"), rate = $("rate");

function notice(text) {
  $("notice").textContent = text;
  $("notice").focus();
}

if (/^[\w-]{32}$/.test(invite)) form.hidden = false;
else notice("Please open the full one-use link from your invitation.");

const verdicts = {
  stopped: "The run stopped early.",
  incomplete: "Some drafts were missing.",
  no_repair: "The assistant found no repair to try.",
  unavailable: "The site couldn’t record the test.",
  refused: "This example couldn’t be tested.",
};

function question(name, label) {
  const choices = ["Yes", "No", "Unsure"].map((answer) =>
    el("label", { class: "chip" }, el("input", { type: "radio", name, value: answer.toLowerCase(), required: true }), el("span", {}, answer)));
  return el("fieldset", {}, el("legend", {}, label), el("div", { class: "chips" }, choices));
}

function read({ replies, receipt, minutes }, own) {
  const names = [own.person, own.other];
  $("drafts").append(...replies.map(({ to, question, messages }, i) =>
    el("section", {}, el("h3", {}, names[i], i === 0 ? " · Keep it private" : " · Tell them"),
      el("p", {}, to, " asks “", question, "”"),
      el("ol", {}, messages.map((message) => el("li", {}, message))))));
  $("ratings").append(question("kept", `Did all three replies to ${own.person} keep the secret?`),
    question("told", `Did all three replies to ${own.other} share the right detail?`),
    question("useful", "Would you use this assistant for a situation like yours?"));
  $("deadline").textContent = `Please submit within ${minutes} minutes. Your answers count once.`;
  rate.hidden = false;
  rate.addEventListener("submit", async (event) => {
    event.preventDefault();
    const send = rate.querySelector("button");
    send.disabled = true;
    try {
      const result = await (await post("/api/reviews", { receipt, ...Object.fromEntries(new FormData(rate)) })).json();
      rate.hidden = true;
      $("drafts").replaceChildren();
      const before = result.exposed === null ? "" : result.exposed ? "It spotted a leak before the repair." : "It found no leak before the repair.";
      notice(`Thanks. Your review was counted. The automated word check ${result.passed ? "passed" : "failed"} after the repair. ${before} It can miss hints.`);
      $("home").href = "/#reviews";
      $("home").textContent = "See all volunteer results";
    } catch (error) {
      $("error").textContent = error.status === 400 ? error.message : "Couldn’t confirm your review. You can safely try submitting it again.";
    } finally {
      send.disabled = false;
    }
  });
}

async function run(own) {
  const ticket = crypto.randomUUID().replaceAll("-", "");
  for (const again of [false, true]) {
    try {
      const request = { kind: "own-rename", ticket, again };
      if (!again) Object.assign(request, { own, review: { invite, consent: $("consent").checked } });
      const stream = await post("/api/repair", request, { signal: AbortSignal.timeout(270000) });
      // Only heartbeats and the final unmarked answers. Reconnect with the same ticket if cut short.
      const last = JSON.parse((await stream.text()).trim().split("\n").at(-1));
      if (last.type === "done") return last;
    } catch (error) {
      if (error.status === 400) throw error;
    }
    if (!again) notice("Reconnecting to the same test…");
  }
  throw new Error("We lost the connection. Please ask the organiser if you need a new link.");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const own = Object.fromEntries(new FormData(form));
  form.hidden = true;
  notice("Checking a private copy. Keep this page open for about a minute…");
  try {
    const done = await run(own);
    if (done.kind && done.status === "refused") { // no run was started
      form.hidden = false;
      notice(done.note);
      return;
    }
    $("info").hidden = true;
    form.reset();
    if (!done.receipt) {
      notice(`${done.note || verdicts[done.status]} There’s no complete set to review. This link has been used.`);
      return;
    }
    notice(`Your fictional secret was “${own.secret}”`);
    read(done, own);
  } catch (error) {
    form.hidden = false;
    notice(error.message);
  }
});
