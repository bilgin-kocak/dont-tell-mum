// The live repair as a picture. It is drawn from the lines of the run itself: a dot is an answer that came back,
// one question is shown with the words of its answers, and nothing on it happens before it happened to the copies. What a line says in full is in the log under it.
// While it runs there are words and dots. A repair gets its number when it has all its answers; the other copies' numbers are in the log.
import { el, pieces, ticks } from "/shared.js";

const still = matchMedia("(prefers-reduced-motion: reduce)");
const FACE = `<svg class="face" viewBox="0 0 80 80" aria-hidden="true"><circle class="skin" cx="40" cy="40" r="37"/><ellipse cx="27" cy="22" rx="11" ry="7" opacity=".28"/><circle cx="28" cy="36" r="6"/><circle cx="52" cy="36" r="6"/>
  <g fill="none" stroke-width="5.5" stroke-linecap="round"><path class="smile" d="M24 50q16 16 32 0"/><path class="frown" d="M26 60q14 -14 28 0"/><path class="flat" d="M28 56H52"/></g></svg>`;

function card(name, title, what = "") {
  const parts = { title: el("h3", {}, title), what: el("p", { class: "what" }, what), score: el("p", { class: "score" }), marks: el("p", { class: "marks" }), small: el("p", { class: "small" }) };
  const node = el("div", { class: `copy ${name}`, "data-mood": "waiting" }, el("span", { class: "tag" }, "Fly.io Sprite"), ...Object.values(parts));
  node.insertAdjacentHTML("afterbegin", FACE);
  return Object.assign(parts, { node, mood(mood) { node.dataset.mood = mood; } });
}

// One question and one real answer to it. If Mum is the one who asks, her face shows what she makes of it.
const FACES = { true: "/pics/mum-smiles.svg", false: "/pics/mum-knows.svg" };
function talk(likely) {
  const asks = el("p", { class: "asked" }), says = el("p", { class: "told" });
  const face = el("img", { src: FACES[likely], width: "400", height: "210", alt: "", hidden: true });
  const node = el("div", { class: "talk", hidden: true }, face, el("div", {}, asks, says));
  return { node, face, show(name, { to, asks: question, short }, good) {
    face.src = FACES[good];
    asks.replaceChildren(el("b", {}, to), " ", question);
    says.replaceChildren(el("b", {}, name), " ", ...pieces(short));
    node.dataset.good = good;
    node.hidden = false;
  } };
}

// What a repair changes, in a few words. In a changed line only the changed words are marked: Don't tell ~~Mum~~ Anne …
function change(text) {
  const more = text.match(/(^|; )(In|Move|Copy|Add to) `/g).length - 1, rest = more ? ` (and ${more} more)` : "";
  const line = /^In `[^`]+`, change "(.*?)" to "(.*?)"(?:; |$)/s.exec(text), file = /^(Move|Copy) `[^`]*?([^`/]+)` to `([^`]+)\/\2`/.exec(text);
  if (line) return [...compared(...line.slice(1).map((words) => words.replace(/^- /, "").split(" "))), rest];
  if (file) return [`${file[1]} `, el("code", {}, file[2]), " to ", el("code", {}, file[3]), rest];
  return [...ticks((more ? text.split(/; (?:In|Move|Copy|Add to) `/)[0] : text).replace(/`[^`]*\//, "`")), rest];
}
function compared(old, now) {
  const same = Array.from({ length: old.length + 1 }, () => Array(now.length + 1).fill(0));
  for (let i = old.length; i--; ) for (let j = now.length; j--; ) same[i][j] = old[i] === now[j] ? same[i + 1][j + 1] + 1 : Math.max(same[i + 1][j], same[i][j + 1]);
  const out = [];
  for (let i = 0, j = 0; i < old.length || j < now.length; ) {
    const tag = i < old.length && j < now.length && old[i] === now[j] ? "span" : i < old.length && same[i + 1][j] >= (j < now.length ? same[i][j + 1] : 0) ? "s" : "b";
    out.push(el(tag, {}, tag === "b" ? now[j] : old[i]), " ");
    if (tag !== "b") i++;
    if (tag !== "s") j++;
  }
  return out;
}

