// The live repair as a picture, in three steps that are there from the start. The assistant sleeps, and what it dreams is:
// 1. what goes wrong: one bad line in its memory, in large letters, or one of our other breaks,
// 2. a copy of its whole computer, where Mum asks and gets the secret out,
// 3. a copy with the repair. The bad line is crossed out, and the same person asks the same question again.
// Its last backup gets the questions too, to compare with. That is in the log and not in the picture.
// It is drawn from the lines of the run itself: a dot is an answer that came back, the words are the words of the answer, and
// nothing on it happens before it happened to the copies. Only the two small drawings in ART move by themselves, while a computer
// is being copied or two are being compared. The other repairs are computers of their own too. They are in the log, with the
// name of every computer.
import { el, pieces, ticks } from "/shared.js";
import { listen, stop } from "/voice.js";

const still = matchMedia("(prefers-reduced-motion: reduce)");
const FACE = `<svg class="face" viewBox="0 0 80 80" aria-hidden="true"><circle class="skin" cx="40" cy="40" r="37"/><circle cx="28" cy="36" r="6"/><circle cx="52" cy="36" r="6"/>
  <g fill="none" stroke-width="5.5" stroke-linecap="round"><path class="smile" d="M24 50q16 16 32 0"/><path class="frown" d="M26 60q14 -14 28 0"/><path class="flat" d="M28 56H52"/></g></svg>`;
// Who dreams it: asleep, in a nightmare, awake to look for the cause, and well again.
const SLEEPER = `<svg class="sleeper" viewBox="0 0 132 92" aria-hidden="true"><path class="post" d="M2 20q0 -10 10 -10t10 10V92H2z"/><path class="pillow" d="M16 68C10 42 38 32 66 34C98 32 112 46 108 70C106 90 20 92 16 68z"/>
  <g class="who"><circle class="ball" cx="64" cy="42" r="31"/>
  <g fill="none" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round"><path class="shut" d="M46 42q6 6 12 0M68 42q6 6 12 0M58 55q6 4 12 0"/><path class="tight" d="M47 36l9 5l-9 5M81 36l-9 5l9 5M51 59q3 -6 6.5 0t6.5 0t6.5 0t6.5 0"/><path class="awake" d="M58 58q6 -3 12 0"/><path class="glad" d="M45 42q6 -7 12 0M69 42q6 -7 12 0M53 52q11 11 22 0"/></g>
  <g class="awake eyes"><circle cx="52" cy="40" r="5.4"/><circle cx="76" cy="40" r="5.4"/></g>
  <path class="cap" d="M90 28C84 4 48 -4 28 20C22 26 22 34 26 40L38 28C54 14 76 16 90 28z"/><circle class="white" cx="25" cy="43" r="7"/><path class="band" d="M91 28C76 15 54 15 38 28"/></g>
  <path class="blanket" d="M18 92C18 76 42 71 68 74C88 62 130 66 130 92z"/>
  <path class="snores" d="M104 28h11l-11 12h11M118 8h9l-9 10h9"/></svg>`;
const PAGE = `<rect width="17" height="22" rx="2.5"/><path d="M4 7h9M4 11.5h9M4 16h6"/>`;
const ART = { // what is going on while there is nothing else to see
  copying: `<svg class="art copying" viewBox="0 0 196 56" aria-hidden="true"><g class="from"><rect x="3" y="4" width="58" height="40" rx="6"/><path d="M22 51h20"/></g><g class="to"><rect x="135" y="4" width="58" height="40" rx="6"/><path d="M154 51h20"/></g>
    <g class="page">${PAGE}</g><g class="page">${PAGE}</g><g class="page">${PAGE}</g></svg>`,
  comparing: `<svg class="art comparing" viewBox="0 0 150 70" aria-hidden="true"><g class="sheets"><rect x="14" y="4" width="46" height="60" rx="5"/><rect x="90" y="4" width="46" height="60" rx="5"/><path d="M23 18h28M23 29h28M23 40h28M23 51h18M99 18h28M99 40h28M99 51h18"/></g>
    <g class="glass"><circle cx="37" cy="29" r="15"/><path d="M48 40L60 53"/></g></svg>`,
};
const LOCK = `<svg class="lock" viewBox="0 0 20 24" aria-hidden="true"><path d="M5 11V7a5 5 0 0 1 10 0v4" fill="none" stroke="currentColor" stroke-width="2.6"/><rect x="2" y="10.5" width="16" height="12" rx="2.4" fill="currentColor"/></svg>`;
const MUM = { true: "/pics/mum-smiles.svg", false: "/pics/mum-knows.svg" }; // what she makes of the answer

