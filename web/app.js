// The public page. All visitor and web text is inserted with textContent,
// never innerHTML, so nothing anyone types can become markup or code.
"use strict";

const $ = (id) => document.getElementById(id);
let state = null;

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
  browse: "browsing Wikipedia", cafe: "getting a coffee", garden: "gardening", visit: "visiting Nimbus",
  repair_shop: "at the Fix-It Booth", shelter: "hiding from the storm", explore: "exploring", workshop: "building",
  market: "at the market" };
const NEED_WORDS = { battery: "battery", curiosity: "curiosity", confusion: "confusion", loneliness: "loneliness" };

async function loadState() {
  try {
    const r = await fetch("/api/state");
    state = await r.json();
  } catch (e) { return; }
  $("creator").hidden = !state.creator;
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
  const cf = state.cafe || {};
  $("coins").textContent = "Tim Bolts card: " + (cf.coins || 0) + " coin" + (cf.coins === 1 ? "" : "s") +
    (state.action === "cafe" && cf.order && cf.order.length ? " · having " + cf.order.join(" and ") : "");
  const wx = state.weather || {};
  $("weather").textContent = wx.words ? "weather: " + wx.words : "";
  $("weather").hidden = !wx.words;
  $("season").textContent = wx.season ? wx.season_part + " " + wx.season + " on Mars" : "";
  $("season").hidden = !wx.season;
  if (wx.season_text) $("season").title = "It's " + wx.season_text + ". Real Mars seasons: each one lasts five to seven months.";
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
  showPip(state.pet);
  showLife(state);
  showOn(state.whats_on);
  entranceState(state);
  window.dispatchEvent(new CustomEvent("bozo-state", { detail: state }));
  showWork(state.work || {});
  showComputer(state.computer);
  watchSketching(state);
}

// ---------------------------------------------------------------- Pip, his scrap drone
const PIP_WORDS = { charge: "charge", dust: "dust", zoom: "wants to zoom" };
let pipLogKey = "";
function showPip(p) {
  $("pip").hidden = !p;
  if (!p) return;
  $("pip-name").textContent = p.name;
  $("pip-doing").textContent = p.doing_text;
  const box = $("pip-needs"); box.textContent = "";
  Object.keys(PIP_WORDS).forEach((k) => {
    const d = el("div", "need");
    d.appendChild(el("div", null, PIP_WORDS[k]));
    const bar = el("div", "bar"); const fill = el("span");
    fill.style.width = Math.max(2, p.needs[k]) + "%";
    if ((k === "charge" && p.needs[k] < 25) || (k === "dust" && p.needs[k] > 60)) d.classList.add("low");
    bar.appendChild(fill); d.appendChild(bar); box.appendChild(d);
  });
  const key = (p.log || []).map((l) => l.at).join(",");
  if (key === pipLogKey) return;
  pipLogKey = key;
  const ul = $("pip-log"); ul.textContent = "";
  if (!(p.log || []).length) ul.appendChild(el("li", "who", "nothing yet. Pip writes after its first night."));
  (p.log || []).forEach((l) => { const li = el("li", "bozo", l.text); ul.appendChild(li); });
}

