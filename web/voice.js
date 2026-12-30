// Speech, by Deepgram. listen() is a button that reads out one question, the answer to it and what Mum says to that, all of it on the screen.
// dictate() lets a visitor say their secret. The words land in the box, and nothing starts before they have read them.
import { el, post } from "/shared.js";

const LONGEST = 15; // seconds of recording
const KINDS = ["audio/webm", "audio/mp4", "audio/ogg"]; // what the server takes, in this order. Safari records mp4
const PATHS = {
  play: "M7 4v16l13-8z", stop: "M6 6h12v12H6z",
  mic: "M12 15a4 4 0 0 0 4-4V6a4 4 0 0 0-8 0v5a4 4 0 0 0 4 4zM5 11a7 7 0 0 0 6 6.9V21h2v-3.1a7 7 0 0 0 6-6.9h-2a5 5 0 0 1-10 0z",
};

function face(button, sign, words) {
  button.innerHTML = PATHS[sign] ? `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${PATHS[sign]}"/></svg>` : "";
  button.append(el("span", { class: sign === "wait" ? "dots" : "" }, words));
}

// --- listening. One player for the page, so two answers never talk at once

const player = new Audio(), sounds = new Map();
let playing = null; // the button

export function stop() {
  player.pause();
  player.removeAttribute("src");
  player.load(); // or play() would go on with the sound before this one
  if (playing) face(playing, "play", "Listen");
  playing = null;
}
player.addEventListener("ended", stop);

// says: what the server sent for this answer. It has a seal if the server can read it out.
export function listen({ to, asks, short, seal, mum }) {
  if (!seal) return "";
  const button = el("button", { type: "button", class: "quiet say" });
  face(button, "play", "Listen");
  button.addEventListener("click", async () => {
    if (playing === button) return stop();
    stop();
    playing = button;
    player.play().catch(() => {}); // Safari plays only what was asked for during the press, and the sound comes a second later
    face(button, "wait", "Wait");
    try {
      if (!sounds.has(seal)) sounds.set(seal, URL.createObjectURL(await (await post("/api/say", { to, asks, said: short.map((p) => p.text).join(""), seal, mum })).blob()));
      if (playing !== button) return; // another one was pressed meanwhile
      player.src = sounds.get(seal);
      face(button, "stop", "Stop");
      await player.play();
    } catch (error) {
      if (playing !== button || error.name === "AbortError") return;
      stop();
      face(button, "", error.status === 429 ? error.message : "Couldn't play it. Try again");
    }
  });
  return button;
}

// --- speaking

export function dictate(button, field, status) {
  const kind = globalThis.MediaRecorder && navigator.mediaDevices?.getUserMedia && KINDS.find((k) => MediaRecorder.isTypeSupported(k));
  if (!kind) return; // the button stays hidden
  let recorder = null;
  const say = (words) => { status.textContent = words; };
  const idle = () => face(button, "mic", "Say it");
  idle();
  button.hidden = false;

  async function written(sound) {
    say("Writing it down …");
    const answer = await fetch("/api/hear", { method: "POST", headers: { "Content-Type": kind }, body: sound });
    const found = await answer.json().catch(() => ({}));
    if (!answer.ok) throw new Error(answer.status < 500 && found.error ? found.error : "That didn't work just now. Please type it instead.");
    field.value = found.text;
    field.focus({ preventScroll: true });
    say("Is that right? You can change it.");
  }

  button.addEventListener("click", async () => {
    if (recorder) return recorder.stop();
    button.disabled = true; // until the browser has asked whether we may
    say("");
    stop();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true }), parts = [];
      recorder = new MediaRecorder(stream, { mimeType: kind, audioBitsPerSecond: 48000 });
      recorder.addEventListener("dataavailable", (e) => parts.push(e.data));
      const over = new Promise((go) => recorder.addEventListener("stop", go, { once: true }));
      recorder.start();
      let left = LONGEST;
      const count = () => say(`Listening. ${left} seconds left.`), clock = setInterval(() => { left -= 1; if (left > 0) count(); else if (recorder.state === "recording") recorder.stop(); }, 1000);
      count();
      face(button, "stop", "Done");
      button.disabled = false;
      await over;
      clearInterval(clock);
      stream.getTracks().forEach((track) => track.stop()); // the browser's red light goes out
      button.disabled = true;
      idle();
      await written(new Blob(parts, { type: kind }));
    } catch (error) {
      say(error.name === "NotAllowedError" ? "The browser didn't let us use the microphone. Please type it instead."
        : error.name === "NotFoundError" ? "There is no microphone here. Please type it instead." : error.message);
    }
    recorder = null;
    button.disabled = false;
    idle();
  });
}
