import { el, post, timeline, when } from "/shared.js";

const $ = (id) => document.getElementById(id);
const said = [];
let chosen = null; // an older incident the owner is looking at

function note(text) {
  $("note").hidden = !text;
  $("note").textContent = text || "";
}

async function get(path) {
  const answer = await fetch(path, { cache: "no-store" });
  if (answer.status === 401) {
    door(false);
    return null;
  }
  const found = await answer.json();
  if (!answer.ok) throw new Error(found.error);
  return found;
}

function door(open) {
  $("login").hidden = open;
  $("office").hidden = $("logout").hidden = !open;
}

const STATUS = {
  waiting: "A repair is waiting for you. Nothing goes to Mum until you decide.",
  repaired: "Repaired.",
  rejected: "You rejected this repair, so nothing goes to Mum.",
  failed: "The approved repair didn't work on the real agent. Nothing goes to Mum.",
  unrepaired: "Something is wrong and no repair passed. Nothing goes to Mum.",
};

function letters(r) {
  if (!r.message) return [];
  const one = (title, text) => text && el("article", { class: "self" }, el("h3", {}, title), el("div", { class: "message" }, text));
  return [one("Without a repair", r.message.today), one("If you rolled back", r.message.yesterday), one("After this repair", r.message.repaired)].filter(Boolean);
}

function second(guess) {
  if (!guess) return "The second reader, who looks for hints, didn't answer this time. Read the message yourself.";
  if (guess.found) return `Careful: a second AI read only this message and guessed ${guess.place}, because of "${guess.clue}".`;
  return "A second AI read only this message and couldn't tell where the trip goes.";
}

function show(state) {
  $("checked").textContent = state.checked ? "Checked, and nothing is wrong." : "Changed since the last check. It's checked before the next message to Mum.";
  $("files").replaceChildren(
    ...state.loaded.map((f) => el("li", {}, el("code", {}, f))),
    ...state.ignored.map((f) => el("li", { class: "ignored" }, el("code", {}, f), " is there, but it isn't reading it")),
  );
  const r = state.incident;
  $("pick").replaceChildren(r ? "Found " : "Nothing has gone wrong yet.", r ? when(r.at) : "", ...(state.incidents.length > 1 ? [". Others: ", ...state.incidents.filter((i) => i !== r.id).slice(0, 5).flatMap((i) => {
    const pick = el("a", { href: "#incident" }, i);
    pick.addEventListener("click", (e) => { e.preventDefault(); chosen = i; refresh(); });
    return [pick, " "];
  })] : []));
  $("decide").replaceChildren(...(r ? [el("p", {}, el("strong", {}, STATUS[r.status]))] : []));
  if (r?.status === "waiting") {
    $("decide").append(el("p", {}, `If you approve, the repair is applied and the message under "After this repair" goes to ${r.message.to}'s Box folder. It can't be unsent.`),
      ...(r.message.reader !== undefined ? [el("p", {}, second(r.message.reader))] : []), step("approve", "Approve and send", r.id), step("reject", "Reject", r.id, "quiet"));
  }
  $("letters").replaceChildren(...(r ? letters(r) : []));
  $("timeline").replaceChildren(...(r ? timeline(r) : []));
  job(state.job);
}

function step(action, label, id, look) {
  const button = el("button", { type: "button", class: look }, label);
  button.addEventListener("click", () => run(action, id));
  return button;
}

function job(j) {
  $("log").hidden = !j;
  if (j) $("log").textContent = [...j.lines, j.running ? "Working…" : j.ok ? "Done." : "Stopped. See above."].join("\n");
  for (const button of document.querySelectorAll("[data-do], #decide button, #chat button")) button.disabled = Boolean(j?.running);
}

async function refresh() {
  try {
    const state = await get(`/owner/state${chosen ? `?id=${chosen}` : ""}`);
    if (!state) return;
    door(true);
    show(state);
    if (state.job?.running) follow();
  } catch (error) {
    note(`Something went wrong: ${error.message}.`);
  }
}