// ---------------------------------------------------------------- his days: weather, dreams, garden, parts, Nimbus, little ways
function lifeRow(id, text) { $(id).hidden = !text; if (text) $(id).querySelector("span").textContent = text; }
function showLife(st) {
  const wx = st.weather || {}, q = st.quirk || {}, nb = st.neighbour, g = st.garden, bd = st.body || {};
  lifeRow("life-quirk", q.now_text ? "he " + q.now_text : "");
  lifeRow("life-dream", st.dream ? st.dream.replace(/^I had a dream last night\. /, "") : "");
  $("life-weather").textContent = (wx.words || "") + (wx.frostbot ? " · there's a frostbot by the door" : "");
  $("life-forecast").textContent = wx.tomorrow ? (nb ? nb.name + " says " : "") + wx.tomorrow : "";
  lifeRow("life-nb", nb ? nb.name + " from the weather station over the ridge · " + nb.friendship + " · " +
    (nb.over ? "she's here visiting!" : nb.host ? "he's over at her station" : nb.doing) + (nb.sore ? " · they had a little argument" : "") : "");
  const ul = $("garden-pots"); ul.textContent = "";
  $("garden-skill").textContent = g ? "· he's " + g.skill + " · " + g.picked + " picked · " + g.seeds + " seeds" : "";
  ((g && g.pots) || []).forEach((p) => {
    const li = el("li", p.wilting ? "wilting" : p.thirsty ? "thirsty" : "");
    li.appendChild(el("div", null, p.kind ? p.name : "empty pot"));
    li.appendChild(el("small", null, p.kind ? p.stage + (p.wilting ? ", wilting!" : p.thirsty ? ", thirsty" : "") + " · day " + (p.days + 1) : "waiting for a seed"));
    if (p.kind) { const bar = el("div", "grow"), fill = el("span"); fill.style.width = Math.max(3, p.growth) + "%"; bar.appendChild(fill); li.appendChild(bar); }
    ul.appendChild(li);
  });
  showFacility(g && g.facility);
  const parts = $("parts"); parts.textContent = "";
  (bd.by_part || []).forEach((p) => { const li = el("li", "l" + p.level); li.appendChild(el("span", null, p.name.replace("his ", "")));
    li.appendChild(el("span", null, p.words)); parts.appendChild(li); });
  const ways = (q.mine || []).slice();
  if (q.favourite) ways.push("favourite spot: " + q.favourite);
  if (q.routine) ways.push(q.routine);
  lifeRow("life-ways", ways.join(" · "));
}

// the greenhouse machines (robot/greenhouse.py): what he's doing there, the readings, each machine, his logbook
function showFacility(f) {
  const ul = $("gh-machines"), log = $("gh-log");
  ul.textContent = ""; log.textContent = "";
  $("gh-now").hidden = !(f && (f.job || f.alarms.length));
  $("gh-read").textContent = "";
  if (!f) return;
  const r = f.readings;
  $("gh-now").textContent = [f.job ? "he's " + f.job.words : "", f.alarms.length ? "alarm: " + f.alarms.join(", ") : ""].filter(Boolean).join(" · ");
  $("gh-now").classList.toggle("alarm", !!f.alarms.length);
  $("gh-read").textContent = "inside " + r.temp.toFixed(0) + " C (outside " + r.out_temp + " C) · oxygen " + r.o2.toFixed(1) + " % · CO2 " + r.co2 +
    " ppm · " + r.pressure.toFixed(0) + " kPa · battery " + r.battery + " % · water " + r.water + " L" + (f.fuel_cell ? " · fuel cell on" : "") + (f.hunker ? " · hunkered down for the dust storm" : "");
  f.machines.forEach((m) => {
    const li = el("li", "st-" + m.status);
    li.title = m.does;
    li.appendChild(el("i"));
    li.appendChild(el("b", null, m.name));
    li.appendChild(el("span", null, m.status === "fault" ? m.fault : m.status + " · " + m.reading));
    ul.appendChild(li);
  });
  (f.log || []).slice(-3).reverse().forEach((x) => log.appendChild(el("li", null, ago(x.at) + " · logbook: " + x.temp + " C, oxygen " + x.o2 +
    " %, CO2 " + x.co2 + " ppm, " + x.pressure + " kPa, " + x.water + " L · " + x.note)));
}

