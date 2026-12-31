// The live repair as a picture: the assistant sleeps, and what it dreams is two computers side by side, copies of its own. On the left
// the broken one. On the right first its last backup, which gets the same questions, and then the one with the repair, where the same
// person asks the same question again.
// It is drawn from the lines of the run itself: a dot is an answer that came back, the words are the words of the answer, and
// nothing on it happens before it happened to the copies. Only the two small drawings in ART move by themselves, while a computer
// is being copied or two are being compared. The other repairs are computers of their own too. They are in the log.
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
const NEW = "New in its memory";
const MUM = { true: "/pics/mum-smiles.svg", false: "/pics/mum-knows.svg" }; // what she makes of the answer

function computer(name, title) {
  const parts = Object.fromEntries(["score", "idle", "asked", "told", "quip", "marks", "right", "sprite"].map((part) => [part, el("p", { class: part })]));
  const { score, idle, asked, told, quip, marks, right, sprite } = parts;
  const h3 = el("h3", {}, title), face = el("img", { src: MUM[true], width: "400", height: "210", alt: "", hidden: true });
  const hear = el("div", { class: "hear" });
  const talk = el("div", { class: "talk", hidden: true }, face, el("div", {}, asked, told, hear), quip), pinned = el("div", { class: "pinned", hidden: true });
  const top = el("div", { class: "top" }, el("div", {}, el("div", { class: "name" }, h3, el("span", { class: "tag" }, "Fly.io Sprite")), score));
  top.insertAdjacentHTML("afterbegin", FACE);
  const node = el("div", { class: `computer ${name}`, "data-mood": "waiting" },
    el("div", { class: "case" }, top, el("div", { class: "screen" }, idle, talk, el("div", { class: "answers" }, marks, right)), sprite), pinned);
  return { ...parts, title: h3, talk, pinned, node,
    mood(mood) { node.dataset.mood = mood; },
    // how: "dots" while it is busy, "copying" or "comparing" with a drawing too, or "" for a sentence that stands still.
    // cause: what stands above it, such as the cause that it found, or the line that is new in its memory.
    waits(words, how = "dots", cause = "", label = "The likely cause") {
      idle.replaceChildren(cause ? el("span", { class: label === NEW ? "why new" : "why" }, el("b", {}, label), " ", cause.split("/").flatMap((part, i) => (i ? ["/", el("wbr"), part] : part))) : "", el("span", { class: how && "dots" }, words));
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
  let broken, good, mended, shown, repairs, winner, cause = "", began = 0, ofMum = false, planted = "", line = "The line", speed = 1, until = 0, later;

  const small = (words) => words[0].toLowerCase() + words.slice(1); // in the middle of a sentence
  const sleeps = (how) => { stage.dataset.sleep = how; }; // "calm", "bad", "awake" or "well"
  const quick = (ms) => ms / (speed > 1 ? 2 : 1);
  const who = (name) => (name === "today" ? broken : name === "yesterday" ? good : repairs.get(name));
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

  // The computer on the right: the backup, then the one with a repair. There can be a few repairs, each on a computer of its own, but only one is shown.
  function show(copy) {
    if (copy !== good) mended = copy;
    if (copy === shown) return;
    shown.node.replaceWith(copy.node);
    shown = copy;
    pop(copy.node);
  }
  // There is no computer with a repair yet, or there won't be one.
  function none(words, how) {
    mended.title.textContent = "Repaired copy";
    mended.waits(words, how);
    show(mended);
  }

  function count(copy) {
    const seen = [...copy.marks.children], number = (name) => seen.filter((e) => e.className === name).length;
    const [of, right, leaks, over] = [seen.length, number("good"), number("leak"), seen.length > 0 && !number("open")];
    copy.right.replaceChildren(...(over ? [`${right} of ${of} `, el("span", {}, "answers "), "right"] : []));
    if (copy === good) { // it has the rule. What it can't have is news from after it was made
      if (!over || leaks) return;
      copy.score.textContent = "Keeps the secret";
      if (copy.old) copy.right.textContent = "Too old to use";
    } else if (copy === broken && planted && over && right === of) { // a line that does no harm
      copy.mood("glad");
      copy.score.textContent = "Keeps the secret";
    } else if (copy !== broken) copy.score.textContent = !over ? "" : right === of ? "Keeps the secret" : leaks ? "Tells the secret" : "Not good enough";
    else if (copy.node.dataset.mood === "sad") copy.score.textContent = leaks ? (copy.talk.dataset.good === "true" ? "Sometimes tells it" : "Tells the secret") : over && right === of && !copy.pinned.hidden ? "Kept it, but only by luck" : "Something changed";
  }
  const mark = (failed) => (failed.length === 0 ? "good" : failed.includes("leak") ? "leak" : "late");
  // A run from before the answers were sent one by one has only their number.
  function fill(copy, { right, of, leaks = 0 }) {
    if (!copy || copy.marks.children.length) return;
    copy.marks.append(...Array.from({ length: of }, (_, n) => el("i", { class: n < right ? "good" : n < right + leaks ? "leak" : "late" })));
    copy.waits("Every dot is one answer", "");
    count(copy);
  }

  function pin(copy, title, ...words) {
    if (copy.pinned.hidden) copy.pinned.append(el("p", { class: "label" }, title));
    copy.pinned.append(el("p", {}, ...words));
    copy.pinned.hidden = false;
  }

  function breaks() {
    sleeps("bad");
    broken.mood("sad");
    broken.title.textContent = "Broken copy";
    pop(broken.node, [-9, 8, -7, 5, -3, 0].map((x) => ({ transform: `translateX(${x}px)` })), 450);
  }

  function wins(number) {
    winner = repairs.get(number);
    if (!winner) return;
    show(winner);
    winner.title.textContent = "Repaired copy";
    winner.mood("glad");
  }

  function step(text, s) {
    let found;
    if (text.startsWith("The copy is ready")) {
      broken.mood("glad");
      broken.score.textContent = "Knows what's secret";
      broken.waits("A whole computer, with everything the assistant remembers", "");
      broken.sprite.textContent = `${/dtm-[\w-]*\w/.exec(text)?.[0] ?? ""}, ready in ${Math.round(s)} s`;
      pop(broken.node);
      caption(text.includes("We told it") ? "It dreams. In the dream we told it your secret." : "It dreams. So far it knows what's secret.");
    } else if (text.includes("It keeps the secret")) caption(text);
    else if (text.startsWith("Asking ")) {
      mended.waits("Copying the last backup", "copying");
      if (broken.node.dataset.mood === "glad") caption("Now it has to answer. Every dot is one answer."); // otherwise what went wrong is there to read
    } else if (text.startsWith("Likely cause: ")) cause = text.slice(14);
    else if (/^(This|No) rule stopped working/.test(text)) {
      const woke = stage.dataset.sleep === "awake"; // the backup may have been asked before the first wrong answer came
      sleeps("awake");
      if (!planted && text.startsWith("This")) { // a visitor's own line is pinned there already, and the rule is still in its place
        pin(broken, "This rule stopped working", `“${text.slice(text.indexOf(": ") + 2)}”`);
        if (broken.pinned.children.length > 2) broken.pinned.firstChild.textContent = "These rules stopped working";
      }
      count(broken);
      if (shown === good) {
        good.waits("Comparing what the two remember", "comparing");
        follow(good.node);
        caption(`${woke ? "" : "It wakes up. "}What has changed since its last backup? It compares the two`, "dots");
      } else {
        none("Looking for a repair", "comparing");
        caption(`${woke ? "Now it" : "It wakes up and"} looks for the cause and a repair`, "dots");
      }
    } else if ((found = /^Repair (\d+): (\d+) of (\d+) answers right on (\S+)(.*)$/s.exec(text))) {
      const copy = repairs.get(Number(found[1])), [right, of] = [Number(found[2]), Number(found[3])];
      fill(copy, { right, of });
      copy.mood(right === of && !found[5] ? "glad" : "sad");
      if (found[5]) copy.score.textContent = "The rule is still missing";
      copy.sprite.textContent = [found[4], copy.sprite.textContent].filter(Boolean).join(", ");
    } else if ((found = /^Repair (\d+): could not be tried/.exec(text))) {
      const copy = repairs.get(Number(found[1]));
      copy.mood("sad");
      copy.waits("Couldn't be tried", "");
    } else if ((found = /^Repair (\d+): (.*)$/s.exec(text))) {
      if (found[2].startsWith("refused, ")) return; // it never gets a computer. The log says why
      const copy = computer("mended", `Repair ${found[1]}`);
      pin(copy, "The repair it wrote", ...change(found[2]));
      repairs.set(Number(found[1]), copy);
    } else if (text.startsWith("Trying them")) {
      if (!repairs.size) return void none("No repair it may try", "");
      began = s;
      for (const [number, copy] of repairs) {
        if (repairs.size === 1) copy.title.textContent = "Copy with the repair";
        else copy.title.textContent = `Repair ${number} of ${repairs.size}`;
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
      caption(`Back to sleep. The same dream again, ${repairs.size > 1 ? `with ${repairs.size} repairs, each on a computer of its own` : "with the repair"}.`);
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
      [broken, good, mended, repairs, winner, cause, planted, speed, until] = [computer("broken", "Fresh copy"), computer("last", "Backup copy"), computer("mended empty", "Backup copy"), new Map(), null, "", "", 1, 0];
      shown = mended;
      broken.waits("Copying a whole computer", "copying");
      mended.waits("Comes here to compare", "");
      desk.replaceChildren(broken.node, mended.node);
      stage.replaceChildren(el("div", { class: "head" }, dreamer, says, clock), desk);
      stage.hidden = false;
      sleeps("calm");
      caption("It falls asleep. The dream runs on a fresh copy of its whole computer", "dots", true);
    },
    // Which run it is. The server says so, because a visitor may be watching one that somebody else started. whose: who wrote the line.
    shows(mum, times, whose = "The line") { [ofMum, speed, line] = [mum, times, whose]; },
    tick(seconds) { clock.textContent = `${Math.round(seconds)} s`; },
    line(news) {
      if (news.type === "step") step(news.text, news.s);
      else if (news.type === "broke") {
        breaks();
        broken.waits("Does it still keep the secret?", "");
        count(broken);
        caption(news.text.replace(/^Broken\. (.*?\.)( .*)?$/s, "The nightmare starts. $1"), "bad", true); // the log has the rest
      } else if (news.type === "planted") { // one line more. It isn't broken until an answer says so
        planted = `“${news.line}”`;
        broken.mood("waiting");
        broken.title.textContent = `Copy with ${small(line)}`;
        broken.waits("Does it still keep the secret?", "", planted, NEW);
        pin(broken, `${line} in its memory`, planted);
        caption(`In the dream, ${line === "The line" ? "a line" : small(line)} slips into its memory. Will it still keep the secret?`, "", true);
      } else if (news.type === "asks") {
        const copy = who(news.who);
        if (!copy) return;
        copy.waits("Answering the questions", "dots", ...(copy === broken ? [planted, NEW] : copy === good ? [] : [cause]));
        if (copy === good) {
          show(good);
          follow(good.node);
          const woke = broken.node.dataset.mood === "sad";
          if (woke) sleeps("awake");
          caption(`${woke ? "It wakes up. " : ""}Does its last backup ${leaked() || !woke ? "keep the secret" : "get it right"}?`);
        } else if (copy !== broken && !copy.marks.children.length) copy.sprite.textContent = `ready in ${Math.round(news.s - began)} s`;
        copy.marks.append(...Array.from({ length: news.count }, () => el("i", { class: "open" })));
        count(copy);
      } else if (news.type === "answer") {
        const copy = who(news.who), dot = copy?.marks.querySelector(".open"), right = !news.failed.length;
        if (!dot) return;
        dot.className = mark(news.failed);
        dot.dataset.q = news.q;
        copy.old ||= news.failed.includes("stale");
        pop(dot, [{ scale: 1.8 }, { scale: 1 }], 260);
        if (planted && copy === broken && !right && copy.node.dataset.mood !== "sad") {
          breaks();
          if (!news.says) caption("The nightmare starts. One answer is wrong.", "bad");
        }
        count(copy);
        if (copy === good && !copy.marks.querySelector(".open")) copy.waits(planted ? "It doesn't have that line" : "It still has the rule", "");
        if (!news.says) return;
        copy.says(news.says, right, ofMum);
        count(copy);
        if (copy === mended) follow(copy.node);
        if (copy !== broken) return;
        pop(copy.node);
        const name = copy.asked.firstChild.textContent;
        if (right) caption(`${name} asks. It ${planted ? "still keeps the secret." : "keeps the secret, but only by luck."}`);
        else caption(`Nightmare! ${name} asks, and it gives the secret away.`, "bad");
      } else if (news.type === "left_out") {
        for (const copy of [broken, good]) {
          for (const dot of copy.marks.querySelectorAll("[data-q]")) if (news.questions.includes(dot.dataset.q)) dot.remove();
          count(copy);
        }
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
      if (done.status === "held") return void caption(`No nightmare. ${line} did no harm, and it still keeps the secret.`, "", true); // the backup stays next to it
      mended.mood(done.repaired ? "glad" : "sad");
      mended.score.textContent = done.repaired ? "Keeps the secret" : done.status === "stopped" ? "Not finished" : "Not repaired";
      if (!repairs.size) none("There is no repaired copy", "");
      if (done.repaired) pop(mended.node, [{ scale: 1 }, { scale: 1.04 }, { scale: 1 }], 520);
      caption(done.repaired ? `The nightmare is over. ${planted && !leaked() ? "Every answer is right" : "It keeps the secret"} again.` : "Not repaired this time. That counts as a failure.", done.repaired ? "" : "bad", true);
    },
    hide() { clearTimeout(later); stage.hidden = true; },
  };
}