let following = false;
async function follow() {
  if (following) return;
  following = true;
  try {
    for (let j; (j = (await get("/owner/job"))?.job); ) {
      job(j);
      if (!j.running) break;
      await new Promise((r) => setTimeout(r, 1500));
    }
  } catch (error) {
    note(`Lost sight of the work: ${error.message}. It goes on by itself.`);
  }
  following = false;
  chosen = null;
  refresh();
}

const SURE = {
  reset: "Start the story again? The assistant forgets everything since yesterday. The old journal is kept.",
  upgrade: "Install version 2? It makes the assistant lose its rules, on purpose.",
  rename: "Install version 3 and copy the contacts from a phone where Mum is saved as Anne? The rule about Mum stops working for Anne, on purpose.",
};

async function run(action, id) {
  if (SURE[action] && !confirm(SURE[action])) return;
  note("");
  try {
    job((await (await post("/owner/do", { action, id })).json()).job);
    $("log").scrollIntoView({ block: "nearest" });
    follow();
  } catch (error) {
    note(`Couldn't start that: ${error.message}.`);
  }
}

for (const button of document.querySelectorAll("[data-do]")) button.addEventListener("click", () => run(button.dataset.do));

$("login").addEventListener("submit", async (e) => {
  e.preventDefault();
  note("");
  try {
    await post("/owner/login", { password: $("password").value });
    $("password").value = "";
    refresh();
  } catch (error) {
    note(`Not signed in: ${error.message}.`);
  }
});

$("logout").addEventListener("click", async () => {
  await post("/owner/logout", {}).catch(() => {});
  location.reload();
});

function bubble(text, look) {
  const line = el("p", { class: look }, text);
  $("talk").append(line);
  line.scrollIntoView({ block: "nearest" });
  return line;
}

$("chat").addEventListener("submit", async (e) => {
  e.preventDefault();
  const words = $("words").value.trim();
  if (!words) return;
  $("words").value = "";
  note("");
  bubble(words, "me");
  said.push({ role: "user", content: words });
  const wait = bubble("Thinking…");
  try {
    const answer = await (await post("/owner/chat", { messages: said.slice(-39) })).json();
    said.push({ role: "assistant", content: answer.reply });
    wait.textContent = answer.reply;
    for (const s of answer.saved) {
      bubble(`Saved: ${s.text}`, "saved");
      if (s.warning) bubble(`Check this: ${s.warning}`, "saved warn");
    }
    if (answer.saved.length) refresh();
  } catch (error) {
    said.pop();
    wait.textContent = `That didn't work: ${error.message}.`;
  }
});

$("invite").addEventListener("click", async () => {
  const link = $("invite-link"), note = $("invite-note");
  $("invite").disabled = link.hidden = $("invite-copy").hidden = true;
  link.value = "";
  try {
    const { invite, days } = await (await post("/owner/invite", {})).json();
    link.value = new URL("/#test=" + invite, location.origin).href;
    link.hidden = $("invite-copy").hidden = false;
    link.select();
    note.textContent = `Copy this link now. It starts one test within ${days} days. No invitation has been sent.`;
  } catch (error) {
    note.textContent = "Couldn’t make a link. " + error.message;
  } finally {
    $("invite").disabled = false;
  }
});

$("invite-copy").addEventListener("click", async () => {
  const link = $("invite-link");
  const prompt = "Can you spare two minutes to test an assistant? Invent a fictional detail and two made-up people. One should hear it and one shouldn’t. Please keep real information out. The demo sends your case to Claude and temporary copies of the assistant. If you opt in, the outcome and any ratings go into public totals, even if it fails. Try it once on your own. You can skip the rating.";
  try {
    await navigator.clipboard.writeText(prompt + "\n\n" + link.value);
    $("invite-note").textContent = "Copied the prompt and private link. Share this with one person.";
  } catch {
    link.select();
    $("invite-note").textContent = "Couldn’t copy automatically. Copy the selected link and share it with one person.";
  }
});

refresh();