// ---------------------------------------------------------------- what's on
function showOn(w) {
  const now = w && w.now;
  $("on-now").hidden = !now;
  if (now) $("on-now").textContent = "On now: " + now.name + ". " + now.what;
}
async function loadOn() {
  let d;
  try { d = await (await fetch("/api/whatson")).json(); } catch (e) { return; }
  const ul = $("on-list"); ul.textContent = "";
  if (!d.upcoming.length) ul.appendChild(el("li", "who", "nothing on this week. a quiet week on Mars."));
  d.upcoming.forEach((x) => {
    const li = el("li", x.state === "on now" ? "on" : null);
    const top = el("div", "said"); top.appendChild(el("b", null, x.name));
    if (x.state) top.appendChild(badge(x.state === "on now" ? "confirmed" : "pending", x.state));
    li.appendChild(top);
    li.appendChild(el("div", "who", x.when + " (his time)"));
    li.appendChild(el("div", null, x.what));
    ul.appendChild(li);
  });
  const r = $("on-recent"); r.textContent = "";
  if (!d.recent.length) r.appendChild(el("li", "who", "nothing yet."));
  d.recent.forEach((e) => r.appendChild(el("li", null, ago(e.at) + " · " + e.text)));
  if (d.upcoming[0] && d.upcoming[0].state && d.upcoming[0].state !== "earlier today") {
    const x = d.upcoming[0];
    $("ent-on").hidden = false;
    $("ent-on").textContent = (x.state === "on now" ? "On now: " : "Today: ") + x.name + ", " + x.when.replace("today, ", "") + ".";
  }
}

// ---------------------------------------------------------------- the way in (once per visit)
const ACTION_INTRO = { recharge: "sitting at his solar panel", sleep: "asleep on his charging dock", sort_racks: "sorting his racks",
  draw: "drawing at his easel", research: "reading at his old terminal", ponder: "thinking among his racks",
  wander: "out wandering the dunes", watch_sky: "looking up at the sky for Earth", tinker: "tinkering at his bench",
  browse: "reading Wikipedia on his own computer", cafe: "getting a coffee at the Tim Bolts kiosk",
  garden: "looking after his plants in the greenhouse", visit: "over the ridge visiting his neighbour Nimbus",
  repair_shop: "getting a service at Sprocket's Fix-It Booth", shelter: "hiding in the back of the warehouse from a dust storm",
  explore: "far out exploring", workshop: "building something at his workshop, the Rusty Hammer",
  market: "at the market stalls: it's market day" };
const entrance = (() => {
  let seen = false;
  try { seen = sessionStorage.getItem("bozo_entered") === "1"; } catch (e) { /* private mode */ }
  const box = $("entrance");
  if (seen || new URLSearchParams(location.search).has("skip")) return { state() {} };
  box.hidden = false; document.body.classList.add("touring");
  const bulbs = Array.from(box.querySelectorAll(".bulb"));
  let lit = 0;
  bulbs.forEach((b) => b.addEventListener("click", () => {
    if (b.classList.contains("dead")) { $("ent-bulbs").textContent = "that one has been out for as long as he can remember."; return; }
    b.classList.toggle("lit");
    lit = bulbs.filter((x) => x.classList.contains("lit")).length;
    $("ent-bulbs").textContent = lit === bulbs.length - 1 ? "all the bulbs that still work are lit. showtime!"
      : "tap the bulbs to light up his old show sign";
  }));
  function go() {
    box.hidden = true; document.body.classList.remove("touring");
    try { sessionStorage.setItem("bozo_entered", "1"); } catch (e) { /* ignore */ }
  }
  $("ent-go").addEventListener("click", go);
  document.addEventListener("keydown", (e) => { if (!box.hidden && e.key === "Escape") go(); });
  setTimeout(() => { if (!box.hidden) $("ent-go").focus(); }, 50);
  return {
    state(st) {
      if (box.hidden) return;
      $("ent-sol").textContent = "sol " + ((st.mars || {}).sol || 1);
      $("ent-now").textContent = "right now he is " + (ACTION_INTRO[st.action] || "busy") + (st.why ? ", because " + st.why : "") + ".";
    },
  };
})();
function entranceState(st) { entrance.state(st); }

