// The public page. All visitor and web text is inserted with textContent,
// never innerHTML, so nothing anyone types can become markup or code.
"use strict";

const $ = (id) => document.getElementById(id);
let state = null;
let greetedCreator = false;

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

function ago(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago";
  return Math.floor(s / 86400) + " days ago";
}

function badge(status, label) {
  return el("span", "badge b-" + String(status).replace(/[^a-z]/g, ""), label || status);
}

function safeLink(src) {
  // only ever link to the two sources Bozo is configured to use
  if (!src || typeof src.url !== "string") return null;
  if (!/^https:\/\/(en\.wikipedia\.org|www\.wikidata\.org)\//.test(src.url)) return null;
  const a = el("a", null, src.title || "source");
  a.href = src.url; a.rel = "noopener noreferrer"; a.target = "_blank";
  return a;
}

// ---------------------------------------------------------------- state
const ACTION_WORDS = { recharge: "recharging", sleep: "sleeping", sort_racks: "sorting racks", draw: "drawing",
  research: "researching", ponder: "pondering", wander: "wandering the dunes", watch_sky: "watching the sky", tinker: "tinkering",
  browse: "browsing Wikipedia" };
const NEED_WORDS = { battery: "battery", curiosity: "curiosity", confusion: "confusion", loneliness: "loneliness" };

async function loadState() {
  try {
    const r = await fetch("/api/state");
    state = await r.json();
  } catch (e) { return; }
  $("creator").hidden = !state.creator;
  if (state.creator && !greetedCreator) {
    greetedCreator = true;
    const who = state.creator_name || "you";
    chatLine("bozo", "oh! " + who + "! my creator is here! talk to me?");
  }
  $("thought").textContent = "“" + state.thought + "”";
  const why = $("why"); why.textContent = "";
  if (state.why) {
    why.textContent = (ACTION_WORDS[state.action] || state.action) + (state.place ? " at " + state.place : "") + ", because " + state.why + ".";
    if (state.chosen_by === "AI") why.appendChild(el("span", "by-ai", "AI chose this"));
  }
  $("mood").textContent = "mood: " + state.mood;
  $("doing").textContent = ACTION_WORDS[state.action] || state.action;
  $("daytime").textContent = state.night ? "night on Mars" : "day on Mars";
  const bd = state.body || {}, mr = state.mars || {};
  $("body").textContent = "body: " + (bd.condition || "?") + " · spare parts: " + (bd.parts || 0);
  $("storm").hidden = !mr.storm;
  $("storm").textContent = mr.storm ? mr.storm + " dust storm" : "";
  $("glitch").hidden = !bd.glitch;
  $("glitch").textContent = bd.glitch ? "*glitch*" : "";
  $("sol").textContent = "sol " + (mr.sol || 1) + (mr.clock === "mars" ? " · Mars time " + mr.time : "");
  $("signal").textContent = mr.conjunction ? "signal to Earth: blocked, the Sun is in the way"
    : "signal to Earth: about " + mr.signal_minutes + " min one way";
  const needs = $("needs");
  needs.textContent = "";
  Object.keys(NEED_WORDS).forEach((k) => {
    const d = el("div", "need");
    d.appendChild(el("div", null, NEED_WORDS[k]));
    const bar = el("div", "bar"); const fill = el("span");
    fill.style.width = Math.max(2, state.needs[k]) + "%";
    if (k === "battery" && state.needs[k] < 25) d.classList.add("low");
    bar.appendChild(fill); d.appendChild(bar); needs.appendChild(d);
  });
  const ev = $("events"); ev.textContent = "";
  state.events.forEach((e) => ev.appendChild(el("li", null, ago(e.t) + " · " + e.text)));
  $("honesty").textContent = state.honesty;
  $("ask").hidden = !state.question;
  $("ask-text").textContent = state.question || "";
  window.dispatchEvent(new CustomEvent("bozo-state", { detail: state }));
  showWork(state.work || {});
  showComputer(state.computer);
}

// ---------------------------------------------------------------- his own computer (a Wikipedia-only browser)
function wikiUrl(url) {
  return typeof url === "string" && /^https:\/\/en\.wikipedia\.org\/wiki\//.test(url) ? url : null;
}
function showComputer(c) {
  if (!c) return;
  const sec = $("pc-sec");
  sec.classList.toggle("on", !!c.on);
  const p = c.page;
  $("pc-url").textContent = p && wikiUrl(p.url) ? p.url.replace("https://", "")
    : c.on ? "en.wikipedia.org  ·  searching…" : "his computer is asleep";
  let status = "";
  if (c.on && c.searching) status = "searching Wikipedia for “" + c.query + "”…";
  else if (c.on && c.note === "no signal") status = "no signal right now. he'll try again in a bit.";
  else if (c.on && p) status = "reading now, because " + c.why + ".";
  else if (p) status = "last time he read this, because " + c.why + ".";
  else status = "he hasn't used his computer yet. he will when he feels like having some fun.";
  if (c.pages_today) status += "  (" + c.pages_today + " page" + (c.pages_today > 1 ? "s" : "") + " today)";
  $("pc-status").textContent = status;
  $("pc-page").hidden = !p;
  if (p) {
    const t = $("pc-title"); t.textContent = "";
    const href = wikiUrl(p.url);
    if (href) { const a = el("a", null, p.title); a.href = href; a.rel = "noopener noreferrer"; a.target = "_blank"; t.appendChild(a); }
    else t.textContent = p.title;
    $("pc-desc").textContent = p.description || "";
    $("pc-text").textContent = p.text || "";
    const ul = $("pc-links"); ul.textContent = "";
    (p.links || []).forEach((l) => ul.appendChild(el("li", null, l)));
    $("pc-links-label").hidden = !(p.links || []).length;
  }
  const ol = $("pc-trail"); ol.textContent = "";
  $("pc-trail-label").hidden = !(c.trail || []).length;
  (c.trail || []).forEach((x, i) => {
    const li = el("li", i === (c.trail.length - 1) ? "here" : null);
    const href = wikiUrl(x.url);
    if (href) { const a = el("a", null, x.title); a.href = href; a.rel = "noopener noreferrer"; a.target = "_blank"; li.appendChild(a); }
    else li.textContent = x.title;
    ol.appendChild(li);
  });
}


// ---------------------------------------------------------------- wall
let wallOldest = null;
function wallItem(l) {
  const li = el("li");
  li.dataset.status = String(l.status).replace(/[^a-z]/g, "");
  const top = el("div", "said");
  top.appendChild(el("span", null, l.text));
  top.appendChild(badge(l.status, l.badge));
  li.appendChild(top);
  const who = el("div", "who", "taught by " + l.name + " · " + ago(l.at));
  const link = safeLink(l.source);
  if (link) { who.appendChild(document.createTextNode(" · ")); who.appendChild(link); }
  li.appendChild(who);
  if (l.answer_to) li.appendChild(el("div", "who", "answered Bozo's question: " + l.answer_to));
  if (l.reply) li.appendChild(el("div", "bozo", "Bozo: " + l.reply));
  if (l.drawing && window.BozoDraw) {   // what he drew from the lesson and what he read
    const c = document.createElement("canvas");
    c.width = 240; c.height = 200; c.className = "wall-pic";
    c.setAttribute("aria-label", "Bozo's drawing of what he was taught and what he read");
    window.BozoDraw.drawSpec(c, l.drawing);
    li.appendChild(c);
  }
  return li;
}
async function loadWall(older) {
  const url = "/api/wall" + (older && wallOldest ? "?before=" + wallOldest : "");
  const rows = await (await fetch(url)).json();
  const ul = $("wall");
  if (!older) ul.textContent = "";
  rows.forEach((l) => ul.appendChild(wallItem(l)));
  if (rows.length) wallOldest = rows[rows.length - 1].id;
  $("more-wall").hidden = rows.length < 20;
}

// ---------------------------------------------------------------- diary
let diaryOldest = null;
async function loadDiary(older) {
  try {
    const rows = await (await fetch("/api/diary" + (older && diaryOldest ? "?before=" + diaryOldest : ""))).json();
    const ul = $("diary");
    if (!older) ul.textContent = "";
    if (!rows.length && !older) ul.appendChild(el("li", "who", "no transmissions yet. he writes one each night."));
    rows.forEach((d) => {
      const li = el("li");
      li.appendChild(el("div", "who", "sol " + d.sol + " · " + ago(d.at) + " · " +
        (d.held ? "held: the Sun is in the way" : "about " + d.minutes + " min to reach Earth")));
      li.appendChild(el("div", "bozo", d.text));
      ul.appendChild(li);
    });
    if (rows.length) diaryOldest = rows[rows.length - 1].id;
    $("more-diary").hidden = rows.length < 10;
  } catch (e) { /* try later */ }
}
$("more-diary").addEventListener("click", () => loadDiary(true));

// ---------------------------------------------------------------- racks
let rackOldest = null, rackDone = false, rackBusy = false;
const rackList = [];
// live work: lessons arrive on his terminal; he draws and racks them one by one
let workKey = "";
function showWork(w) {
  $("workbar").hidden = !w.count;
  if (!w.count) { if (workKey) { workKey = ""; loadTable(); } return; }
  $("work-now").textContent = w.working ? "working on: " + (w.topics[0] || "a lesson") : "a lesson is waiting on his terminal";
  const more = [];
  if (w.bench > 1) more.push((w.bench - 1) + " more on his workbench");
  if (w.line) more.push(w.line + " in line");
  $("work-more").textContent = more.length ? "· " + more.join(" · ") : "";
  const key = w.id + ":" + w.count;
  if (key !== workKey) { workKey = key; loadTable(); }
}

function rackCard(m, list) {
  list = list || rackList;
  const d = el("div", "rack " + m.state);
  const c = document.createElement("canvas");
  c.width = 240; c.height = 200;
  c.setAttribute("aria-label", "Bozo's drawing of: " + m.text + ". Click for the story.");
  c.tabIndex = 0; c.className = "tourable";
  const open = () => window.BozoTour.open(list, list.indexOf(m));
  c.addEventListener("click", open);
  c.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
  d.appendChild(c);
  if (m.drawing) window.BozoDraw.drawSpec(c, m.drawing);
  const t = el("div", "t", m.text);
  t.appendChild(badge(m.verdict, m.badge));
  d.appendChild(t);
  const by = el("div", "by", (m.kind === "dream" ? "dreamed " : "taught by " + m.by + " · ") + ago(m.at));
  if (m.core) by.appendChild(el("span", "core", " · core memory"));
  if (m.taught > 1) by.appendChild(document.createTextNode(" · taught " + m.taught + "×"));
  d.appendChild(by);
  if (m.place) d.appendChild(el("div", "place" + (m.place === "working on it now" ? " now" : ""), m.place));
  if ((m.facts && m.facts.length) || (m.sources && m.sources.length) || m.note) {
    const det = el("details");
    det.appendChild(el("summary", null, "reference card"));
    if (m.note) det.appendChild(el("div", null, m.note));
    const ul = el("ul");
    (m.facts || []).forEach((f) => ul.appendChild(el("li", null, f)));
    det.appendChild(ul);
    (m.sources || []).forEach((s) => { const a = safeLink(s); if (a) { det.appendChild(a); det.appendChild(el("br")); } });
    d.appendChild(det);
  }
  return d;
}
// lessons not sorted yet, and racks sorted since the page loaded
const tableList = [];
let tableKey = "";
async function loadTable() {
  let rows;
  try { rows = await (await fetch("/api/table")).json(); } catch (e) { return; }
  const key = rows.map((m) => m.id + m.verdict).join(",");
  if (key !== tableKey) {
    tableKey = key;
    tableList.length = 0;
    const box = $("table"); box.textContent = "";
    rows.forEach((m) => { tableList.push(m); box.appendChild(rackCard(m, tableList)); });
    $("table-wrap").hidden = rows.length === 0;
  }
  if (!rackList.length && !rackDone) return;
  let fresh;
  try { fresh = await (await fetch("/api/racks")).json(); } catch (e) { return; }
  const newest = rackList.length ? rackList[0].id : 0;
  fresh.filter((m) => m.id > newest).reverse().forEach((m) => {
    rackList.unshift(m);
    $("racks").prepend(rackCard(m));
    if (!rackOldest) rackOldest = m.id;
  });
  if (rackList.length) $("rack-sentinel").textContent = "that's every rack so far.";
}

async function loadRacks() {
  if (rackBusy || rackDone) return;
  rackBusy = true;
  try {
    const rows = await (await fetch("/api/racks" + (rackOldest ? "?before=" + rackOldest : ""))).json();
    rows.forEach((m) => { rackList.push(m); $("racks").appendChild(rackCard(m)); });
    if (rows.length) rackOldest = rows[rows.length - 1].id;
    if (rows.length < 12) {
      rackDone = true;
      $("rack-sentinel").textContent = rackOldest ? "that's every rack so far." : ($("table-wrap").hidden ? "the racks are empty. teach him something!" : "nothing on the racks yet. he's still sorting.");
    }
  } finally { rackBusy = false; }
}

// ---------------------------------------------------------------- warehouse tours
// Click a drawing: Bozo tells you what it is, who taught him and how well he
// remembers it (the words come from /api/racks "tour", made by plain rules).
// "read it aloud" uses the browser's own speech, only when you press it.
window.BozoTour = (() => {
  let list = [], i = 0, lastFocus = null;
  const speech = "speechSynthesis" in window;
  if (!speech) $("tour-speak").hidden = true;
  function say(text) {
    if (!speech) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.pitch = 0.6; u.rate = 0.92;   // an old robot voice
    speechSynthesis.speak(u);
  }
  function show() {
    const m = list[i];
    if (!m) return;
    const c = $("tour-pic");
    c.getContext("2d").clearRect(0, 0, c.width, c.height);
    if (m.drawing && m.state !== "dusty") window.BozoDraw.drawSpec(c, m.drawing);
    c.style.opacity = m.state === "dusty" ? 0.15 : m.state === "fading" ? 0.55 : 1;
    $("tour-title").textContent = m.state === "dusty" ? "an empty shelf" : m.text;
    const say_ = $("tour-say"); say_.textContent = "";
    (m.tour || []).forEach((line) => say_.appendChild(el("p", null, line)));
    const src = $("tour-src"); src.textContent = "";
    (m.sources || []).forEach((s) => { const a = safeLink(s); if (a) { src.appendChild(a); src.appendChild(document.createTextNode(" ")); } });
    $("tour-prev").disabled = i <= 0;
    $("tour-next").disabled = i >= list.length - 1;
    if (speech) speechSynthesis.cancel();
  }
  function open(items, index) {
    list = items || []; i = Math.max(0, index || 0);
    lastFocus = document.activeElement;
    $("tour").hidden = false; document.body.classList.add("touring");
    show(); $("tour-close").focus();
  }
  function close() {
    $("tour").hidden = true; document.body.classList.remove("touring");
    if (speech) speechSynthesis.cancel();
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  $("tour-close").addEventListener("click", close);
  $("tour").addEventListener("click", (e) => { if (e.target === $("tour")) close(); });
  $("tour-prev").addEventListener("click", () => { if (i > 0) { i--; show(); } });
  $("tour-next").addEventListener("click", () => { if (i < list.length - 1) { i++; show(); } });
  $("tour-speak").addEventListener("click", () => { const m = list[i]; if (m) say((m.tour || []).join(" ")); });
  document.addEventListener("keydown", (e) => {
    if ($("tour").hidden) return;
    if (e.key === "Escape") close();
    else if (e.key === "ArrowRight") $("tour-next").click();
    else if (e.key === "ArrowLeft") $("tour-prev").click();
  });
  return { open, close };
})();

// ---------------------------------------------------------------- teaching
$("teach").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = e.target.querySelector("button");
  btn.disabled = true;
  try {
    const r = await fetch("/api/teach", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: $("lesson").value.slice(0, 280), name: $("name").value.slice(0, 24) }) });
    const res = await r.json();
    $("reply").textContent = "Bozo: " + (res.reply || "...");
    if (res.ok) { $("lesson").value = ""; loadWall(false); loadState(); loadTable(); }
  } catch (err) {
    $("reply").textContent = "Bozo: *static* ...I couldn't hear you. try again?";
  } finally { btn.disabled = false; }
});
// ---------------------------------------------------------------- chat (kept only in this page)
function chatLine(who, text, badge) {
  const li = document.createElement("li");
  li.className = who;
  li.textContent = text;
  if (badge) { const b = document.createElement("span"); b.className = "badge"; b.textContent = badge; li.appendChild(b); }
  const log = $("chat-log");
  log.appendChild(li);
  while (log.children.length > 40) log.removeChild(log.firstChild);
  log.scrollTop = log.scrollHeight;
}
$("chat").addEventListener("submit", async (e) => {
  e.preventDefault();
  const box = $("chat-text");
  const text = box.value.trim().slice(0, 280);
  if (!text) return;
  const btn = e.target.querySelector("button");
  btn.disabled = true;
  chatLine("me", text);
  box.value = "";
  try {
    const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, name: $("name").value.slice(0, 24) }) });
    const res = await r.json();
    chatLine("bozo", res.reply || "...", res.learned ? "noted as a lesson: " + (res.badge || "checking...") : "");
    if (res.learned) { loadWall(false); loadState(); loadTable(); }
  } catch (err) {
    chatLine("bozo", "*static* ...I couldn't hear you. try again?");
  } finally { btn.disabled = false; box.focus(); }
});
$("more-wall").addEventListener("click", () => loadWall(true));
// "what is a dog?" -> start the answer for them: "A dog is "
$("ask-answer").addEventListener("click", () => {
  const q = (state && state.question) || "";
  const m = /what (?:is|are) (.+?)\?$/i.exec(q);
  const box = $("lesson");
  if (m && !box.value.trim()) {
    const subj = m[1].charAt(0).toUpperCase() + m[1].slice(1);
    box.value = subj + " is ";
  }
  box.focus();
  box.setSelectionRange(box.value.length, box.value.length);
});

