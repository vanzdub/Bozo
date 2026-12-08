// "His brain": everything here is inserted with textContent or SVG attributes, never innerHTML.
"use strict";
const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function sv(tag, attrs, parent) {
  const e = document.createElementNS(SVG, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function ago(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago";
  return Math.floor(s / 86400) + " days ago";
}
function list(id, items, make, empty) {
  const ul = $(id); ul.textContent = "";
  if (!items.length) { if (empty) ul.appendChild(el("li", "muted", empty)); return; }
  items.forEach((x) => ul.appendChild(make(x)));
}
function plural(n, one, many) { return n + " " + (n === 1 ? one : (many || one + "s")); }
const clamp01 = (v) => Math.max(0, Math.min(1, v));

// ------------------------------------------------------------------ the brain drawing
// Each part of his brain is a lobe. How bright it is comes from his real numbers; the part he is
// using right now (from what he is doing) pulses and gets little sparks from his battery.
const LOBES = [
  { k: "feel", name: "Feeling", cx: 100, cy: 184, rx: 60, ry: 34 },
  { k: "habit", name: "Habits", cx: 260, cy: 184, rx: 60, ry: 34 },
  { k: "remember", name: "Remembering", cx: 180, cy: 144, rx: 62, ry: 38 },
  { k: "wonder", name: "Wondering", cx: 92, cy: 108, rx: 60, ry: 38 },
  { k: "want", name: "Wanting", cx: 268, cy: 108, rx: 60, ry: 38 },
  { k: "believe", name: "Believing", cx: 180, cy: 66, rx: 62, ry: 36 },
  { k: "self", name: "Himself", cx: 180, cy: 206, rx: 40, ry: 21, small: true },
];
const BUSY = { browse: "wonder", wander: "wonder", research: "wonder", ponder: "remember", sort_racks: "remember",
  draw: "remember", watch_sky: "feel", tinker: "want", cafe: "feel", visit: "feel", garden: "habit", repair_shop: "want",
  shelter: "feel", explore: "wonder", workshop: "want", market: "feel" };
const selfOf = (d) => d.mirror || { noticed: [], wonders: [], notes: [], changes: [] };

function squiggle(cx, y, half, amp) {
  let d = "M" + (cx - half) + " " + y;
  const n = 5, step = (2 * half) / n;
  for (let i = 0; i < n; i++) d += " q" + step / 2 + " " + (i % 2 ? amp : -amp) + " " + step + " 0";
  return d;
}

function activity(d) {
  const nd = d.needs || {};
  const unsure = d.unsure.length + d.puzzles.length;
  const sureness = d.beliefs.length ? d.beliefs.reduce((a, b) => a + Math.abs(b.sure - 0.5) * 2, 0) / d.beliefs.length : 0;
  const open = d.wants.filter((w) => w.status === "open").length;
  return {
    wonder: Math.max((nd.curiosity || 0) / 100, d.question ? 0.6 : 0, Math.min(1, unsure / 6)),
    believe: 0.3 + 0.7 * sureness,
    want: 0.2 + 0.8 * Math.min(1, open / 3),
    feel: d.mood === "content" || d.mood === "sleepy" ? 0.35 + 0.4 * (nd.loneliness || 0) / 100 : 0.85,
    remember: 0.25 + 0.75 * Math.min(1, (d.memory.kept || 0) / 40),
    habit: 0.2 + 0.8 * Math.min(1, d.habits.length / 4),
    self: 0.2 + 0.8 * Math.min(1, (selfOf(d).noticed.length + selfOf(d).wonders.length) / 6),
  };
}

function counts(d) {
  const open = d.wants.filter((w) => w.status === "open").length;
  return {
    wonder: d.question ? "one big question" : plural(d.unsure.length + d.puzzles.length, "doubt"),
    believe: plural(d.beliefs.length, "belief"),
    want: plural(open, "wish", "wishes"),
    feel: d.mood,
    remember: plural(d.memory.kept, "memory", "memories"),
    habit: plural(d.habits.length, "habit"),
    self: plural(selfOf(d).wonders.length, "question"),
  };
}

function drawBrain(d) {
  const svg = $("brain"); svg.textContent = "";
  const act = activity(d), cnt = counts(d);
  let busy = d.asleep ? "" : (BUSY[d.action] || "");
  if (!busy && /usually/.test(d.why || "")) busy = "habit";
  if (!d.asleep && d.action === "ponder" && selfOf(d).notes.length && Date.now() / 1000 - selfOf(d).notes[0].at < 86400) busy = "self";
  const changed = d.belief_changes.some((c) => Date.now() / 1000 - c.at < 86400);

  // the glass jar on his head, its base plate, and the cable down to his battery
  sv("path", { class: "jar", d: "M30 230 L30 120 C30 40 100 14 180 14 C260 14 330 40 330 120 L330 230 Z" }, svg);
  sv("path", { class: "jar-shine", d: "M58 190 L58 122 C58 76 86 48 128 36" }, svg);
  sv("rect", { class: "plate", x: 18, y: 228, width: 324, height: 20, rx: 6 }, svg);
  [36, 108, 252, 324].forEach((x) => sv("circle", { class: "bolt", cx: x, cy: 238, r: 3.2 }, svg));
  sv("path", { class: "stem", d: "M172 176 C168 210 176 226 180 260 M188 176 C192 210 184 226 180 260" }, svg);
  const batt = clamp01((d.needs.battery || 0) / 100);
  sv("rect", { class: "batt", x: 140, y: 258, width: 80, height: 30, rx: 6 }, svg);
  sv("rect", { class: "batt-tip", x: 220, y: 266, width: 5, height: 14, rx: 2 }, svg);
  sv("rect", { class: "batt-fill" + (batt < 0.2 ? " low" : ""), x: 143, y: 261, width: Math.max(2, 74 * batt), height: 24, rx: 4 }, svg);
  const bt = sv("text", { class: "batt-text", x: 180, y: 278, "text-anchor": "middle" }, svg);
  bt.textContent = "battery " + Math.round(batt * 100) + "%";

  const words = sv("g", { class: "lobe-words", "aria-hidden": "true" });
  LOBES.forEach((L) => {
    const g = sv("g", { class: "lobe lobe-" + L.k + (L.k === busy ? " busy" : "") + (L.k === "believe" && changed ? " stirred" : ""),
      tabindex: 0, role: "link", "aria-label": L.name + ": " + cnt[L.k] + ". Show what's in it." }, svg);
    g.style.setProperty("--a", (0.35 + 0.6 * clamp01(act[L.k])).toFixed(2));
    sv("ellipse", { class: "lobe-body", cx: L.cx, cy: L.cy, rx: L.rx, ry: L.ry }, g);
    if (!L.small) {
      sv("path", { class: "gyrus", d: squiggle(L.cx, L.cy - L.ry * 0.55, L.rx * 0.5, 4) }, g);
      sv("path", { class: "gyrus", d: squiggle(L.cx, L.cy + L.ry * 0.58, L.rx * 0.55, 4) }, g);
    }
    const name = sv("text", { class: "lobe-name", x: L.cx, y: L.cy + (L.small ? -1 : 1), "text-anchor": "middle" }, words);
    name.textContent = L.name;
    const c = sv("text", { class: "lobe-count", x: L.cx, y: L.cy + (L.small ? 12 : 16), "text-anchor": "middle" }, words);
    c.textContent = cnt[L.k];
    const go = () => { const t = $(L.k); if (t) { t.scrollIntoView({ behavior: calm ? "auto" : "smooth" }); flash(t); } };
    g.addEventListener("click", go);
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
    if (L.k === busy && !calm) {
      const path = "M180 258 C180 226 " + L.cx + " " + (L.cy + 30) + " " + L.cx + " " + L.cy;
      for (let i = 0; i < 3; i++) {
        const s = sv("circle", { class: "spark", r: 2.6 }, svg);
        sv("animateMotion", { dur: "1.8s", repeatCount: "indefinite", begin: (i * 0.6) + "s", path }, s);
      }
    }
  });
  svg.appendChild(words);
  if (d.asleep) {
    svg.classList.add("asleep");
    const z = sv("text", { class: "zzz", x: 300, y: 48 }, svg); z.textContent = "z z z";
  } else svg.classList.remove("asleep");
  $("brain-cap").textContent = (busy ? "Lit up now: " + LOBES.find((L) => L.k === busy).name.toLowerCase() + ". " :
    d.asleep ? "He's asleep, so his brain is resting. " : "") + "A picture of his program, not a real brain.";
}

function flash(node) {
  node.classList.remove("flash"); void node.offsetWidth; node.classList.add("flash");
}

// ------------------------------------------------------------------ small pieces
function meter(v, cls) {
  const m = el("div", "meter" + (cls ? " " + cls : ""));
  const f = el("span"); f.style.width = Math.round(clamp01(v) * 100) + "%"; m.appendChild(f);
  return m;
}
function spark(hist) {
  const w = 84, h = 24, s = document.createElementNS(SVG, "svg");
  s.setAttribute("viewBox", "0 0 " + w + " " + h); s.setAttribute("class", "sparkline"); s.setAttribute("aria-hidden", "true");
  sv("line", { class: "mid", x1: 0, x2: w, y1: h / 2, y2: h / 2 }, s);
  if (hist.length > 1) {
    const pts = hist.map((v, i) => (i * w / (hist.length - 1)).toFixed(1) + "," + ((1 - v) * (h - 4) + 2).toFixed(1));
    sv("polyline", { points: pts.join(" ") }, s);
  }
  return s;
}

// ------------------------------------------------------------------ fill the page
function render(d) {
  drawBrain(d);
  const now = $("now"); now.textContent = d.asleep ? "He's asleep. He feels " + d.mood + "."
    : "He's going to " + d.place + " to " + d.verb + ", because " + d.why + ". He feels " + d.mood + ".";
  if (d.chosen_by === "AI") now.appendChild(el("span", "badge b-uncheckable", "AI chose this from his rules' options"));
  $("plan").hidden = !d.plan.length;
  $("plan").textContent = d.plan.length ? "After that he plans to " + d.plan.join(", then ") + " (if the world still allows it)." : "";

  const sig = $("signals"); sig.textContent = "";
  [["battery", "battery"], ["curiosity", "curiosity"], ["confusion", "confusion"], ["loneliness", "loneliness"]].forEach(([k, label]) => {
    const row = el("div", "signal");
    row.appendChild(el("span", "signal-name", label));
    row.appendChild(meter((d.needs[k] || 0) / 100, k === "battery" && d.needs[k] < 20 ? "low" : ""));
    row.appendChild(el("span", "signal-val", String(d.needs[k] || 0)));
    sig.appendChild(row);
  });

  const tiles = $("tiles"); tiles.textContent = "";
  [[d.memory.kept, "things he remembers", "remember"], [d.unsure.length + d.puzzles.length, "things he isn't sure about", "wonder"],
    [d.wants.filter((w) => w.status === "open").length, "wishes right now", "want"], [d.habits.length, "habits he noticed", "habit"]]
    .forEach(([n, label, k]) => {
      const a = el("a", "tile tile-" + k); a.href = "#" + k;
      a.appendChild(el("strong", null, String(n))); a.appendChild(el("span", null, label));
      tiles.appendChild(a);
    });

  // wondering
  $("question").hidden = !d.question;
  $("question").textContent = d.question ? "He keeps wondering: " + d.question : "";
  const unsure = d.unsure.map((u) => ({ text: u.text, sub: u.how_sure + (u.by && u.how_sure !== "just my own guess" ? " · taught by " + u.by : "") }))
    .concat(d.puzzles.map((p) => ({ text: p.text, sub: "doesn't add up" })));
  list("unsure", unsure, (u) => { const li = el("li", null, u.text); li.appendChild(el("div", "muted", u.sub)); return li; },
    "nothing right now. he's fairly sure of what he knows.");
  $("reading-today").textContent = d.reading_today ? "Pages he read today: " + d.reading_today + "." : "";
  list("reading", (d.reading || []).slice(0, 4), (r) => {
    const li = el("li");
    const href = typeof r.url === "string" && /^https:\/\/en\.wikipedia\.org\/wiki\//.test(r.url) ? r.url : null;
    if (href) { const a = el("a", null, r.title); a.href = href; a.rel = "noopener noreferrer"; a.target = "_blank"; li.appendChild(a); }
    else li.appendChild(el("span", null, r.title));
    li.appendChild(el("span", "badge b-confirmed", r.badge));
    if (r.text) li.appendChild(el("div", null, r.text));
    li.appendChild(el("div", "muted", (r.came_from ? "he clicked a link on the " + r.came_from + " page" : "because " + r.why)
      + (r.reminded ? " · it reminded him of something he was taught" : "") + " · " + ago(r.at)));
    if (r.drawing && window.BozoDraw) {
      const c = el("canvas", "wall-pic"); c.width = 240; c.height = 200; c.setAttribute("aria-hidden", "true");
      window.BozoDraw.drawSpec(c, r.drawing); li.appendChild(c);
    }
    return li;
  }, "nothing yet. he hasn't felt like browsing.");

  // believing
  list("beliefs", d.beliefs, (b) => {
    const li = el("li", "belief");
    const top = el("div", "belief-top");
    top.appendChild(el("span", "belief-text", "“" + b.text + "”"));
    top.appendChild(el("span", "belief-num", b.sure.toFixed(2)));
    li.appendChild(top);
    const row = el("div", "belief-row");
    row.appendChild(meter(b.sure, "sure"));
    if (b.hist.length > 1) row.appendChild(spark(b.hist));
    li.appendChild(row);
    li.appendChild(el("div", "muted", b.words + (b.why && b.why !== "I don't know yet" ? ", because " + b.why : " · no idea yet")
      + (b.changed_at ? " · changed his mind " + ago(b.changed_at) : "")));
    return li;
  }, "");
  list("changes", d.belief_changes, (c) => { const li = el("li", null, c.text); li.appendChild(el("div", "muted", ago(c.at))); return li; },
    "he hasn't changed his mind about anything this month.");

  // wanting
  list("wants", d.wants, (w) => {
    const li = el("li", w.status === "open" ? "want-open" : "want-done", w.text);
    const sub = w.status === "open" ? "because " + w.why + " · " + ago(w.at)
      : w.status === "granted" ? "he got it! " + ago(w.done_at) + (w.note ? " · " + w.note : "")
        + (w.where ? " · it's " + w.where + " in his world: " + w.does : "")
      : "he let this wish go";
    li.appendChild(el("div", "muted", sub));
    return li;
  }, "he doesn't wish for anything yet.");
  list("told", d.told, (t) => { const li = el("li", null, t.text); li.appendChild(el("div", "muted", ago(t.at))); return li; }, "");

  // feeling
  const arc = $("arc"); arc.textContent = "";
  if (d.mood_today.length) {
    arc.appendChild(el("span", "muted", "the last day:"));
    d.mood_today.forEach((m, i) => { if (i) arc.appendChild(el("span", "muted", "→")); arc.appendChild(el("span", "pill", m)); });
  } else arc.appendChild(el("span", "muted", "he has felt " + d.mood + " all day."));
  list("shifts", d.shifts, (s) => { const li = el("li", null, s.text); li.appendChild(el("div", "muted", ago(s.at))); return li; },
    "no big changes this week.");

  // remembering
  const m = d.memory;
  $("mem-line").textContent = "He remembers " + plural(m.kept, "thing") + ". This month he forgot " + plural(m.forgot_month, "thing")
    + (m.dreams ? ", and he still remembers " + plural(m.dreams, "dream") : "") + ".";
  const memLi = (x) => {
    const li = el("li", null, x.text);
    const row = el("div", "mem-row"); row.appendChild(meter(x.strength, "mem"));
    row.appendChild(el("span", "muted", x.how + " · taught by " + x.by)); li.appendChild(row);
    return li;
  };
  list("clear", m.clear, memLi, "nothing on his racks yet. teach him something!");
  list("fuzzy", m.fuzzy, memLi, "nothing is fading right now.");
  const hoard = $("hoard"); hoard.textContent = "";
  if (!d.salvage.hoard.length) hoard.appendChild(el("span", "muted", "his shelf is empty. leave him something on the main page!"));
  d.salvage.hoard.forEach((h) => { const p = el("span", "pill", h.thing); p.title = "from " + h.from + " · " + (h.note || ""); hoard.appendChild(p); });

  // habits
  list("who", d.who, (w) => { const li = el("li", "fixed", w); li.appendChild(el("div", "muted", "written by his maker")); return li; }, "");
  const ch = d.character || { own: [] };
  list("own", ch.own, (c) => {
    const li = el("li", "own", "he " + c.line);
    li.appendChild(el("div", "muted", "he wrote this on sol " + c.sol + (c.last_sol > c.sol ? " · still true on sol " + c.last_sol : "")));
    return li;
  }, "he hasn't written anything about himself yet. he starts after his first week.");
  list("promises", d.promises || [], (p) => {
    const li = el("li", null, p.topic + (p.title && p.title.toLowerCase() !== p.topic.toLowerCase() ? " (" + p.title + ")" : ""));
    li.appendChild(el("div", "muted", p.status_text + " · " + ago(p.at)));
    return li;
  }, "no promises right now.");
  const q = d.quirks || {};
  const ways = (q.mine || []).map((l) => "he " + l);
  if (q.favourite) ways.push("his favourite spot is " + q.favourite);
  if (q.routine) ways.push("he " + q.routine.replace("starts most mornings: ", "starts most mornings by going to "));
  list("quirks", ways, (w) => el("li", null, w), "none yet. give him a couple of weeks.");
  const g = d.garden;
  $("garden-line").textContent = g ? "He is " + g.skill + ". " + (g.pots || []).map((p) => p.kind ? p.name + " (" + p.stage + ")" : "an empty pot").join(", ")
    + ". " + plural(g.picked, "plant") + " picked, " + plural(g.lost, "plant") + " lost, " + plural(g.seeds, "seed") + " saved." : "";
  list("dreams", d.dreams || [], (x) => { const li = el("li", null, x.text); li.appendChild(el("div", "muted", ago(x.at))); return li; },
    "no dreams yet. he dreams after his first night.");
  const nb = d.neighbour;
  $("nb-line").textContent = nb ? nb.name + " lives at the old weather station over the ridge. They are " + nb.friendship + ". "
    + plural(nb.visits, "visit") + ", " + plural(nb.arguments, "argument") + ", made up " + plural(nb.made_up, "time") + "."
    + (nb.sore ? " They had a little argument and haven't made up yet." : "") : "He hasn't met anyone yet.";
  const wx = d.weather;
  $("wx-line").textContent = wx ? "It's " + wx.season_text + ". Right now: " + wx.words + ". Tomorrow: " + wx.tomorrow + "." : "";
  list("habits", d.habits, (h) => { const li = el("li", null, "he " + h.line); li.appendChild(el("div", "muted", "noticed " + ago(h.since))); return li; },
    "none yet. he's still finding his routine.");
  renderSelf(selfOf(d));
  renderThinking(d.thinking);
  $("honesty").textContent = d.honesty;
}

// knowing himself (robot/mirror.py)
function renderSelf(m) {
  list("self-wonders", m.wonders, (w) => {
    const li = el("li");
    li.appendChild(el("div", "self-q", w.q));
    if (w.a) li.appendChild(el("div", "self-a", "“" + w.a + "”"));
    li.appendChild(el("div", "muted", "wondering since " + ago(w.since) + (w.stage ? " · his answer has grown " + plural(w.stage, "time")
      + ", last " + ago(w.changed) : "") + (w.stage + 1 >= w.stages ? " · he's settled on this for now" : "")));
    return li;
  }, "nothing yet. he starts wondering about himself after a few days.");
  list("self-noticed", m.noticed, (n) => {
    const li = el("li", "own", "“" + n.line + "”");
    li.appendChild(el("div", "muted", "he noticed this " + ago(n.since)));
    return li;
  }, "nothing yet. he needs a week or two of his own mood record first.");
  list("self-notes", m.notes, (n) => { const li = el("li", null, n.text); li.appendChild(el("div", "muted", ago(n.at))); return li; },
    "his notes are empty so far.");
  list("self-changes", m.changes, (c) => { const li = el("li", null, "“" + c.text + "”"); li.appendChild(el("div", "muted", ago(c.at))); return li; },
    "he compares himself with how he was four weeks ago, so nothing yet.");
  const box = $("self-then"); box.textContent = "";
  box.hidden = !m.then_now;
  if (m.then_now) {
    const tn = m.then_now;
    box.appendChild(el("div", "then-now-head", "Then (" + ago(tn.from) + ") and now"));
    tn.rows.forEach((r) => {
      const row = el("div", "then-now-row");
      row.appendChild(el("span", "muted", r.what));
      row.appendChild(el("span", "then", r.then));
      row.appendChild(el("span", "now", r.now));
      box.appendChild(row);
    });
  }
}

// his brain engine (robot/brain.py)
const MIND_KIND = { memory: "memory", worry: "worry", visitor: "visitor", question: "question" };
function renderThinking(t) {
  t = t || { mind: [], chain: [], web: { nodes: [], edges: [] }, links: 0, insights: [], learning: false };
  const box = $("think-mind"); box.textContent = "";
  if (!t.mind.length) box.appendChild(el("span", "muted", "nothing much. his head is quiet."));
  t.mind.forEach((m) => {
    const c = el("span", "think-chip");
    c.style.setProperty("--w", Math.max(0.1, Math.min(1, m.w)).toFixed(2));
    c.appendChild(el("span", "k", MIND_KIND[m.kind] || m.kind));
    c.appendChild(document.createTextNode(m.what));
    box.appendChild(c);
  });
  $("think-web-line").textContent = t.links ? plural(t.links, "link") + " between his memories. Thicker lines are links he has used more."
    : "no links yet. they form as lessons go onto his racks.";
  drawWeb(t.web);
  list("think-links", t.web.edges.slice(0, 6), (e) => {
    const name = (id) => (t.web.nodes.find((n) => n.id === id) || {}).topic || "?";
    const li = el("li", null, name(e.a) + " ↔ " + name(e.b));
    if (e.why) li.appendChild(el("span", "muted", " (" + e.why + ")"));
    return li;
  });
  list("think-chain", t.chain, (c) => {
    const li = el("li", null, "“" + c.from + "” reminded him of “" + c.to + "”");
    li.appendChild(el("div", "muted", (c.why ? c.why + " · " : "") + ago(c.at)));
    return li;
  }, "none yet. when he thinks things over, he follows a link from what's on his mind.");
  list("think-learned", t.insights, (i) => {
    const li = el("li", "own", "“" + i.line + "”");
    li.appendChild(el("div", "muted", "he worked this out " + ago(i.at)));
    return li;
  }, t.learning ? "nothing he's sure of yet. he needs lots of tries at each thing." : "he starts learning from experience after his first week.");
  $("think-learn-note").textContent = "After each thing he does he checks if he felt less lonely, curious or muddled than his other "
    + "choices usually leave him. When a feeling is strong he leans a little toward what helps it. He says at most one new thing every few days.";
}

// a simple, steady layout: the most-linked memories in the middle, the rest in rings around them
function drawWeb(web) {
  const svg = $("think-web"); svg.textContent = "";
  const nodes = web.nodes, edges = web.edges;
  if (!nodes.length) return;
  const deg = {}; edges.forEach((e) => { deg[e.a] = (deg[e.a] || 0) + e.w; deg[e.b] = (deg[e.b] || 0) + e.w; });
  const order = nodes.slice().sort((a, b) => (deg[b.id] || 0) - (deg[a.id] || 0) || a.id - b.id);
  const pos = {}, W = 600, H = 340, cx = W / 2, cy = H / 2;
  let rings = 0, left = order.length - 1;
  while (left > 0) { rings++; left -= 7 * rings; }
  const rx = (W / 2 - 70) / Math.max(1, rings), ry = (H / 2 - 30) / Math.max(1, rings);   // fill the box
  let i = 0, ring = 0;
  while (i < order.length) {
    const n = ring === 0 ? 1 : 7 * ring;
    for (let j = 0; j < n && i < order.length; j++, i++) {
      const a = (j / n) * Math.PI * 2 + ring * 0.5;
      pos[order[i].id] = [cx + Math.cos(a) * ring * rx, cy + Math.sin(a) * ring * ry];
    }
    ring++;
  }
  edges.forEach((e) => {
    const p = pos[e.a], q = pos[e.b];
    if (!p || !q) return;
    const ln = sv("line", { x1: p[0], y1: p[1], x2: q[0], y2: q[1], "stroke-width": (1 + e.w * 5).toFixed(1) }, svg);
    ln.style.opacity = (0.25 + e.w * 0.7).toFixed(2);
    const tt = sv("title", {}, ln); tt.textContent = e.why || "linked";
  });
  order.forEach((n, k) => {
    const p = pos[n.id];
    sv("circle", { cx: p[0], cy: p[1], r: k === 0 ? 9 : 6, class: k === 0 ? "hub" : "" }, svg);
    if (k < 14) {
      const tx = sv("text", { x: p[0], y: p[1] - 11, "text-anchor": "middle" }, svg);
      tx.textContent = n.topic;
    }
  });
}

async function load() {
  let d;
  try { d = await (await fetch("/api/mind")).json(); } catch (e) { return; }
  render(d);
}
window.addEventListener("hashchange", () => { const t = document.getElementById(location.hash.slice(1)); if (t && t.classList.contains("lobe-sec")) flash(t); });
load();
setInterval(load, 20000);