// ---------------------------------------------------------------- you: how well he knows you, and his news for you
let hello = null;
const helloReady = (async () => {
  try { hello = await (await fetch("/api/hello")).json(); } catch (e) { hello = null; }
  if (hello && hello.news && hello.news.length) {
    $("news").hidden = false;
    const ul = $("news-list"); ul.textContent = "";
    hello.news.forEach((n) => ul.appendChild(el("li", "bozo", "Bozo: " + n)));
  }
  return hello;
})();
function showNews(lines) {
  if (!lines || !lines.length) return;
  $("news").hidden = false;
  lines.forEach((n) => $("news-list").appendChild(el("li", "bozo", "Bozo: " + n)));
}
async function loadYou() {
  let d;
  try { d = await (await fetch("/api/you")).json(); } catch (e) { return; }
  $("you-level").textContent = d.days ? "You're " + d.level_text + " (" + d.days + " day" + (d.days === 1 ? "" : "s") + " with him" +
    (d.first_day ? ", since " + d.first_day : "") + ")." : "He hasn't met you yet.";
  const says = $("you-says"); says.textContent = "";
  d.says.forEach((l) => says.appendChild(el("li", "bozo", "Bozo: " + l)));
  const fill = (id, rows, make, empty) => {
    const ul = $(id); ul.textContent = "";
    if (!rows.length) ul.appendChild(el("li", "who", empty));
    rows.forEach((r) => ul.appendChild(make(r)));
  };
  fill("you-lessons", d.lessons, (l) => { const li = el("li", null, l.text + " "); li.appendChild(badge(l.status)); li.appendChild(el("div", "who", ago(l.at))); return li; }, "nothing yet.");
  fill("you-things", d.things, (x) => { const li = el("li", null, x.thing + " " + x.place + " · " + x.status_text);
    if (x.note && x.status !== "waiting") li.appendChild(el("div", "bozo", "Bozo: " + x.note)); return li; }, "nothing yet.");
  fill("you-promises", d.promises, (p) => { const li = el("li", null, p.topic + " · " + ({ open: "not done yet", kept: "he found something, he'll tell you", told: "he told you", dropped: "he never got to it", untold: "he looked it up" }[p.status] || p.status));
    if (p.found) li.appendChild(el("div", "bozo", "he read: " + p.found)); return li; }, "nothing yet. ask him about something he doesn't know in the chat.");
  $("you-more").hidden = !d.days;
}

// ---------------------------------------------------------------- weekly letters
let letterOldest = null;
async function loadLetters(older) {
  let rows;
  try { rows = await (await fetch("/api/letters" + (older && letterOldest ? "?before=" + letterOldest : ""))).json(); } catch (e) { return; }
  const ul = $("letters");
  if (!older) ul.textContent = "";
  if (!rows.length && !older) ul.appendChild(el("li", "who", "no letters yet. he writes one every seventh night."));
  rows.forEach((d) => {
    const li = el("li");
    li.appendChild(el("div", "who", "letter " + d.week + " · sol " + d.sol + " · " + ago(d.at) + (d.by_ai ? " · worded with AI help" : "")));
    li.appendChild(el("div", "bozo letter", d.text));
    ul.appendChild(li);
  });
  if (rows.length) letterOldest = rows[rows.length - 1].id;
  $("more-letters").hidden = rows.length < 4;
}
$("more-letters").addEventListener("click", () => loadLetters(true));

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
  showNotes(c.notes);
  $("pc-total").textContent = c.read_total ? "(" + c.read_total + " page" + (c.read_total > 1 ? "s" : "") + ")" : "";
}