new IntersectionObserver((ents) => { if (ents.some((x) => x.isIntersecting)) loadRacks(); })
  .observe($("rack-sentinel"));

loadState(); loadWall(false); loadDiary(false);
setInterval(() => loadDiary(false), 300000);
// every 15 s, or every 3 s while he is working so visitors can watch
(function tick() {
  loadState().finally(() => setTimeout(tick, state && state.work && state.work.count ? 3000 : 15000));
})();
loadTable();
setInterval(loadTable, 20000);
// the 3D world loads after this script; send it the state once it is listening
setTimeout(loadState, 1500);
setInterval(() => loadWall(false), 30000);

// ---------------------------------------------------------------- leave him something
async function loadSalvage(fillForm) {
  let d;
  try { d = await (await fetch("/api/salvage")).json(); } catch (e) { return; }
  if (fillForm) {
    const k = $("leave-kind"), p = $("leave-place");
    d.objects.forEach((o) => { const opt = el("option", null, o.text); opt.value = o.id; k.appendChild(opt); });
    d.places.forEach((o) => { const opt = el("option", null, o.text); opt.value = o.id; p.appendChild(opt); });
  }
  const ul = $("left-list"); ul.textContent = "";
  d.recent.slice(0, 6).forEach((r) => {
    const li = el("li", null, r.thing + " " + r.place + ", from " + r.from + " · " + r.status_text);
    if (r.note && r.status !== "waiting") li.appendChild(el("div", "bozo", "Bozo: " + r.note));
    ul.appendChild(li);
  });
}
$("leave").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = e.target.querySelector("button");
  btn.disabled = true;
  try {
    const r = await fetch("/api/leave", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: $("leave-kind").value, place: $("leave-place").value, name: $("name").value.slice(0, 24) }) });
    const res = await r.json();
    $("leave-msg").textContent = res.message || "...";
    loadSalvage(false);
  } catch (err) {
    $("leave-msg").textContent = "the wind blew it away. try again?";
  } finally { btn.disabled = false; }
});
loadSalvage(true);
setInterval(() => loadSalvage(false), 60000);
