// Separate from the live demo. No form submission, storage, model, or network calls.
"use strict";

const $ = (id) => document.getElementById(id);
const samples = {
  client: ["Selma", "Marco", "Let’s meet at the bookshop on Thursday at 11:30.\nThe website quote comes to €4,200.\nCan you bring the cover designs?", "4,200", "11:30"],
  trip: ["Mum", "Dad", "The driver will pick us up at 09:30 on Saturday.\nWe’re going to Rome for the weekend!\nBring a light jacket and comfortable shoes.", "Rome", "09:30"],
  gift: ["Jo", "Alex", "See you at the café at six on Friday.\nThe pottery class is our gift for Jo.\nPlease put €15 in the envelope.\nI’ll save us a table by the window.", "pottery class\n15", "Friday"],
};
const fields = ["limited", "full", "note-text", "terms", "must"];
const note = $("note-text"), terms = $("terms");
const segmenter = typeof Intl.Segmenter === "function" ? new Intl.Segmenter("en", { granularity: "sentence" }) : null;
const fold = (s) => s.normalize("NFKD").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
const lines = (s) => s.split(/\r?\n/).map(x => x.trim()).filter(Boolean);
let dirty = false;

function prepare(first, second, text, rules, must) {
  const names = [first, second].map(fold);
  if (names.some(name => !name)) return "Add the names of both people.";
  if (names[0] === names[1]) return "Use different names so you can tell the drafts apart.";
  if (!text) return "Write your note with one idea per sentence.";
  const privateWords = lines(rules).map(fold);
  if (!privateWords.length || privateWords.includes("")) return "Choose a word, amount or phrase to keep private.";
  const matches = (s) => {
    const simple = fold(s);
    return privateWords.some(word => simple.includes(word));
  };
  const parts = lines(text).flatMap(line => segmenter
    ? Array.from(segmenter.segment(line), p => p.segment.trim()) : [line]);
  const normalized = parts.map(fold);
  if (privateWords.some(word => !normalized.some(part => part.includes(word)))) {
    return "A private detail doesn’t match any sentence. Check the spelling or select the exact text in your note.";
  }
  const shared = parts.filter(part => !matches(part));
  if (!shared.length) return "Nothing left to share. Put the private detail on a separate line from the update.";
  // A more conservative check for required facts. For example, 19:30 must not stand in for 9:30.
  const words = (s) => " " + s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim() + " ";
  if (lines(must).some(term => !fold(term) || !shared.some(part => words(part).includes(words(term))))) {
    return "A detail under “Include in both” is missing. Check the note or move that detail into a shared sentence.";
  }
  const limited = "Hi " + first + ",\n" + shared.join(" ");
  // Recheck the final string. Joining fragments or adding a greeting can create a new match.
  if (matches(limited)) return "The first message still matches a private detail. Check the name and wording.";
  return { limited, parts, matches, hidden: parts.length - shared.length };
}

function refresh(example) {
  const [first, second, text, rules, must] = fields.map(id => $(id).value.trim());
  const result = prepare(first, second, text, rules, must);
  const blocked = typeof result === "string";
  for (const id of Object.keys(samples)) $(id).setAttribute("aria-pressed", String(example === id));
  $("check").textContent = blocked ? result : "";
  $("left-out").textContent = blocked ? "" : result.hidden + (result.hidden === 1 ? " sentence" : " sentences") + " left out";
  for (const [side, name] of [["limited", first], ["full", second]]) {
    $(side + "-title").textContent = name ? "To " + name : side === "limited" ? "First message" : "Second message";
    $(side + "-status").textContent = "";
    $(side + "-text").textContent = blocked ? "Waiting for your note and details." : "";
    const button = $("copy-" + side);
    button.disabled = blocked;
    button.textContent = !blocked ? "Copy for " + name : side === "limited" ? "Copy message" : "Copy full message";
  }
  if (blocked) return;
  $("limited-text").textContent = result.limited;
  const full = $("full-text");
  full.append("Hi " + second + ",\n");
  result.parts.forEach((part, i) => {
    if (i) full.append(" ");
    if (!result.matches(part)) return full.append(part);
    const marked = document.createElement("mark");
    marked.textContent = part;
    full.append(marked);
  });
}

function start(example) {
  if (dirty && !confirm("Replace the note and both names?")) return;
  fields.forEach((id, i) => { $(id).value = samples[example]?.[i] || ""; });
  dirty = false;
  $("protect").disabled = true;
  refresh(example);
  if (!example) $("limited").focus();
}

async function copy(side) {
  const message = $(side + "-text"), status = $(side + "-status");
  const text = message.textContent;
  if ($("copy-" + side).disabled) return;
  for (const key of ["full", "limited"]) $(key + "-status").textContent = "";
  try {
    await navigator.clipboard.writeText(text);
    if (message.textContent === text) status.textContent = "Copied. Check who you paste it to.";
  } catch {
    if (message.textContent !== text) return;
    const range = document.createRange();
    range.selectNodeContents(message);
    const selection = getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    status.textContent = "Copy the selected message manually.";
  }
}

function edit() {
  dirty = true;
  refresh();
}
for (const key of Object.keys(samples)) $(key).addEventListener("click", () => start(key));
for (const id of fields) $(id).addEventListener("input", edit);
for (const side of ["limited", "full"]) $("copy-" + side).addEventListener("click", () => copy(side));
$("clear").addEventListener("click", () => start());
const selected = () => note.value.slice(note.selectionStart, note.selectionEnd).trim();
note.addEventListener("select", () => { $("protect").disabled = !selected(); });
note.addEventListener("input", () => { $("protect").disabled = true; });
$("protect").addEventListener("click", () => {
  if (!selected()) return;
  const next = [...new Set([...lines(terms.value), ...lines(selected())])].join("\n");
  if (next.length > terms.maxLength) {
    $("check").textContent = "Selection too long. Choose a shorter detail.";
    $("copy-limited").disabled = $("copy-full").disabled = true;
    return;
  }
  terms.value = next;
  $("protect").disabled = true;
  edit();
});
start(location.hash === "#trip" ? "trip" : "client");