// notes visitors stuck on his screen (robot/notes.py)
function showNotes(n) {
  if (!n) return;
  const ul = $("pc-notes"); ul.textContent = "";
  (n.waiting || []).forEach((x) => ul.appendChild(el("li", "waiting", "“" + x.topic + "” from " + x.from + " · " + ago(x.at))));
  (n.read || []).slice(0, 4).forEach((x) => ul.appendChild(el("li", "done",
    (x.status === "read" ? "read “" + (x.title || x.topic) + "”" : "couldn't find “" + x.topic + "”") + " from " + x.from
    + (x.read_at ? " · " + ago(x.read_at) : ""))));
  if (!ul.children.length) ul.appendChild(el("li", "empty", "no notes yet. leave him the first one!"));
}
$("note-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = $("note-text").value.trim();
  if (!text) return;
  const btn = e.target.querySelector("button");
  btn.disabled = true;
  try {
    const r = await fetch("/api/note", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text.slice(0, 200), name: $("name").value.slice(0, 24) }) });
    const res = await r.json();
    $("note-msg").textContent = res.message || "...";
    if (res.ok) $("note-text").value = "";
    if (res.notes) showNotes(res.notes);
  } catch (err) {
    $("note-msg").textContent = "the note blew away in the wind. try again?";
  } finally { btn.disabled = false; }
});

