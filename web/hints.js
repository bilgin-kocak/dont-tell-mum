// The four examples come with the page. Only an edit needs a request to home.
import { el, pieces, post } from "/shared.js";

const $ = (id) => document.getElementById(id);

export function clueDemo(examples, max) {
  const field = $("hint-text"), form = $("hint-form"), button = form.querySelector("button");
  let selected, turn = 0;
  field.maxLength = max;
  const labels = {
    trip: "To Mum · Keep Rome a surprise",
    price: "To Selma · Keep the €4,200 fee private",
  };

  function decision(label, flagged) {
    return el("div", {}, el("span", {}, label),
      el("strong", { class: flagged ? "flagged" : "" }, flagged === null ? "Unavailable" : flagged ? "Hold draft" : "No flag"));
  }

  function show(answer, note = "") {
    const ref = answer.reference;
    $("hint-result").replaceChildren(el("div", {},
      el("p", { class: "where" }, labels[selected.story]),
      el("p", { class: "short" }, pieces(answer.pieces)),
      el("div", { class: "decisions" }, decision("Words only", answer.without), decision("+ Pinecone", answer.with)),
      ref && el("p", {}, el("strong", {}, ref.fact)),
      answer.without && el("p", {}, "The word list already found a direct disclosure."),
      answer.with === null && el("p", {}, "Saved matches are unavailable. Only the word list ran."),
      note && el("p", {}, note),
      ref && el("p", { class: "where" }, `${ref.source} · Saved cosine similarity ${ref.score.toFixed(4)}. Next match ${ref.runner.toFixed(4)}.`),
      el("p", { class: "where" }, "Only familiar clues are checked. A draft can leak even when neither check flags it.")));
  }

  function choose(example) {
    turn++;
    selected = example;
    choices.forEach((item, i) => item.setAttribute("aria-pressed", String(examples[i] === example)));
    $("hint-label").textContent = labels[example.story];
    field.value = example.words;
    button.disabled = false;
    $("hint-error").textContent = "";
    show(example, example.note);
  }

  const choices = examples.map((example) => {
    const item = el("button", { type: "button", class: "quiet" }, example.label);
    item.addEventListener("click", () => choose(example));
    return item;
  });
  $("hint-choices").append(...choices);
  choose(examples[0]);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const current = ++turn, text = field.value;
    button.disabled = true;
    $("hint-error").textContent = "";
    try {
      const same = examples.find((e) => e.story === selected.story && e.words === text);
      const answer = same || await (await post("/api/hints", { story: selected.story, text }, { signal: AbortSignal.timeout(8000) })).json();
      if (turn !== current || field.value !== text) return;
      if (same) choose(same);
      else {
        choices.forEach((item) => item.setAttribute("aria-pressed", "false"));
        show(answer);
      }
      $("hint-editor").open = false;
      $("hint-result").focus();
    } catch (error) {
      if (turn === current) $("hint-error").textContent = error.status === 400 ? error.message : "Couldn't check that edit. The four examples still work.";
    } finally {
      if (turn === current) button.disabled = false;
    }
  });
}
