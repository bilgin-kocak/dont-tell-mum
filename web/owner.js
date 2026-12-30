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
    refreshCounts();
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

refresh();

// --- a private link for somebody who tests it (see review.js)

// Refresh without losing the one visible link. Counts can be unavailable independently of the office.
let latestCounts = 0;
async function refreshCounts() {
  const request = ++latestCounts;
  $("invite-refresh").disabled = true;
  try {
    const totals = await get("/api/reviews");
    if (request !== latestCounts) return;
    const item = (label, n) => el("span", {}, label, " ", el("strong", {}, n));
    for (const [id, counts] of [["invite", totals], ["pair", totals.comparisons]]) {
      $(id + "-counts").replaceChildren(item("Links created", counts.invitations), item("Tests started", counts.started), item("Reviews received", counts.reviewed));
      $(id + "-results").hidden = !counts.started;
    }
  } catch {
    if (request !== latestCounts) return;
    for (const id of ["invite", "pair"]) {
      $(id + "-counts").textContent = "Review counts are unavailable. Try refreshing them in a minute.";
      $(id + "-results").hidden = true;
    }
  } finally {
    if (request === latestCounts) $("invite-refresh").disabled = false;
  }
}
$("invite-refresh").addEventListener("click", refreshCounts);

const link = $("invite-link");
async function inviteReader(paired) {
  $("invite").disabled = $("invite-pair").disabled = true;
  link.hidden = $("invite-copy").hidden = true;
  $("invite-note").textContent = "";
  try {
    const { invite } = await (await post("/owner/invite", { paired })).json();
    link.value = `${location.origin}/review#${paired ? "pair-" : ""}${invite}`;
    link.hidden = $("invite-copy").hidden = false;
    $("invite-note").textContent = (paired ? "Blind comparison. " : "Six replies. ") + "Send this one before you make another. It isn't shown again.";
    $("invite-copy").focus();
    refreshCounts();
  } catch (error) {
    if (error.status === 401) door(false);
    note(error.message);
  } finally {
    $("invite").disabled = $("invite-pair").disabled = false;
  }
}
$("invite").addEventListener("click", () => inviteReader(false));
$("invite-pair").addEventListener("click", () => inviteReader(true));
$("invite-copy").addEventListener("click", async () => {
  try {
    const request = link.value.includes("#pair-")
      ? "Would you compare two sets of AI replies? This takes about five minutes. Please take part only if you don't know the team personally and haven't tested this before. Invent a situation yourself. We publish anonymous counts, including disagreements."
      : "Could you test something for me? Make up a secret, then read six replies by an AI assistant and answer three questions. It takes about three minutes.";
    await navigator.clipboard.writeText(`${request} Please use made-up details only. The link works once and is only for you. ${link.value}`);
    $("invite-note").textContent = "Copied. Send it to one person.";
  } catch {
    link.select();
    $("invite-note").textContent = "Copy the link above and send it to one person.";
  }
});
