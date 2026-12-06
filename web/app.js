import { PipecatClient, SmallWebRTCTransport } from "./vendor/pipecat.js";

const $ = (id) => document.getElementById(id);
const callBtn = $("call");
const callLabel = $("call-label");
const statusEl = $("status");
const timerEl = $("timer");
const lines = $("lines");
const botAudio = $("bot-audio");
const ruler = $("ruler");
const playhead = $("playhead");
const rollEmpty = $("roll-empty");
const roll = document.querySelector(".roll");

const STATUS = {
  idle: "Ready when you are",
  connecting: "Connecting to the clinic",
  live: "Mumtaz Ali is listening",
  speaking: "Mumtaz Ali is speaking",
  ended: "Call ended",
};

const pxPerSec = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--px-per-sec")) || 22;

let client = null;
let t0 = 0;
let frame = 0;
let offset = 0;
const level = { bot: 0, user: 0 };
let audioCtx = null;
let botMeter = null; // analyser on Mumtaz Ali's audio; the transport doesn't report his level
const open = { bot: null, user: null }; // the clip being drawn on each lane
const pending = new Map(); // transcript line id -> element waiting for English

// ---------- state ----------

function setState(state, message) {
  document.body.dataset.state = state;
  statusEl.textContent = message ?? STATUS[state] ?? "";
}

const elapsed = () => (performance.now() - t0) / 1000;