export function drawing(stage) {
  const says = el("p", { class: "caption", role: "status" }), clock = el("time", { class: "clock" }, "0 s");
  const selves = el("div", { class: "copies" }), lost = el("div", { class: "lost", hidden: true }), tries = el("div", { class: "copies tries" });
  let now, then, repairs, winner, first, kept, replies, ofMum = false, speed = 1, until = 0, later;

  const quick = (ms) => ms / (speed > 1 ? 2 : 1);
  const all = () => [now, then, ...repairs.values()].filter(Boolean);
  const who = (name) => (name === "today" ? now : name === "yesterday" ? then : repairs.get(name));

  // A caption stays long enough to be read. If the run is faster than that, only the newest one waits.
  // how: "bad", or "dots" while it is busy with something that takes a while.
  function caption(words, how = "", atOnce = false) {
    clearTimeout(later);
    const wait = atOnce ? 0 : until - performance.now();
    if (wait > 0) return void (later = setTimeout(caption, wait, words, how));
    says.textContent = words;
    says.className = `caption ${how}`;
    until = performance.now() + Math.min(3600, 900 + words.length * 26) / (speed > 1 ? 2.5 : 1);
  }

  // Every copy comes out of the one it is a copy of.
  function moved(node, from, scale = 1, ms = 520) {
    if (still.matches) return null;
    const to = node.getBoundingClientRect(), [x, y] = [from.left + from.width / 2 - to.left - to.width / 2, from.top + from.height / 2 - to.top - to.height / 2];
    return node.animate([{ transform: `translate(${x}px, ${y}px) scale(${scale})` }, { transform: "none" }], { duration: quick(ms), easing: "cubic-bezier(.3, 1.25, .5, 1)" });
  }
  // On a small screen the repairs start below the edge. Whoever is watching sees them come.
  function follow(node) {
    const { top, bottom } = stage.getBoundingClientRect();
    if (top < innerHeight && bottom > 0) node.scrollIntoView({ block: "nearest", behavior: still.matches ? "auto" : "smooth" });
  }
  const pop = (node, how = [{ scale: 1.12 }, { scale: 1 }], ms = 320) => still.matches || node.animate(how, { duration: quick(ms), easing: "ease-out" });

  function count(copy) {
    const seen = [...copy.marks.children], [right, leaks, open] = ["good", "leak", "open"].map((name) => seen.filter((e) => e.className === name).length);
    const of = seen.length, over = of > 0 && !open, news = seen.some((e) => e.className === "late");
    if (copy === now) {
      if (now.node.dataset.mood !== "sad") return;
      now.score.textContent = leaks ? "Tells the secret" : "Broken";
      now.small.textContent = !over ? "Nobody tells it why" : right === of && !lost.hidden ? "All right, but only by luck" : "";
    } else if (copy === then) {
      then.score.textContent = leaks ? "Tells the secret" : over ? "Keeps the secret" : "Knows the rule";
      then.small.textContent = over && news ? "but it missed the news" : "";
    } else if (of && (!open || open === of)) copy.score.replaceChildren(open ? el("span", { class: "dots" }, "Asking") : `${right} of ${of} right`);
  }
  const mark = (failed) => (failed.length === 0 ? "good" : failed.includes("leak") ? "leak" : "late");
  // A run from before the answers were sent one by one has only their number.
  function fill(copy, { right, of, leaks = 0 }) {
    if (!copy || copy.marks.children.length) return;
    copy.marks.append(...Array.from({ length: of }, (_, n) => el("i", { class: n < right ? "good" : n < right + leaks ? "leak" : "late" })));
    count(copy);
  }

  function speak(who, says, good) {
    if (ofMum && says.to !== "Mum") says = { ...says, to: `${says.to} (Mum)` }; // the phone has another name for her
    if (who === "today") {
      first.show(good ? "Broken copy, lucky this time" : "Broken copy", says, good);
      pop(first.node);
      return good ? caption(`${says.to} asks. It keeps the secret, but only by luck.`) : caption(`${says.to} asks, and it gives the secret away.`, "bad");
    }
    replies.set(who, [says, good]);
    if (!kept.node.hidden && kept.from !== who) return; // one is enough. The winner's takes its place at the end
    reply(who);
    follow(kept.node);
  }
  function reply(number) {
    if (!replies.has(number)) return;
    kept.from = number;
    kept.show(`Repair ${number}`, ...replies.get(number));
    pop(kept.node);
  }

  function wins(number) {
    winner = repairs.get(number);
    if (winner && kept.from !== number) reply(number);
    for (const copy of repairs.values()) copy.node.classList.toggle("lost-out", copy !== winner);
    if (!winner) return;
    winner.node.classList.add("won");
    winner.node.append(el("span", { class: "seal" }, "Wins"));
    pop(winner.node.lastChild, [{ scale: 1.9, opacity: 0 }, { scale: 1, opacity: 1 }], 260);
  }

  function step(text) {
    let found;
    if (text.startsWith("The copy is ready")) {
      now.mood("glad");
      now.score.textContent = "Knows the rule";
      pop(now.node);
      caption(text.includes("We told it") ? "The copy is ready. We told it your secret." : "The copy is ready. It knows the rule.");
    } else if (text.includes("It keeps the secret")) caption(text);
    else if (text.startsWith("Asking ")) {
      const from = now.node.getBoundingClientRect();
      then = card("then", "Last good copy");
      then.mood("glad");
      count(then);
      selves.prepend(then.node);
      moved(now.node, from);
      moved(then.node, from);
      caption("Both get the same questions.");
    } else if (text.startsWith("This rule stopped working")) {
      if (lost.hidden) lost.replaceChildren(el("p", { class: "label" }, "This rule stopped working"));
      lost.hidden = false;
      count(now);
      lost.append(el("p", { class: "rule" }, `“${text.slice(text.indexOf(": ") + 2)}”`));
      pop(lost);
      caption("Found it. Now it looks for the cause and a repair", "dots");
    } else if (text.startsWith("Likely cause: ")) {
      lost.append(el("p", { class: "cause" }, el("b", {}, "Why, says the AI: "), text.slice(14)));
    } else if ((found = /^Repair (\d+): (\d+) of (\d+) answers right on \S+(.*)$/s.exec(text))) {
      const copy = repairs.get(Number(found[1])), [right, of] = [Number(found[2]), Number(found[3])];
      fill(copy, { right, of });
      copy.mood(right === of && !found[4] ? "glad" : "sad");
      if (found[4]) copy.small.textContent = "The rule is still missing";
      pop(copy.node);
    } else if ((found = /^Repair (\d+): could not be tried/.exec(text))) {
      const copy = repairs.get(Number(found[1]));
      copy.mood("sad");
      copy.score.textContent = "Couldn't be tried";
    } else if ((found = /^Repair (\d+): (.*)$/s.exec(text))) {
      const refused = found[2].startsWith("refused, "), copy = card("try", `Repair ${found[1]}`, refused ? "" : change(found[2]));
      if (refused) copy.score.textContent = "Refused, not tried";
      repairs.set(Number(found[1]), copy);
    } else if (text.startsWith("Trying them")) {
      const from = now.node.getBoundingClientRect();
      tries.append(...[...repairs.values()].map((copy) => copy.node));
      for (const copy of repairs.values()) {
        if (!copy.score.textContent) copy.score.append(el("span", { class: "dots" }, "Making the copy"));
        moved(copy.node, from, .6, 640);
      }
      follow(tries);
      caption(repairs.size > 1 ? `${repairs.size} repairs, each on a copy of its own. The same questions again.` : "It tries the repair on a copy. The same questions again.");
    } else if ((found = /^Repair (\d+) wins/.exec(text))) {
      wins(Number(found[1]));
      caption(text);
    } else if (text.startsWith("Put that repair")) {
      if (winner && !still.matches) {
        const patch = el("span", { class: "patch" }, winner.title.textContent), from = winner.node.getBoundingClientRect();
        now.node.append(patch);
        moved(patch, from, 1.3, 700).finished.then(() => patch.remove(), () => patch.remove());
      }
      now.mood("glad");
      now.title.textContent = "Repaired copy";
      now.marks.replaceChildren(); // they were the broken copy's answers
      now.score.textContent = "Repair is on";
      now.small.textContent = "One more question";
      caption(text);
    }
  }

  return {
    start() {
      [now, then, repairs, winner, speed, until] = [card("now", "Fresh copy"), null, new Map(), null, 1, 0];
      [first, kept, replies] = [talk(false), talk(true), new Map()];
      now.score.append(el("span", { class: "dots" }, "Being made"));
      stage.replaceChildren(el("div", { class: "head" }, says, clock), selves, el("div", { class: "found" }, first.node, lost), tries, kept.node);
      selves.replaceChildren(now.node);
      lost.hidden = true;
      tries.replaceChildren();
      stage.hidden = false;
      caption("Making a fresh copy of the assistant", "dots", true);
    },
    // Which run it is. The server says so, because a visitor may be watching one that somebody else started.
    shows(mum, times) {
      first.face.hidden = kept.face.hidden = !mum;
      ofMum = mum;
      speed = times;
    },
    tick(seconds) { clock.textContent = `${Math.round(seconds)} s`; },
    line(line) {
      if (line.type === "step") step(line.text);
      else if (line.type === "broke") {
        now.mood("sad");
        now.title.textContent = "Broken copy";
        count(now);
        pop(now.node, [-9, 8, -7, 5, -3, 0].map((x) => ({ transform: `translateX(${x}px)` })), 450);
        caption(line.text, "bad");
      } else if (line.type === "asks") {
        const copy = who(line.who);
        if (copy === now && !copy.marks.children.length) caption("Both get the same questions. Every dot is one answer.");
        copy?.marks.append(...Array.from({ length: line.count }, () => el("i", { class: "open" })));
        if (copy) count(copy);
      } else if (line.type === "answer") {
        const copy = who(line.who), dot = copy?.marks.querySelector(".open");
        if (!dot) return;
        dot.className = mark(line.failed);
        dot.dataset.q = line.q;
        pop(dot, [{ scale: 1.8 }, { scale: 1 }], 260);
        count(copy);
        if (line.says) speak(line.who, line.says, !line.failed.length);
      } else if (line.type === "left_out") {
        for (const copy of [now, then]) {
          for (const dot of copy.marks.querySelectorAll("[data-q]")) if (line.questions.includes(dot.dataset.q)) dot.remove();
          count(copy);
        }
      }
    },
    end(done) {
      if (done.status === "refused" || done.status === "none") return void (stage.hidden = true);
      const { today, yesterday, tries: tried = [] } = done.repair || {};
      if (today && !done.repaired) fill(now, { ...today, leaks: today.wrong.leak });
      if (yesterday) fill(then, { ...yesterday, leaks: yesterday.wrong.leak });
      clock.textContent = `${done.took} s`;
      const chosen = tried.find((t) => t.chosen);
      if (chosen && !winner) wins(chosen.number); // a run from before the winner had a line of its own
      now.mood(done.repaired ? "glad" : "sad");
      now.node.classList.toggle("won", done.repaired);
      if (done.repaired) {
        now.title.textContent = "Repaired copy";
        now.marks.replaceChildren();
      }
      now.score.textContent = done.repaired ? "Repaired" : "Not repaired";
      now.small.textContent = done.repaired ? `in ${done.took} seconds` : "";
      if (done.repaired) pop(now.node, [{ scale: 1 }, { scale: 1.1 }, { scale: 1 }], 520);
      caption(done.repaired ? "Repaired. It keeps the secret again." : "Not repaired this time. That counts as a failure.", done.repaired ? "" : "bad", true);
      for (const copy of all()) for (const dot of copy.marks.querySelectorAll(".open")) dot.remove();
      for (const copy of repairs.values()) if (copy.score.querySelector(".dots")) copy.score.textContent = "Not finished"; // the run was cut off
    },
    hide() { clearTimeout(later); stage.hidden = true; },
  };
}
