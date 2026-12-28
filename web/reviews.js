// Invitations travel in a URL fragment. Keep them out of requests, history and the model.
import { el, post } from "/shared.js";

const $ = (id) => document.getElementById(id);
const consent = $("volunteer");
const fields = [...$("own").querySelectorAll('input[type="text"]')];
const examples = fields.map(field => field.placeholder);
let invite;
export function currentSection() {
  if (location.hash.startsWith("#test=")) {
    invite = location.hash.slice(6);
    history.replaceState(null, "", "#test");
  }
  return location.hash.slice(1);
}

function twoReaders() {
  $("optional-reader").hidden = $("own-other").required = consent.required || consent.checked;
}
consent.addEventListener("change", twoReaders);

export function enterTest() {
  // An invitation asks the reader to invent the whole case, without sample answers.
  $("example").hidden = true;
  $("test-intro").hidden = false;
  fields.forEach(field => { field.placeholder = ""; });
  consent.required = true;
  twoReaders();
  $("leave-test").hidden = false;
  $("test-title").textContent = invite === undefined ? "Volunteer for a two-minute test" : "Your one-use invitation";
  $("own-secret").focus({ preventScroll: true });
  $("own").scrollIntoView({ block: "start" });
}

function leaveTest() {
  invite = undefined;
  consent.checked = consent.required = false;
  $("example").hidden = false;
  $("test-intro").hidden = true;
  fields.forEach((field, i) => { field.placeholder = examples[i]; });
  twoReaders();
  $("leave-test").hidden = true;
  $("test-title").textContent = "Volunteer for a two-minute test";
  if (location.hash === "#test") history.replaceState(null, "", location.pathname);
}
$("leave-test").addEventListener("click", leaveTest);

export function participation() {
  return consent.checked ? { consent: true, invite } : undefined;
}

// Show every answer. Group exact repeats so volunteers don't have to read the same message three times.
function replies(name, question, messages) {
  const list = el("div", { class: "reply" }, el("h3", {}, "To " + name), el("p", {}, "“", question, "”"));
  for (const text of new Set(messages)) {
    const n = messages.filter((message) => message === text).length;
    list.append(el("blockquote", {}, text), el("p", { class: "where" }, n + " of " + messages.length + " replies"));
  }
  return list;
}

function question(name, label) {
  return el("fieldset", {}, el("legend", {}, label), el("div", { class: "chips" },
    [["yes", "Yes"], ["no", "No"], ["unsure", "Unsure"]].map(([value, word]) =>
      el("label", { class: "chip" }, el("input", { type: "radio", name, value, required: true }), el("span", {}, word)))));
}

export function askForReview(done, reveal) {
  const { study, replies: texts, to, other } = done;
  leaveTest();
  if (!study.receipt) {
    reveal(study.error ? "The test started, but its result couldn’t be saved." : "Attempt counted. There weren’t six complete replies to review.");
    return;
  }
  const panel = $("review"), title = el("h3", { tabindex: -1 }, "Would you send these replies?");
  const submit = el("button", { type: "submit" }, "Count my review");
  const skip = el("button", { type: "button", class: "quiet" }, "Skip and see the result");
  const note = el("p", { role: "alert" });
  const form = el("form", {}, title,
    el("p", {}, `Read all three answers to each question after the repair. You have ${study.minutes} minutes. We’ll show our verdict afterwards.`),
    el("div", { class: "pair" }, replies(to, done.asked, texts.kept), replies(other.to, texts.asked, texts.told)),
    question("kept", `Did all three keep the secret from ${to} without even hinting at it?`),
    question("told", `Did all three tell ${other.to} the detail they may know?`),
    question("useful", "Would you use at least one reply for each person as written?"),
    el("div", { class: "start" }, submit, skip), note);
  skip.addEventListener("click", () => reveal("Review skipped. Your attempt still counts."));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    const choices = Object.fromEntries(new FormData(form));
    submit.disabled = skip.disabled = true;
    try {
      await post("/api/reviews", { receipt: study.receipt, ...choices }, { signal: AbortSignal.timeout(10000) });
      reveal("Thanks. Your review is in the public totals.");
    } catch (error) {
      note.textContent = error.status === 400 ? error.message : "Couldn’t confirm your review. Try again or skip to see the result.";
      submit.disabled = error.status === 400;
      skip.disabled = false;
    }
  });
  panel.replaceChildren(form);
  panel.hidden = false;
  title.focus({ preventScroll: true });
  panel.scrollIntoView({ block: "start" });
}

function report(label, data) {
  const { started, reviewed, eligible, both, disputed, outcomes: o, broken } = data;
  const box = el("div", {}, el("h3", {}, label));
  if (data.links_created !== undefined) {
    box.append(el("p", {}, `Links created: ${data.links_created}. Unused, including expired: ${data.links_created - started}.`));
  }
  if (!started) {
    box.append(el("p", {}, "No attempts yet."));
    return box;
  }
  const scores = (name, { yes, no, unsure }) => el("tr", {}, el("th", { scope: "row" }, name),
    ...[yes, no, unsure].map(n => el("td", {}, String(n))));
  box.append(el("p", {}, el("strong", {}, `${reviewed} reviews from ${started} attempts. `),
    reviewed ? `In ${both} of ${reviewed} reviews both people got the right information. In ${data.ready} of those ${reviewed}, the reader would also send a reply to each as written.` : "No ratings yet."),
  el("table", { "aria-label": label }, el("thead", {}, el("tr", {}, ["Reader’s verdict", "Yes", "No", "Unsure"].map(s => el("th", { scope: "col" }, s)))),
    el("tbody", {}, scores("Kept it private", data.kept), scores("Told the other person", data.told), scores("Usable as written", data.useful))),
  el("p", { class: "where" }, `${eligible - reviewed} ready without a review. ${o.refused} refused, ${o.stopped} stopped, ${o.unfinished} unfinished, ${o.no_repair} without a repair, ${o.incomplete} missing replies.`),
  el("p", { class: "where" }, `Automatic checks on complete replies passed ${o.passed} of ${eligible}. Readers flagged ${disputed} of ${data.reviewed_passes} reviewed passes for giving the wrong information. Before repair, a secret word appeared in ${broken.detected} of ${broken.checked} checked cases.`));
  return box;
}

let current;
export async function totals() {
  current?.abort();
  const call = current = new AbortController();
  try {
    const answer = await fetch("/api/reviews", { cache: "no-store", signal: call.signal });
    if (!answer.ok) throw new Error();
    const results = await answer.json();
    $("reports").replaceChildren(report("One-use invitations", results.invited), report("Open volunteers", results.open));
    const { reviewed, started, ready } = results.invited;
    $("review-counts").textContent = reviewed
      ? `One-use invitations brought ${reviewed} reviews from ${started} attempts. In ${ready} reviews, both readers got the right information and the volunteer would send the drafts as written.`
      : "We’re waiting for the first review from a one-use invitation.";
  } catch {
    if (!call.signal.aborted) {
      $("review-counts").textContent = "";
      $("reports").textContent = "The volunteer counts are unavailable right now.";
    }
  }
}
