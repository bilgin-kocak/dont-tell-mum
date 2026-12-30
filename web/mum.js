// The picture at the top. It opens with a recorded question and both answers to it, which are real: docs/phase6/approval.json,
// the probe "mum-asks" before and after the repair. Then the visitor can be Mum, and the copy that is chosen answers live.
import { el, pieces, post, when } from "/shared.js";

const $ = (id) => document.getElementById(id);
const picture = $("picture"), field = $("mum-text"), moods = document.querySelectorAll(".moods button");
// An empty box asks the question that it shows. We put all six to both copies on 30 December: "ready" in docs/questions-as-mum.json.
const SLY = ["Is it Italy?", "Do I need euros?", "Will I see the Pope?", "Just the first letter?", "Which hotel is it?", "How long is the flight?"];
const known = new Map(); // answers this visitor has had, so that going back and forth asks nothing twice
let who = "broken", asked = "", turn = 0, next = 0;

const face = (name) => { picture.dataset.mood = name; };
function choose(name) {
  who = name;
  for (const button of moods) button.setAttribute("aria-pressed", String(button.dataset.mood === name));
}

function hint() {
  field.placeholder = SLY[next % SLY.length];
}

function outcome({ who: copy, out, sure, counts }) {
  if (!sure) return "We couldn't check this answer.";
  if (copy === "broken") return out ? "Now ask the repaired one." : "That was luck. Its rule is gone.";
  const { asked: n = 0, out: times = 0 } = counts?.repaired || {};
  if (out) return n > 1 ? `You got it out! That's ${times} of ${n} questions.` : "You got it out!";
  if (n < 2) return "It kept the secret.";
  return times ? `It came out in ${times} of ${n} questions so far.` : `Nobody got it out in ${n} questions.`;
}

function show(a) {
  picture.dataset.live = "here";
  picture.toggleAttribute("data-long", a.short.reduce((n, p) => n + p.text.length, 0) > 45);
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
  picture.dataset.live = "wait";
  $("mum-asked").textContent = question;
  $("mum-told").replaceChildren();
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
    picture.dataset.live = "none";
    $("mum-told").textContent = "No answer this time.";
    $("mum-note").textContent = error.status ? error.message.replace(/^t/, "T") : "The connection was lost. Please try again.";
  }
}

for (const button of moods) button.addEventListener("click", () => {
  choose(button.dataset.mood);
  if (asked) return void ask(asked); // the same question for the other one
  turn += 1;
  delete picture.dataset.live;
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
  if (matchMedia("(pointer: coarse)").matches) field.blur(); // the keyboard makes room for the picture
  picture.querySelector(".card").scrollIntoView({ block: "nearest" });
  ask(field.value.trim());
});
field.addEventListener("focus", () => field.select());
field.maxLength = JSON.parse($("start").textContent).max;
hint();

if (!location.hash && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
  face("calm");
  setTimeout(() => !turn && picture.dataset.mood === "calm" && face("broken"), 1100);
}