function fmt(s) {
  const m = Math.floor(s / 60);
  return `${m}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
}

// ---------- the roll ----------

function laneTrack(who) {
  const lane = $(who === "bot" ? "lane-bot" : "lane-user");
  let track = lane.querySelector(".lane__track");
  if (!track) {
    track = document.createElement("div");
    track.className = "lane__track";
    lane.append(track);
  }
  return track;
}

function rulerTrack() {
  let track = ruler.querySelector(".lane__track");
  if (!track) {
    track = document.createElement("div");
    track.className = "lane__track";
    ruler.append(track);
  }
  return track;
}

function resetRoll() {
  document.querySelectorAll(".lane__track").forEach((el) => el.remove());
  open.bot = open.user = null;
  offset = 0;
  playhead.style.setProperty("--x", "0px");
  roll.style.setProperty("--scroll", "0px");
  roll.style.setProperty("--head", "0px");
  rollEmpty.hidden = false;
}

function startClip(who) {
  if (open[who]) return;
  rollEmpty.hidden = true;
  const clip = document.createElement("div");
  clip.className = "clip";
  const start = elapsed();
  clip.style.left = `${start * pxPerSec()}px`;
  laneTrack(who).append(clip);
  open[who] = { clip, start, lastBar: -1 };
}

function stopClip(who) {
  open[who] = null;
}

function drawBars(now) {
  const pps = pxPerSec();
  for (const who of ["bot", "user"]) {
    const c = open[who];
    if (!c) continue;
    const width = (now - c.start) * pps;
    c.clip.style.width = `${Math.max(width, 6)}px`;
    const slot = Math.floor(width / 4); // one bar every 4px
    if (slot > c.lastBar) {
      c.lastBar = slot;
      const bar = document.createElement("span");
      bar.className = "clip__bar";
      bar.style.left = `${slot * 4 + 2}px`;
      const v = Math.min(1, level[who] * 3.2);
      bar.style.transform = `scaleY(${(0.06 + v * 0.94).toFixed(3)})`;
      c.clip.append(bar);
    }
  }
}

function drawRuler(now) {
  const track = rulerTrack();
  const pps = pxPerSec();
  const have = track.childElementCount;
  const need = Math.floor((now + 40) / 10) + 1;
  for (let i = have; i < need; i++) {
    const tick = document.createElement("span");
    tick.textContent = fmt(i * 10);
    tick.style.left = `${i * 10 * pps}px`;
    track.append(tick);
  }
}

function readBotLevel() {
  if (!botMeter) return;
  const buf = botMeter.buf;
  botMeter.node.getFloatTimeDomainData(buf);
  let sum = 0;
  for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
  level.bot = Math.sqrt(sum / buf.length) * 2.5; // speech RMS sits around 0.05 to 0.2
}

function meterBot(track) {
  if (!audioCtx) return;
  const node = audioCtx.createAnalyser();
  node.fftSize = 1024;
  audioCtx.createMediaStreamSource(new MediaStream([track])).connect(node);
  botMeter = { node, buf: new Float32Array(node.fftSize) };
}

function tick() {
  readBotLevel();
  const now = elapsed();
  const pps = pxPerSec();
  const lane = $("lane-bot");
  const width = lane.clientWidth;
  const x = now * pps;
  const target = Math.max(0, x - width * 0.75);
  if (target - offset > width * 0.25 || target < offset) offset = target; // step the view, don't creep
  document.querySelectorAll(".lane__track").forEach((t) => (t.style.transform = `translateX(${-offset}px)`));
  playhead.style.setProperty("--x", `${x - offset}px`);
  roll.style.setProperty("--scroll", `${offset}px`);
  roll.style.setProperty("--head", `${x - offset}px`);
  timerEl.textContent = fmt(now);
  drawBars(now);
  drawRuler(now);
  frame = requestAnimationFrame(tick);
}

// ---------- what was said ----------

const isUrdu = (text) => /[؀-ۿ]/.test(text);

function addLine({ id, role, text }) {
  const who = role === "user" ? "user" : "bot";
  const last = lines.lastElementChild;

  // A caller's pause splits one sentence into two transcripts; keep them together.
  if (who === "user" && last?.dataset.who === "user") {
    const p = last.querySelector(".turn__text");
    p.textContent += " " + text;
    p.classList.toggle("ur", isUrdu(p.textContent));
    pending.set(id, { el: last.querySelector(".turn__en"), append: true });
    return;
  }

  const li = document.createElement("li");
  li.className = "turn";
  li.dataset.who = who;
  li.innerHTML = `<p class="turn__who"></p><div><p class="turn__text"></p><p class="turn__en"></p></div>`;
  li.querySelector(".turn__who").textContent = who === "user" ? "You" : "Mumtaz Ali";
  const p = li.querySelector(".turn__text");
  p.textContent = text;
  p.classList.toggle("ur", isUrdu(text));
  pending.set(id, { el: li.querySelector(".turn__en"), append: false });
  lines.append(li);
  li.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function addTranslation({ id, text }) {
  const wait = pending.get(id);
  if (!wait) return;
  pending.delete(id);
  const said = wait.el.previousElementSibling.textContent.trim();
  if (said === text.trim()) return; // already English
  wait.el.textContent = wait.append && wait.el.textContent ? `${wait.el.textContent} ${text}` : text;
}

function showBooking({ name, service, when }) {
  const li = document.createElement("li");
  li.className = "booked";
  li.innerHTML = `<h3 class="booked__title">Appointment booked</h3>
    <dl class="booked__rows"><dt>Name</dt><dd></dd><dt>Service</dt><dd></dd><dt>When</dt><dd></dd></dl>`;
  const dd = li.querySelectorAll("dd");
  dd[0].textContent = name;
  dd[1].textContent = service;
  dd[2].textContent = when;
  lines.append(li);
  li.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function onMessage(msg) {
  if (msg?.type === "line") addLine(msg);
  else if (msg?.type === "translation") addTranslation(msg);
  else if (msg?.type === "booking") showBooking(msg);
}

// ---------- the call ----------

async function startCall() {
  resetRoll();
  lines.replaceChildren();
  pending.clear();
  setState("connecting");
  callBtn.disabled = true;
  // Created on the click so the browser lets it run.
  audioCtx ??= new AudioContext();
  audioCtx.resume().catch(() => {});
  botMeter = null;

  client = new PipecatClient({
    transport: new SmallWebRTCTransport(),
    enableMic: true,
    enableCam: false,
    callbacks: {
      onBotReady: () => {
        t0 = performance.now();
        setState("live");
        callBtn.disabled = false;
        callLabel.textContent = "End call";
        frame = requestAnimationFrame(tick);
      },
      onTrackStarted: (track, participant) => {
        if (participant?.local || track.kind !== "audio") return;
        botAudio.srcObject = new MediaStream([track]);
        meterBot(track);
      },
      onBotStartedSpeaking: () => {
        startClip("bot");
        statusEl.textContent = STATUS.speaking;
      },
      onBotStoppedSpeaking: () => {
        stopClip("bot");
        statusEl.textContent = STATUS.live;
      },
      onUserStartedSpeaking: () => startClip("user"),
      onUserStoppedSpeaking: () => stopClip("user"),
      onLocalAudioLevel: (v) => (level.user = v),
      onServerMessage: onMessage,
      onDisconnected: () => endCall(),
    },
  });

  try {
    await client.connect({ webrtcRequestParams: { endpoint: "/api/offer" } });
  } catch (err) {
    console.error(err);
    endCall("error", "Could not reach the clinic. Is local.py running?");
  }
}

function endCall(state = "ended", message) {
  if (!client && document.body.dataset.state !== "connecting") return;
  const c = client;
  client = null;
  c?.disconnect().catch(() => {});
  cancelAnimationFrame(frame);
  stopClip("bot");
  stopClip("user");
  callBtn.disabled = false;
  callLabel.textContent = "Call again";
  setState(state, message);
}

callBtn.addEventListener("click", () => (client ? endCall() : startCall()));