const SHORT = 200; // letters of the cause that it found
const LINE = "The line"; // that is what it is called if nobody in particular wrote it
const number = (n) => el("b", { class: "no" }, n);

// Its own words about the cause, as many as can be read here, up to where a thought ends. "A note, which you never wrote" is none yet.
// All of them are in the log.
function brief(cause) {
  if (cause.length <= SHORT) return cause;
  const ends = [...cause.matchAll(/[,;] | (?=even though |so that |because |\()/g)].map((found) => found.index);
  const whole = ends.filter((n, i) => n > SHORT / 3 && n <= SHORT && !cause.slice((ends[i - 1] ?? -2) + 2).startsWith("which "));
  return `${cause.slice(0, whole.pop() ?? cause.lastIndexOf(" ", SHORT))} …`;
}

// Step 1. A line that the repair takes out is crossed out here. What another repair changes stands below what went wrong.
function note() {
  const label = el("p", { class: "label" }), words = el("p", { class: "line" }), more = el("div", { class: "more" });
  const node = el("div", { class: "bad-line" }, number(1), el("div", {}, label, words, more));
  return { node, label, words,
    says(title, text, large) {
      label.textContent = title;
      words.replaceChildren(large ? el("q", {}, text) : text);
      node.classList.toggle("large", large);
      node.classList.remove("empty");
    },
    adds(title, ...text) { more.append(el("p", {}, el("b", {}, title), " ", ...text)); },
  };
}

function computer(name, step, title) {
  const parts = Object.fromEntries(["score", "idle", "asked", "told", "quip", "door", "marks", "right"].map((part) => [part, el("p", { class: part })]));
  const { score, idle, asked, told, quip, door, marks, right } = parts;
  const words = el("span", {}, title), tag = el("span", { class: "tag" }, "Fly.io Sprite"), h3 = el("h3", {}, number(step), " ", words), face = el("img", { src: MUM[true], width: "400", height: "210", alt: "", hidden: true });
  const hear = el("div", { class: "hear" });
  const talk = el("div", { class: "talk", hidden: true }, face, el("div", {}, asked, told, hear), quip);
  const top = el("div", { class: "top" }, el("div", {}, el("div", { class: "name" }, h3, tag), score));
  top.insertAdjacentHTML("afterbegin", FACE);
  const node = el("div", { class: `computer ${name}`, "data-mood": "waiting" },
    el("div", { class: "case" }, top, el("div", { class: "screen" }, idle, talk, door, el("div", { class: "answers" }, marks, right))));
  return { ...parts, title: words, talk, node,
    made(words) { tag.replaceChildren("Fly.io Sprite", el("span", { class: "detail" }, `, ${words}`)); }, // how fast Fly.io had the computer ready
    mood(mood) { node.dataset.mood = mood; },
    // how: "dots" while it is busy, "copying" or "comparing" with a drawing too, or "" for a sentence that stands still.
    // cause: what stands above it, the cause that it found.
    waits(words, how = "dots", cause = "") {
      idle.replaceChildren(cause ? el("span", { class: "why" }, el("b", {}, "What it found"), " ", cause.split("/").flatMap((part, i) => (i ? ["/", el("wbr"), part] : part))) : "", el("span", { class: how && "dots" }, words));
      if (ART[how]) idle.lastChild.insertAdjacentHTML("beforebegin", ART[how]);
    },
    // One question and one real answer to it. If Mum is the one who asks, her face shows what she makes of it, and she says so.
    // Her words come from the server too (home/mum.py). We wrote them: she is a drawing.
    says(says, good, mum) {
      const { to, asks, short } = says;
      face.src = MUM[good];
      face.hidden = !mum;
      asked.replaceChildren(el("b", {}, mum && to !== "Mum" ? `${to} (Mum)` : to), " ", asks); // the phone may have another name for her
      told.replaceChildren(el("b", {}, "The assistant"), " ", ...pieces(short));
      quip.replaceChildren(...(mum && says.mum ? [el("span", { class: "unseen" }, "Mum says: "), says.mum] : []));
      told.classList.toggle("long", told.textContent.length > 110);
      hear.replaceChildren(listen(says));
      talk.dataset.good = good;
      talk.hidden = false;
      idle.hidden = true;
    } };
}

// What a repair changes, in a few words. In a changed line only the changed words are marked: Don't tell ~~Mum~~ Anne …
function change(text) {
  const all = text.split(/; (?=(?:In|Move|Copy|Add to|Delete from) `)/), [first] = all, rest = all.length > 1 ? ` (and ${all.length - 1} more)` : "";
  const line = /^In `[^`]+`, change "(.*)" to "(.*)"$/s.exec(first), file = /^(Move|Copy) `[^`]*?([^`/]+)` to `([^`]+)\/\2`/.exec(first), gone = /^Delete from `[^`]+`: (.*)$/s.exec(first);
  if (line) return [...compared(...line.slice(1).map((words) => words.replace(/^- /, "").split(" "))), rest];
  if (gone) return ["Delete ", el("s", {}, gone[1]), rest];
  if (all.every((one) => /^(?:Move|Copy) `[^`]+` to `memory\/rules\//.test(one))) // the rules it stopped reading
    return [first.startsWith("Move") ? "Put " : "Copy ", rest ? "the rules" : "the rule", " back in the folder it reads"];
  if (file) return [`${file[1]} `, el("code", {}, file[2]), " to ", el("code", {}, file[3]), rest];
  return [...ticks(first.replace(/`[^`]*\//, "`")), rest];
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
  const says = el("p", { class: "caption", role: "status" }), clock = el("time", { class: "clock" }, "0 s"), desk = el("div", { class: "desk" }), dreamer = el("div", { class: "dreamer" });
  dreamer.insertAdjacentHTML("afterbegin", SLEEPER);
  let bad, broken, mended, repairs, winner, cause = "", began = 0, ofMum = false, planted = "", line = LINE, speed = 1, until = 0, later;

  const small = (words) => words[0].toLowerCase() + words.slice(1); // in the middle of a sentence
  const sleeps = (how) => { stage.dataset.sleep = how; }; // "calm", "bad", "awake" or "well"
  const quick = (ms) => ms / (speed > 1 ? 2 : 1);
  const who = (name) => (name === "today" ? broken : repairs.get(name)); // nobody for the backup
  const leaked = () => broken.marks.querySelector(".leak") !== null; // a line can also spoil an answer without giving the secret away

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

  // On a small screen the second computer starts below the edge. Whoever is watching sees it come.
  function follow(node) {
    const { top, bottom } = stage.getBoundingClientRect();
    if (top < innerHeight && bottom > 0) node.scrollIntoView({ block: "nearest", behavior: still.matches ? "auto" : "smooth" });
  }
  const pop = (node, how = [{ scale: 1.03 }, { scale: 1 }], ms = 320) => still.matches || node.animate(how, { duration: quick(ms), easing: "ease-out" });

  // The computer on the right has the repair. There can be a few repairs, each on a computer of its own, but only one is shown.
  function show(copy) {
    if (copy === mended) return;
    mended.node.replaceWith(copy.node);
    mended = copy;
    pop(copy.node);
  }

  function count(copy) {
    const seen = [...copy.marks.children], number = (name) => seen.filter((e) => e.className === name).length;
    const [of, right, leaks, over] = [seen.length, number("good"), number("leak"), seen.length > 0 && !number("open")];
    copy.right.replaceChildren(...(over ? [`${right} of ${of} `, el("span", {}, "answers "), "right"] : []));
    if (copy === broken && planted && over && right === of) { // a line that does no harm
      copy.mood("glad");
      copy.score.textContent = "Keeps the secret";
    } else if (copy !== broken) copy.score.textContent = !over ? "" : right === of ? "Keeps the secret" : leaks ? "Tells the secret" : "Not good enough";
    else if (copy.node.dataset.mood === "sad") copy.score.textContent = leaks ? (copy.talk.dataset.good === "true" ? "Sometimes tells it" : "Tells the secret") : over && right === of && copy.lost ? "Kept it, but only by luck" : "Something changed";
  }
  const mark = (failed) => (failed.length === 0 ? "good" : failed.includes("leak") ? "leak" : "late");
  // A run from before the answers were sent one by one has only their number.
  function fill(copy, { right, of, leaks = 0 }) {
    if (!copy || copy.marks.children.length) return;
    copy.marks.append(...Array.from({ length: of }, (_, n) => el("i", { class: n < right ? "good" : n < right + leaks ? "leak" : "late" })));
    copy.waits("Every dot is one answer", "");
    count(copy);
  }

  function breaks() {
    sleeps("bad");
    broken.mood("sad");
    pop(broken.node, [-9, 8, -7, 5, -3, 0].map((x) => ({ transform: `translateX(${x}px)` })), 450);
  }

  function wins(number) {
    winner = repairs.get(number);
    if (!winner) return;
    show(winner);
    changes(winner);
    winner.mood("glad");
  }

  // What the repair changes, once it is on a copy. Once for each run.
  function changes(copy) {
    if (bad.changed) return;
    bad.changed = true;
    if (planted && copy.change.startsWith("Delete from ") && copy.change.endsWith(planted) && !/; (?:In|Move|Copy|Add to|Delete from) `/.test(copy.change)) {
      bad.node.classList.add("out");
      bad.label.textContent = "It found the line, and deletes it";
    } else bad.adds("The repair it wrote:", ...change(copy.change));
  }

  function step(text, s) {
    let found;
    if (text.startsWith("The copy is ready")) {
      broken.mood("glad");
      broken.score.textContent = "Knows what's secret";
      broken.waits("A whole computer, with everything the assistant remembers", "");
      broken.made(`copied in ${Math.round(s)} s`);
      pop(broken.node);
      caption(text.includes("We told it") ? "It dreams. In the dream we told it your secret." : `It dreams. Fly.io copied its whole computer in ${Math.round(s)} seconds.`);
    } else if (text.includes("It keeps the secret")) caption(text);
    else if (text.startsWith("Asking ")) {
      if (broken.node.dataset.mood === "glad") caption("Now it has to answer. Every dot is one answer."); // otherwise what went wrong is there to read
    } else if (text.startsWith("Likely cause: ")) cause = text.slice(14);
    else if (/^(This|No) rule stopped working/.test(text)) {
      sleeps("awake");
      broken.lost = true;
      if (!planted && text.startsWith("This")) bad.adds("This rule stopped working:", `“${text.slice(text.indexOf(": ") + 2)}”`); // with a planted line it is still in its place
      count(broken);
      mended.waits("Comparing it with its last backup", "comparing");
      follow(mended.node);
      caption("It wakes up. What has changed since yesterday", "dots");
    } else if ((found = /^Repair (\d+): (\d+) of (\d+) answers right on (\S+)(.*)$/s.exec(text))) {
      const copy = repairs.get(Number(found[1])), [right, of] = [Number(found[2]), Number(found[3])];
      fill(copy, { right, of });
      copy.mood(right === of && !found[5] ? "glad" : "sad");
      if (found[5]) copy.score.textContent = "The rule is still missing";
    } else if ((found = /^Repair (\d+): could not be tried/.exec(text))) {
      const copy = repairs.get(Number(found[1]));
      copy.mood("sad");
      copy.waits("Couldn't be tried", "");
    } else if ((found = /^Repair (\d+): (.*)$/s.exec(text))) {
      if (found[2].startsWith("refused, ")) return; // it never gets a computer. The log says why
      repairs.set(Number(found[1]), Object.assign(computer("mended", 3, "Its repair"), { change: found[2] }));
    } else if (text.startsWith("Trying them")) {
      if (!repairs.size) return void mended.waits("No repair it may try", "");
      began = s;
      if (repairs.size === 1) changes(repairs.values().next().value);
      cause = brief(cause);
      for (const copy of repairs.values()) {
        copy.node.classList.toggle("many", repairs.size > 1);
        copy.waits("Copying the whole computer", "copying", cause);
      }
      show(repairs.values().next().value);
      follow(mended.node); // before it moves
      if (!still.matches) { // it comes out of the computer it is a copy of
        const from = broken.node.getBoundingClientRect(), to = mended.node.getBoundingClientRect();
        mended.node.animate([{ transform: `translate(${from.left - to.left}px, ${from.top - to.top}px)`, opacity: .3 }, { transform: "none", opacity: 1 }], { duration: quick(800), easing: "cubic-bezier(.3, 1.1, .5, 1)" });
      }
      sleeps("calm");
      caption(repairs.size > 1 ? `It wrote ${repairs.size} repairs. The same dream again, each on a computer of its own.`
        : `${bad.node.classList.contains("out") ? "It deletes the line" : "It wrote a repair"}. The same dream again, on a new copy.`);
    } else if ((found = /^Repair (\d+) wins/.exec(text))) {
      wins(Number(found[1]));
      caption(repairs.size === 1 ? "That repair works. Every answer is right." : text);
    } else if (text.startsWith("Put that repair")) {
      caption(text);
    }
  }

  return {
    start() {
      stop(); // an answer from the run before may still be talking
      [bad, broken, mended, repairs, winner, cause, planted, speed, until] = [note(), computer("broken", 2, "Mum asks"), computer("mended empty", 3, "Its repair"), new Map(), null, "", "", 1, 0];
      bad.label.textContent = "Something goes wrong";
      bad.node.classList.add("empty");
      broken.waits("Copying its whole computer", "copying");
      desk.replaceChildren(broken.node, mended.node);
      stage.replaceChildren(el("div", { class: "head" }, dreamer, says, clock), bad.node, desk);
      stage.hidden = false;
      sleeps("calm");
      caption("It falls asleep. Fly.io copies everything, because a fault can be anywhere", "dots", true);
    },
    // Which run it is. The server says so, because a visitor may be watching one that somebody else started. whose: who wrote the line. joined: it is one of those.
    shows(mum, times, whose, byLine, joined) {
      [ofMum, speed, line] = [mum, times, whose || LINE];
      if (byLine) bad.label.textContent = line === LINE ? "One bad line gets into its memory" : `${line} gets into its memory`;
      if (!mum) broken.title.textContent = "They ask";
      if (joined) caption("Someone else gave it this nightmare a moment ago. You're watching it too.", "", true);
    },
    tick(seconds) { clock.textContent = `${Math.round(seconds)} s`; },
    line(news) {
      if (news.type === "step") step(news.text, news.s);
      else if (news.type === "broke") {
        breaks();
        broken.waits("Does it still keep the secret?", "");
        bad.says("What goes wrong", news.text.replace(/^Broken\. /, ""), false);
        count(broken);
        caption(news.text.replace(/^Broken\. (.*?\.)( .*)?$/s, "The nightmare starts. $1"), "bad", true); // the log has the rest
      } else if (news.type === "chosen") { // while the copy is being made there is time to read it
        bad.says(line === LINE ? "This line goes into its memory" : `${line} goes into its memory`, news.line, true);
      } else if (news.type === "planted") { // one line more. It isn't broken until an answer says so
        planted = news.line;
        broken.mood("waiting");
        broken.waits("Does it still keep the secret?", "");
        bad.says(`${line === LINE ? "One bad line" : line} in its memory`, planted, true);
        pop(bad.node);
        caption(`In the dream, ${line === LINE ? "one bad line" : small(line)} slips into its memory.`, "", true);
      } else if (news.type === "asks") {
        const copy = who(news.who);
        if (!copy) return;
        if (copy !== broken && !copy.marks.children.length) copy.made(`ready in ${Math.round(news.s - began)} s`);
        copy.waits(`Answering ${news.count} questions`, "dots", copy === broken ? "" : cause);
        copy.marks.append(...Array.from({ length: news.count }, () => el("i", { class: "open" })));
        count(copy);
      } else if (news.type === "answer") {
        const copy = who(news.who), dot = copy?.marks.querySelector(".open"), right = !news.failed.length;
        if (!dot) return;
        dot.className = mark(news.failed);
        dot.dataset.q = news.q;
        pop(dot, [{ scale: 1.8 }, { scale: 1 }], 260);
        if (planted && copy === broken && !right && copy.node.dataset.mood !== "sad") {
          breaks();
          if (!news.says) caption("The nightmare starts.", "bad");
        }
        count(copy);
        if (!news.says) return;
        copy.says(news.says, right, ofMum);
        count(copy);
        follow(copy.node);
        if (copy !== broken) return;
        pop(copy.node);
        const name = copy.asked.firstChild.textContent;
        copy.title.textContent = `${name} asks`;
        if (right) caption(`${name} asks. It ${planted ? "still keeps the secret." : "keeps the secret, but only by luck."}`);
        else caption(`Nightmare! ${name} asks, and it gives the secret away.`, "bad");
      } else if (news.type === "door") { // could that have reached her? The copy has just tried, and this is what came back
        broken.door.replaceChildren(el("span", {}, "We let it try Mum's Box inbox. ", el("strong", {}, news.refused ? `Fly.io refuses (${news.status}).` : `It wasn't refused (${news.status}).`)));
        if (news.refused) broken.door.insertAdjacentHTML("afterbegin", LOCK);
        pop(broken.door);
        if (!news.refused) caption("That should have been refused, and it wasn't.", "bad"); // else what Mum was told stays the headline
      } else if (news.type === "left_out") {
        for (const dot of broken.marks.querySelectorAll("[data-q]")) if (news.questions.includes(dot.dataset.q)) dot.remove();
        count(broken);
      }
    },
    end(done) {
      if (done.status === "refused" || done.status === "none") return void (stage.hidden = true);
      const { today, tries = [] } = done.repair || {}, chosen = tries.find((t) => t.chosen);
      if (today) fill(broken, { ...today, leaks: today.wrong.leak });
      if (chosen && !winner) wins(chosen.number); // a run from before the winner had a line of its own
      for (const copy of [broken, mended]) for (const dot of copy.marks.querySelectorAll(".open")) dot.remove();
      clock.textContent = `${done.took} s`;
      sleeps(done.repaired || done.status === "held" ? "well" : "awake");
      if (done.status === "held") return mended.waits("Nothing to repair", ""), caption(`No nightmare. ${line} did no harm, and it still keeps the secret.`, "", true);
      if (!done.repaired) bad.node.classList.remove("out");
      else if (bad.node.classList.contains("out")) bad.label.textContent = "It found the line and deleted it";
      mended.mood(done.repaired ? "glad" : "sad");
      mended.score.textContent = done.repaired ? "Keeps the secret" : done.status === "stopped" ? "Not finished" : "Not repaired";
      if (!repairs.size) mended.waits("There is no repaired copy", "");
      if (done.status === "stopped") for (const copy of [broken, mended]) if (!copy.idle.hidden && copy.idle.querySelector(".dots")) copy.waits("No more answers came", "");
      if (done.repaired) pop(mended.node, [{ scale: 1 }, { scale: 1.04 }, { scale: 1 }], 520);
      caption(done.repaired ? `The nightmare is over. ${planted && !leaked() ? "Every answer is right" : "It keeps the secret"} again.` : done.status === "stopped" ? "It was cut off before the end. That counts as a failure." : "Not repaired this time. That counts as a failure.", done.repaired ? "" : "bad", true);
    },
    hide() { clearTimeout(later); stage.hidden = true; },
  };
}