// his reading history, newest first
let histOldest = null;
async function loadHistory(more) {
  const q = more && histOldest ? "?before=" + histOldest : "";
  let rows = [];
  try { rows = await (await fetch("/api/readings" + q)).json(); } catch (e) { rows = []; }
  if (!Array.isArray(rows)) rows = [];
  const ul = $("pc-hist");
  if (!more) ul.textContent = "";
  rows.forEach((r) => {
    const li = el("li");
    const href = wikiUrl(r.url);
    if (href) { const a = el("a", null, r.title); a.href = href; a.rel = "noopener noreferrer"; a.target = "_blank"; li.appendChild(a); }
    else li.appendChild(el("b", null, r.title));
    li.appendChild(el("span", "muted", " · " + ago(r.at) + " · " + (r.why || "")));
    ul.appendChild(li);
  });
  if (!more && !rows.length) ul.appendChild(el("li", "muted", "nothing yet."));
  if (rows.length) histOldest = rows[rows.length - 1].id;
  $("pc-hist-more").hidden = rows.length < 20;
}
$("pc-history").addEventListener("toggle", () => { if ($("pc-history").open) loadHistory(false); });
$("pc-hist-more").addEventListener("click", () => loadHistory(true));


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
  const by = el("div", "by", (m.kind === "dream" ? "dreamed " : m.kind === "research" ? "drew it from his own reading · "
    : "taught by " + m.by + " · ") + ago(m.at));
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
    if (res.ok) { $("lesson").value = ""; loadWall(false); loadState(); loadTable(); loadYou(); }
  } catch (err) {
    $("reply").textContent = "Bozo: *static* ...I couldn't hear you. try again?";
  } finally { btn.disabled = false; }
});
// ---------------------------------------------------------------- chat (kept only in this page, and this tab)
// He answers in short lines, one after another, with a "typing..." pause before each one (slower when he is
// tired), moves in the 3D view as he speaks ("bozo-talk" -> world.js), and offers quick replies.
const CHAT_KEY = "bozo-chat";
let chatBusy = false;
function chatSave() {
  try {
    const lines = [...$("chat-log").children].filter((li) => !li.classList.contains("typing"))
      .map((li) => [li.classList.contains("me") ? "me" : "bozo", li.firstChild ? li.firstChild.textContent : "", (li.querySelector(".badge") || {}).textContent || ""]);
    sessionStorage.setItem(CHAT_KEY, JSON.stringify(lines.slice(-40)));
  } catch (e) { /* private mode: fine */ }
}
function chatLine(who, text, badge) {
  const li = document.createElement("li");
  li.className = who + " pop";
  li.appendChild(document.createTextNode(text));
  if (badge) { const b = document.createElement("span"); b.className = "badge"; b.textContent = badge; li.appendChild(b); }
  const log = $("chat-log");
  log.appendChild(li);
  while (log.children.length > 40) log.removeChild(log.firstChild);
  log.scrollTop = log.scrollHeight;
  chatSave();
  return li;
}
function chatTyping(on) {
  const log = $("chat-log");
  let t = log.querySelector("li.typing");
  if (on && !t) {
    t = document.createElement("li");
    t.className = "bozo typing";
    t.setAttribute("aria-label", "Bozo is typing");
    t.innerHTML = '<span class="tdots"><i></i><i></i><i></i></span>';
    log.appendChild(t);
    log.scrollTop = log.scrollHeight;
  } else if (!on && t) t.remove();
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const talkEvent = (detail) => window.dispatchEvent(new CustomEvent("bozo-talk", { detail }));
function chatChips(list) {
  const box = $("chat-chips");
  box.replaceChildren();
  (list || []).forEach((c) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "chip"; b.textContent = c;
    b.addEventListener("click", () => { if (!chatBusy) sendChat(c); });
    box.appendChild(b);
  });
  box.hidden = !box.children.length;
}
// say his lines one at a time: typing dots, then the line, with his 3D self moving along
async function playReply(res, badge) {
  const parts = res.parts && res.parts.length ? res.parts : [res.reply || "..."];
  const typing = res.typing || [];
  const quick = matchMedia("(prefers-reduced-motion: reduce)").matches;
  for (let i = 0; i < parts.length; i++) {
    chatTyping(true);
    talkEvent({ typing: true, emote: res.emote });
    await wait(quick ? 250 : Math.max(500, Math.min(3200, typing[i] || 900)));
    chatTyping(false);
    const last = i === parts.length - 1;
    chatLine("bozo", parts[i], last ? badge : "");
    talkEvent({ text: parts[i], emote: i === 0 || !last ? res.emote : (res.asks ? "ask" : res.emote), asks: last && res.asks });
    if (!last) await wait(quick ? 100 : 350);
  }
  $("chat-text").placeholder = res.asks ? "answer him..." : "say anything...";
  chatChips(res.chips);
}
async function sendChat(text) {
  const box = $("chat-text"), btn = $("chat").querySelector("button");
  text = (text || "").trim().slice(0, 280);
  if (!text || chatBusy) return;
  chatBusy = true; btn.disabled = true;
  chatLine("me", text);
  chatChips([]);
  box.value = "";
  try {
    const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, name: $("name").value.slice(0, 24) }) });
    const res = await r.json();
    (res.news || []).forEach((n) => chatLine("bozo", n, "a promise he kept"));
    showNews(res.news);
    await playReply(res, res.learned ? "noted as a lesson: " + (res.badge || "checking...") : res.promised ? "he promised" : "");
    if (res.learned) { loadWall(false); loadState(); loadTable(); }
    loadYou();
  } catch (err) {
    chatTyping(false);
    chatLine("bozo", "*static* ...I couldn't hear you. try again?");
  } finally { chatBusy = false; btn.disabled = false; box.focus({ preventScroll: true }); }
}
$("chat").addEventListener("submit", (e) => { e.preventDefault(); sendChat($("chat-text").value); });
// The shared Bozo (DESIGN.md s39): what you sent waited in his mailbox, and his answer comes back
// after his next wake-up. browser/boot.js checks the mailbox and tells us here.
window.addEventListener("bozo-mail", async (ev) => {
  const d = ev.detail || {}, res = d.reply || {};
  if (d.path === "/api/teach") {
    $("reply").textContent = "Bozo (from Mars): " + (res.reply || "I got your lesson.") + (res.badge ? " [" + res.badge + "]" : "");
    loadWall(false); loadState(); loadTable(); loadYou();
  } else if (d.path === "/api/chat") {
    while (chatBusy) await wait(500);
    chatBusy = true;
    try {
      if (d.text) chatLine("me", d.text, "you said, earlier");
      await playReply(res, res.learned ? "noted as a lesson: " + (res.badge || "checking...") : "his answer, back from Mars");
      if (res.learned) { loadWall(false); loadState(); loadTable(); }
    } finally { chatBusy = false; }
  } else if (d.path === "/api/note") {
    $("note-msg").textContent = "Bozo (from Mars): " + (res.message || "got your note.");
    loadState();
  } else {
    loadSalvage(false);
  }
});
// while you type, he turns to you and listens
let listenT = 0;
$("chat-text").addEventListener("input", () => {
  const now = Date.now();
  if (now - listenT > 1500) { listenT = now; window.dispatchEvent(new CustomEvent("bozo-listen")); }
});
// he speaks first when you open the chat (once per conversation), unless this tab already has one
(function chatStart() {
  let saved = [];
  try { saved = JSON.parse(sessionStorage.getItem(CHAT_KEY) || "[]"); } catch (e) { saved = []; }
  saved.forEach(([who, text, badge]) => chatLine(who, text, badge));
  let started = saved.length > 0;
  const start = async () => {
    if (started) return;
    const card = $("chat");
    if (!card || !card.offsetParent) return;      // the Teach tab isn't open yet
    started = true;
    try {
      const r = await fetch("/api/chat/hello");
      const res = await r.json();
      if (res.parts && res.parts.length && !$("chat-log").querySelector("li.me")) { await wait(700); await playReply(res, ""); }
    } catch (e) { started = false; }
  };
  setTimeout(start, 1500);
  document.addEventListener("bozo-tab", () => setTimeout(start, 600));
})();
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

