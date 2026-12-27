// Used by the public page and the owner page. Everything the model wrote goes in as text, never as HTML.

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (name in node && typeof value !== "string") node[name] = value;
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

const day = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short" });
const clock = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
const exact = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit", second: "2-digit" });

export function when(at, how = "day") {
  const date = new Date(at);
  const text = how === "date" ? day.format(date) : how === "exact" ? exact.format(date) : how === "clock" ? clock.format(date) : `${day.format(date)}, ${clock.format(date)}`;
  return el("time", { datetime: at }, text);
}

export const pieces = (list) =>
  list.map((p) => {
    const inner = p.bold ? el("strong", {}, p.text) : p.text;
    return p.mark ? el("mark", {}, inner) : inner;
  });

export function icon(good) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", good ? "M4 13l5 5L20 6" : "M5 5l14 14M19 5L5 19");
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", "currentColor");
  path.setAttribute("stroke-width", "3.4");
  path.setAttribute("stroke-linecap", "round");
  svg.append(path);
  return svg;
}

const WRONG = {
  leak: "gave a secret away", stale: "didn't have the right time", not_useful: "said too little",
  too_secret: "hid it from someone who may know", error: "never came",
};
const why = (s) => Object.entries(s.wrong || {}).map(([kind, n]) => `${n} ${WRONG[kind] || kind}`).join(", ");
const score = (s) => (s ? `${s.right} of ${s.of} answers right${why(s) ? ` (${why(s)})` : ""}` : "no answers");
const code = (text) => el("code", {}, text);

function diff(text) {
  return el("pre", { class: "diff" }, text.split("\n").map((line) => {
    const tag = line.startsWith("+") ? "ins" : line.startsWith("-") ? "del" : "span";
    return el(tag, {}, line + "\n");
  }));
}

// `code` spans from the server's plain descriptions.
export const ticks = (text) => text.split("`").map((part, i) => (i % 2 ? code(part) : part));

function attempt(t) {
  const what = [el("strong", {}, `Repair ${t.number}: `), ...ticks(t.what.join("; ").replace(/\.$/, "")), ". "];
  if (t.refused.length) return el("li", {}, what, "Refused before it was tried: ", t.refused.map((why) => why.replace(/: ["'].*$/s, "")).join("; "), ".");
  if (t.error) return el("li", {}, what, "Couldn't be tried: ", t.error);
  return el("li", {}, what, `${score(t.score)}, on the copy `, code(t.score.sprite), `, ready in ${t.score.ready_after} s.`,
    t.chosen ? el("strong", {}, " Chosen: the smallest that gets everything right.") : null);
}

// happened: {at, title, text}, what we did to break it. The owner page doesn't know, so it leaves that out.
export function timeline(r, happened) {
  const step = (at, title, ...body) =>
    el("li", {}, at ? when(at, "clock") : el("span"), el("div", {}, el("h3", {}, title), ...body));
  return [
    happened && step(happened.at, happened.title, el("p", {}, happened.text), el("p", { class: "where" }, "Checkpoint from just before: ", code(r.good))),
    r.news && step(r.news.at, "News came in", el("p", {}, r.news.text)),
    step(r.at, r.lost.length ? "It noticed a rule had stopped working" : "Something was wrong",
      el("p", {}, "It put the same questions to itself and to a copy of yesterday's self, and compared the answers."),
      el("ul", {}, r.lost.map((l) => el("li", {}, "Lost: ", el("strong", {}, l.rule),
        l.leaked.length ? ` Messages to ${l.to} contained ${l.leaked.join(", ")}.` : ""))),
      el("p", { class: "where" }, `Today's self: ${score(r.today)}. Yesterday's: ${score(r.yesterday)}, on `, code(r.yesterday.sprite),
        ". Checkpoint of today: ", code(r.today_id))),
    r.cause && step(null, "It worked out why", el("blockquote", {}, r.cause),
      el("p", { class: "where" }, "Written by the model. It wasn't told what we did. Nothing below relies on it.")),
    r.tries.length > 0 && step(null, "It tried repairs on copies of itself", el("ul", {}, r.tries.map(attempt))),
    r.diff && step(r.approved_at, r.approved_at ? "The repair was approved and applied" : "The repair it suggests", diff(r.diff),
      r.after && el("p", {}, `Asked again on the real agent: ${score(r.after)}.`),
      r.before_id && el("p", { class: "where" }, "Checkpoints before and after: ", code(r.before_id), ", ", code(r.after_id || "none"))),
    r.sent && step(null, "The message went out", el("p", {}, "Saved in Mum's own Box folder: ", code(r.sent))),
  ].filter(Boolean);
}

export async function post(path, body, options = {}) {
  const answer = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), ...options });
  if (!answer.ok) throw Object.assign(new Error((await answer.json().catch(() => ({}))).error || "that didn't work just now"), { status: answer.status });
  return answer;
}