// his research rack: drawings of pages he read on his own computer (robot/sketches.py)
const researchList = [];
let researchKey = "", lastSketching = "";
async function loadResearch() {
  let rows;
  try { rows = await (await fetch("/api/research_rack")).json(); } catch (e) { return; }
  const key = rows.map((m) => m.id).join(",");
  if (key === researchKey) return;
  researchKey = key;
  researchList.length = 0;
  const box = $("research-rack"); box.textContent = "";
  rows.forEach((m) => { researchList.push(m); box.appendChild(rackCard(m, researchList)); });
  if (!rows.length) box.appendChild(el("p", "hint", "nothing on it yet. after his next reading session he may draw his favourite page."));
}
function watchSketching(st) {
  const now = (st && st.sketching) || "";
  if (now !== lastSketching) { lastSketching = now; loadResearch(); }   // he started or finished one
}

new IntersectionObserver((ents) => { if (ents.some((x) => x.isIntersecting)) loadRacks(); })
  .observe($("rack-sentinel"));

loadState(); loadWall(false); loadDiary(false); loadOn(); loadYou(); loadLetters(false); loadResearch();
setInterval(loadResearch, 300000);
setInterval(loadOn, 300000);
setInterval(() => loadLetters(false), 900000);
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
    const h = await helloReady;
    const okObj = new Set((h && h.objects) || d.objects.filter((o) => !o.familiar).map((o) => o.id));
    const okPlace = new Set((h && h.places) || d.places.filter((o) => !o.friend).map((o) => o.id));
    const k = $("leave-kind"), p = $("leave-place");
    k.textContent = ""; p.textContent = "";
    d.objects.forEach((o) => { const opt = el("option", null, o.text + (okObj.has(o.id) ? "" : " (for familiar faces)"));
      opt.value = o.id; opt.disabled = !okObj.has(o.id); k.appendChild(opt); });
    d.places.forEach((o) => { const opt = el("option", null, o.text + (okPlace.has(o.id) ? "" : " (for old friends)"));
      opt.value = o.id; opt.disabled = !okPlace.has(o.id); p.appendChild(opt); });
    const lv = h ? h.level : "new";
    $("leave-lock").textContent = lv === "old friend" ? "You're an old friend: everything is open to you, even the spot by his charging dock."
      : lv === "familiar" ? "You're a familiar face, so you can leave him more kinds of things. Old friends can also leave things by his charging dock."
      : "Come back on a few different days and he'll know you as a familiar face. Then you can leave him more kinds of things.";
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
    loadSalvage(false); loadYou();
  } catch (err) {
    $("leave-msg").textContent = "the wind blew it away. try again?";
  } finally { btn.disabled = false; }
});
loadSalvage(true);
setInterval(() => loadSalvage(false), 60000);
